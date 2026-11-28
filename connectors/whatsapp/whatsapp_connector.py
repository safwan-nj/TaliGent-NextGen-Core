#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WhatsApp Connector
الربط الفعلي مع WhatsApp عبر جسر WhatsApp Web (Baileys / Node.js)

الميزات:
- تشغيل/إيقاف عملية الجسر (عميل واحد فقط في كل وقت)
- عرض QR للاقتران، وحفظ الجلسة محلياً خارج Git (.taligent/whatsapp_auth)
- إعادة اتصال تلقائية بتأخير تصاعدي وحد أقصى (داخل الجسر)
- فصل الحساب (Logout) وحذف بيانات الجلسة
- تصفية الرسائل في الخلفية: رقم واحد مسموح، رفض المجموعات، منع التكرار
- وضعان: 'self-chat' (رسائلك لنفسك) أو 'bot' (رسائل من الرقم المسموح فقط)
"""

import asyncio
import json
import logging
import os
import shutil
import sys
from collections import deque
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, Optional

logger = logging.getLogger(__name__)

BRIDGE_DIR = Path(__file__).resolve().parent / "bridge"


def _digits(value: str) -> str:
    """أرقام فقط من JID أو رقم هاتف (يُزال لاحق الجهاز :12 والخادم @...)"""
    if not value:
        return ""
    user = str(value).split("@")[0].split(":")[0]
    return "".join(ch for ch in user if ch.isdigit())


class WhatsAppConnector:
    """معالج الربط مع WhatsApp"""

    STATES = ("disconnected", "connecting", "qr", "connected", "reconnecting", "error")

    def __init__(self, config: Dict[str, Any], auth_dir: Optional[Path] = None):
        self.config = config
        if auth_dir:
            self.auth_dir = Path(auth_dir)
        else:
            # Check if running in a standalone package with data/ folder
            local_data_dir = Path(__file__).resolve().parent.parent.parent / "data"
            if local_data_dir.exists():
                self.auth_dir = local_data_dir / "whatsapp_auth"
            else:
                self.auth_dir = Path(".taligent") / "whatsapp_auth"

        # State
        self.state = "disconnected"
        self.is_connected = False
        self.session_id: Optional[str] = None
        self.me: Optional[Dict[str, str]] = None
        self.qr: Optional[str] = None
        self.last_error: Optional[str] = None
        self.stats = {"received": 0, "accepted": 0, "rejected": 0}

        self._proc: Optional[asyncio.subprocess.Process] = None
        self._reader_task: Optional[asyncio.Task] = None
        self._seen_ids: deque = deque(maxlen=500)
        self._send_waiters: Dict[str, asyncio.Future] = {}
        self._req_counter = 0
        self._lock = asyncio.Lock()

        self.on_message_callback: Optional[Callable] = None
        self.on_status_change: Optional[Callable] = None

    # ------------------------------------------------------------------ config
    @property
    def mode(self) -> str:
        return self.config.get("mode", "self-chat")

    @property
    def enabled(self) -> bool:
        return bool(self.config.get("enabled", False))

    @property
    def allowed_users(self):
        return self.config.get("allowed_users", []) or []

    @property
    def activation_keywords(self):
        return self.config.get("activation_keywords", []) or []

    def update_config(self, config: Dict[str, Any]):
        self.config = config

    def has_session(self) -> bool:
        return (self.auth_dir / "creds.json").exists()

    @staticmethod
    def bridge_ready() -> bool:
        return (BRIDGE_DIR / "node_modules" / "@whiskeysockets" / "baileys").exists()

    # --------------------------------------------------------------- lifecycle
    async def connect(self) -> bool:
        """تشغيل الجسر وبدء الاتصال (أو عرض QR إن لم توجد جلسة)"""
        async with self._lock:
            if self._proc and self._proc.returncode is None:
                return True  # Single client only
            node_candidates = [
                Path(__file__).resolve().parent.parent.parent / "runtime" / "node" / "node.exe",
                Path("runtime/node/node.exe"),
                Path(shutil.which("node") or "")
            ]
            node = next((str(p.resolve()) for p in node_candidates if p and str(p) and p.exists()), None)
            if not node:
                self._set_error("Node.js غير مثبت أو غير موجود في PATH")
                return False
            if not self.bridge_ready():
                self._set_error("اعتماديات الجسر غير مثبتة: npm install داخل connectors/whatsapp/bridge")
                return False

            self.auth_dir.mkdir(parents=True, exist_ok=True)
            self.last_error = None
            self.qr = None
            self._set_state("connecting")
            try:
                kwargs = {}
                if sys.platform == "win32":
                    kwargs["creationflags"] = 0x08000000  # CREATE_NO_WINDOW
                self._proc = await asyncio.create_subprocess_exec(
                    node, str(BRIDGE_DIR / "bridge.mjs"), str(self.auth_dir.resolve()),
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    cwd=str(BRIDGE_DIR),
                    limit=4 * 1024 * 1024,
                    **kwargs,
                )
            except Exception as e:
                self._set_error(f"تعذر تشغيل جسر WhatsApp: {e}")
                return False
            self._reader_task = asyncio.create_task(self._read_loop(self._proc))
            logger.info("WhatsApp bridge started (pid=%s)", self._proc.pid)
            return True

    async def disconnect(self):
        """إيقاف الاتصال مع الإبقاء على الجلسة المحفوظة"""
        await self._send_cmd({"cmd": "stop"})
        await self._wait_exit()
        self.qr = None
        self.is_connected = False
        self.session_id = None
        self._set_state("disconnected")
        logger.info("WhatsApp disconnected (session kept)")

    async def logout(self):
        """فصل الحساب نهائياً وحذف بيانات الجلسة"""
        if self._proc and self._proc.returncode is None:
            await self._send_cmd({"cmd": "logout"})
            await self._wait_exit(timeout=8)
        shutil.rmtree(self.auth_dir, ignore_errors=True)
        self.me = None
        self.qr = None
        self.is_connected = False
        self.session_id = None
        self._set_state("disconnected")
        logger.info("WhatsApp logged out and session data removed")

    async def _wait_exit(self, timeout: float = 5):
        proc = self._proc
        if not proc:
            return
        try:
            await asyncio.wait_for(proc.wait(), timeout=timeout)
        except asyncio.TimeoutError:
            try:
                proc.kill()
            except ProcessLookupError:
                pass
        if self._reader_task:
            try:
                await asyncio.wait_for(self._reader_task, timeout=2)
            except Exception:
                pass
        self._proc = None

    async def _send_cmd(self, payload: Dict[str, Any]) -> bool:
        proc = self._proc
        if not proc or proc.returncode is not None or not proc.stdin:
            return False
        try:
            proc.stdin.write((json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8"))
            await proc.stdin.drain()
            return True
        except Exception as e:
            logger.debug("Bridge write failed: %s", e)
            return False

    async def send_message(self, recipient: str, content: str,
                           quoted_id: Optional[str] = None,
                           quoted_text: Optional[str] = None,
                           quoted_from_me: bool = False,
                           quoted_participant: Optional[str] = None,
                           audio_base64: Optional[str] = None,
                           is_voice: bool = True,
                           image_base64: Optional[str] = None,
                           document_base64: Optional[str] = None,
                           filename: Optional[str] = None,
                           mimetype: Optional[str] = None,
                           caption: Optional[str] = None,
                           timeout: float = 40) -> bool:
        """إرسال رسالة نصية أو صوتية أو صورة أو مستند/ملف مع إمكانية الاقتباس والرد المباشر (Reply/Quote)"""
        if not self.is_connected:
            return False
        to = recipient if "@" in recipient else f"{_digits(recipient)}@s.whatsapp.net"
        self._req_counter += 1
        req_id = str(self._req_counter)
        fut = asyncio.get_running_loop().create_future()
        self._send_waiters[req_id] = fut
        payload = {
            "cmd": "send",
            "to": to,
            "text": content,
            "req_id": req_id
        }
        if audio_base64:
            payload["audio_base64"] = audio_base64
            payload["is_voice"] = is_voice
            payload["mimetype"] = mimetype or "audio/ogg; codecs=opus"
        elif image_base64:
            payload["image_base64"] = image_base64
            if caption:
                payload["caption"] = caption
        elif document_base64:
            payload["document_base64"] = document_base64
            payload["filename"] = filename or "file.bin"
            payload["mimetype"] = mimetype or "application/octet-stream"
            if caption:
                payload["caption"] = caption

        if quoted_id:
            payload["quoted_id"] = quoted_id
            payload["quoted_text"] = quoted_text or ""
            payload["quoted_from_me"] = quoted_from_me
            if quoted_participant:
                payload["quoted_participant"] = quoted_participant
        if not await self._send_cmd(payload):
            self._send_waiters.pop(req_id, None)
            return False
        try:
            return bool(await asyncio.wait_for(fut, timeout))
        except asyncio.TimeoutError:
            return False
        finally:
            self._send_waiters.pop(req_id, None)

    async def send_presence(self, recipient: str, presence_type: str = "composing") -> bool:
        """إرسال حالة التواجد/الكتابة (composing = writing/typing، paused = توقف)"""
        if not self.is_connected:
            return False
        to = recipient if "@" in recipient else f"{_digits(recipient)}@s.whatsapp.net"
        return await self._send_cmd({"cmd": "presence", "to": to, "type": presence_type})

    # ------------------------------------------------------------ bridge I/O
    async def _read_loop(self, proc: asyncio.subprocess.Process):
        assert proc.stdout
        try:
            while True:
                line = await proc.stdout.readline()
                if not line:
                    break
                try:
                    evt = json.loads(line.decode("utf-8", "replace"))
                except json.JSONDecodeError:
                    continue
                try:
                    await self._handle_event(evt)
                except Exception as e:
                    logger.error("WhatsApp event handling error: %s", e)
        finally:
            code = await proc.wait()
            if proc is self._proc or self._proc is None:
                self.is_connected = False
                self.qr = None
                if code not in (0, None) and self.state != "error":
                    err = b""
                    if proc.stderr:
                        try:
                            err = await asyncio.wait_for(proc.stderr.read(2000), 1)
                        except Exception:
                            pass
                    self._set_error(self.last_error or f"توقف جسر WhatsApp (code {code}) {err.decode('utf-8', 'replace')[:300]}".strip())
                elif self.state != "error":
                    self._set_state("disconnected")

    async def _handle_event(self, evt: Dict[str, Any]):
        kind = evt.get("event")
        if kind == "status":
            st = evt.get("state", "")
            if st in self.STATES:
                if st != "qr":
                    self.qr = None if st == "connected" else self.qr
                self._set_state(st, extra={k: evt[k] for k in ("attempt", "delay_ms") if k in evt})
        elif kind == "qr":
            self.qr = evt.get("qr")
            self._set_state("qr")
        elif kind == "connected":
            self.me = evt.get("me") or {}
            self.is_connected = True
            self.qr = None
            self.session_id = f"wa_{datetime.now().strftime('%Y%m%d%H%M%S')}"
            self._set_state("connected")
        elif kind == "logged_out":
            self.me = None
            self.is_connected = False
        elif kind == "error":
            self.last_error = str(evt.get("message", ""))[:300]
            logger.warning("WhatsApp bridge error: %s", self.last_error)
        elif kind == "sent":
            fut = self._send_waiters.get(str(evt.get("req_id")))
            if fut and not fut.done():
                fut.set_result(bool(evt.get("ok")))
        elif kind == "message":
            await self._handle_incoming(evt)

    # -------------------------------------------------------- access policy
    def evaluate_message(self, evt: Dict[str, Any]) -> Optional[str]:
        """يُرجع None إن قُبلت الرسالة، أو سبب الرفض. الرفض هو الافتراضي."""
        if evt.get("is_group"):
            return "group"
        msg_id = evt.get("id")
        if not msg_id:
            return "no_id"
        if msg_id in self._seen_ids:
            return "duplicate"
        my_phone = _digits((self.me or {}).get("id", ""))
        chat_phone = _digits(evt.get("chat", ""))
        sender_phone = _digits(evt.get("sender_pn") or "") or (
            chat_phone if str(evt.get("sender", "")).endswith("@s.whatsapp.net") else ""
        )
        is_from_me = bool(evt.get("from_me"))

        # self-chat mode: رسائل ترسلها لنفسك
        if self.mode == "self-chat":
            if not is_from_me:
                return "not_self"
            if my_phone and chat_phone != my_phone and _digits(evt.get("sender_pn") or "") != my_phone:
                return "not_self_chat"
            return None

        # bot mode:
        # إذا كانت الرسالة من الرقم المربوط نفسه (from_me) لكن في محادثته مع نفسه (Saved Messages)
        if is_from_me:
            if my_phone and (chat_phone == my_phone or _digits(evt.get("sender_pn") or "") == my_phone):
                logger.info("WhatsApp bot mode accepted self-chat message from connected device.")
            else:
                return "from_me"

        allowed = [_digits(u) for u in self.allowed_users if _digits(u)]
        if not allowed:
            return "no_allowlist"
        if not sender_phone:
            return "unknown_sender"

        # مطابقة رقم الهاتف بدقة:
        # إذا كان متطابقاً تماماً، أو إذا تطابقت الأرقام مع مفتاح الدولة (7 أرقام على الأقل) لمنع تطابق أرقام قصيرة وهمية
        def _match_phone(s: str, a: str) -> bool:
            if not s or not a:
                return False
            if s == a:
                return True
            if min(len(s), len(a)) >= 7:
                return s.endswith(a) or a.endswith(s)
            return False

        if not any(_match_phone(sender_phone, u) for u in allowed):
            logger.info("WhatsApp message rejected: sender '%s' not in allowed users (%s)", sender_phone, allowed)
            return "not_allowed"

        # التحقق من الكلمات المفتاحية للتنشيط (Activation Keywords) للأرقام المسموحة
        keywords = [str(k).strip() for k in self.activation_keywords if str(k).strip()]
        if keywords:
            media = evt.get("media")
            has_media = bool(media and (media.get("data_base64") or media.get("type")))
            raw_text = str(evt.get("text") or "")

            # إذا كانت الرسالة نصية عادية بدون وسائط، نتحقق من الكلمة المفتاحية
            if not has_media:
                from connectors.whatsapp.whatsapp_manager import _matches_activation_keyword
                if not _matches_activation_keyword(raw_text, keywords):
                    logger.info("WhatsApp text message rejected: missing activation keywords (%s) in '%s'", keywords, raw_text)
                    return "no_keyword"

        return None

    async def _handle_incoming(self, evt: Dict[str, Any]):
        self.stats["received"] += 1
        reason = self.evaluate_message(evt)
        if reason:
            if reason != "duplicate":
                self.stats["rejected"] += 1
            logger.info("WhatsApp message rejected (%s)", reason)  # never log content
            return
        self._seen_ids.append(evt["id"])
        self.stats["accepted"] += 1
        logger.info("WhatsApp message accepted id=%s…", str(evt["id"])[:6])
        if self.on_message_callback:
            msg = {
                "channel": "whatsapp",
                "message_id": evt["id"],
                "chat_id": evt.get("chat"),
                "sender": evt.get("sender_pn") or evt.get("sender"),
                "from_me": bool(evt.get("from_me")),
                "text": evt.get("text", ""),
                "media": evt.get("media"),
                "timestamp": evt.get("ts"),
            }
            res = self.on_message_callback(msg)
            if asyncio.iscoroutine(res):
                await res
        self._notify_status_change()

    # ---------------------------------------------------------------- status
    def _set_error(self, message: str):
        self.last_error = message
        self.is_connected = False
        logger.error("WhatsApp: %s", message)
        self._set_state("error")

    def _set_state(self, state: str, extra: Optional[Dict[str, Any]] = None):
        self.state = state
        self.is_connected = state == "connected"
        self._notify_status_change(extra)

    def set_message_callback(self, callback: Callable):
        self.on_message_callback = callback

    def _notify_status_change(self, extra: Optional[Dict[str, Any]] = None):
        if self.on_status_change:
            try:
                res = self.on_status_change({**self.get_status(), **(extra or {})})
                if asyncio.iscoroutine(res):
                    asyncio.create_task(res)
            except Exception as e:
                logger.error(f"Error in status callback: {e}")

    def is_allowed_user(self, user_id: str) -> bool:
        allowed = [_digits(u) for u in self.allowed_users if _digits(u)]
        return bool(allowed) and _digits(user_id) in allowed

    def get_status(self) -> Dict[str, Any]:
        """حالة الاتصال (بدون أي أسرار)"""
        return {
            "platform": "whatsapp",
            "state": self.state,
            "mode": self.mode,
            "is_connected": self.is_connected,
            "session_id": self.session_id,
            "enabled": self.enabled,
            "has_session": self.has_session(),
            "bridge_ready": self.bridge_ready(),
            "node_available": bool(shutil.which("node")),
            "me": {"phone": (self.me or {}).get("phone", ""), "name": (self.me or {}).get("name", "")} if self.me else None,
            "qr": self.qr if self.state == "qr" else None,
            "error": self.last_error,
            "stats": dict(self.stats),
            "timestamp": datetime.now().isoformat(),
        }
