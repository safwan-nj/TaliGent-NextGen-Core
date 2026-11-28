"""
TaliGent-NextGen CLI — Full-Featured Terminal Control Interface.
Shares the exact CoreEngine, ToolRegistry, VisionProvider, CapabilityManager,
SoulManager, SessionManager, ProviderManager, and BusManager architecture
used by headless_server.py / web_ui.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import socket
import sys
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

# Ensure UTF-8 output on Windows terminals
if sys.platform == "win32":
    try:
        if sys.stdin and hasattr(sys.stdin, "reconfigure"):
            sys.stdin.reconfigure(encoding="utf-8-sig", errors="replace")
        if sys.stdout and hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        if sys.stderr and hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    # Enable Per-Monitor DPI Awareness on Windows so mouse coordinates match physical screen pixels
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            import ctypes
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

# Built-in provider presets matching web_ui/src/constants/config.js
PROVIDER_PRESETS: Dict[str, Dict[str, str]] = {
    "lm_studio": {
        "name": "LM Studio Local",
        "type": "lm_studio",
        "base_url": "http://127.0.0.1:1234/v1",
        "default_model": "qwen3.5-27b-claude-4.6-opus-reasoning-distilled",
    },
    "ollama": {
        "name": "Ollama Local",
        "type": "custom",
        "base_url": "http://127.0.0.1:11434/v1",
        "default_model": "qwen2.5-coder:32b",
    },
    "gemini": {
        "name": "Google Gemini",
        "type": "custom",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "default_model": "gemini-2.5-pro",
    },
    "openai": {
        "name": "OpenAI (ChatGPT)",
        "type": "openai",
        "base_url": "https://api.openai.com/v1",
        "default_model": "gpt-4o",
    },
    "claude": {
        "name": "Anthropic (Claude)",
        "type": "custom",
        "base_url": "https://api.anthropic.com/v1",
        "default_model": "claude-sonnet-4-20250514",
    },
    "deepseek": {
        "name": "DeepSeek",
        "type": "custom",
        "base_url": "https://api.deepseek.com/v1",
        "default_model": "deepseek-chat",
    },
    "qwen": {
        "name": "Alibaba Qwen (DashScope)",
        "type": "custom",
        "base_url": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
        "default_model": "qwen-max",
    },
    "openrouter": {
        "name": "OpenRouter",
        "type": "custom",
        "base_url": "https://openrouter.ai/api/v1",
        "default_model": "anthropic/claude-3.7-sonnet",
    },
    "groq": {
        "name": "Groq",
        "type": "custom",
        "base_url": "https://api.groq.com/openai/v1",
        "default_model": "llama-3.3-70b-versatile",
    },
    "mistral": {
        "name": "Mistral AI",
        "type": "custom",
        "base_url": "https://api.mistral.ai/v1",
        "default_model": "mistral-large-latest",
    },
    "grok": {
        "name": "xAI (Grok)",
        "type": "custom",
        "base_url": "https://api.x.ai/v1",
        "default_model": "grok-3",
    },
    "opencodezen": {
        "name": "OpenCode Zen",
        "type": "custom",
        "base_url": "https://opencode.ai/zen/v1",
        "default_model": "claude-sonnet-4",
    },
    "omniroute": {
        "name": "OmniRoute (AI Gateway)",
        "type": "custom",
        "base_url": "http://localhost:20128/v1",
        "default_model": "auto",
    },
    "zai": {
        "name": "Z.ai (Zhipu GLM)",
        "type": "custom",
        "base_url": "https://api.z.ai/api/paas/v4",
        "default_model": "glm-4.5",
    },
    "zai_coding": {
        "name": "Z.ai (GLM Coding Plan)",
        "type": "custom",
        "base_url": "https://api.z.ai/api/coding/paas/v4",
        "default_model": "glm-4.5",
    },
    "custom": {
        "name": "Custom Provider",
        "type": "custom",
        "base_url": "http://localhost:8000/v1",
        "default_model": "custom-model",
    },
}

CLI_HELP_TOPICS: Dict[str, str] = {
    "engine": """[أوامر المحرك وتنفيذ المهام / Engine & Execution]
  <أي نص عادي>          إرسال هدف جديد للمحرك (أو إضافته للطابور إذا كان مشغولاً)
  /steer <توجيه>          توجيه فوري للمسار أثناء عمل الوكيل دون إعادة البدء من الصفر
  /stop | /cancel         إيقاف المهمة الحالية وتوليد الموديل فوراً
  /resume                 استئناف التنفيذ بعد تجميد الماوس (User Override Freeze)
  /clear                  مسح الجلسة الحالية وذاكرة المحادثة في المحرك
  /compact                ضغط السياق يدوياً بتلخيص الخطوات القديمة عبر الموديل
  /context                عرض إحصائيات استهلاك نافذة السياق (Tokens / Limit)
  /queue                  عرض الأهداف المنتظرة في الطابور
  /queue-remove <index>   حذف هدف محدد من الطابور (افتراضياً الأخير)
  /queue-clear            مسح جميع الأهداف في الطابور""",
    "provider": """[أوامر المزودات والنماذج والتفكير / Providers, Models & Reasoning]
  /provider                         عرض المزود النشط حالياً وإعداداته
  /provider list                    عرض المزودات المحفوظة وقائمة القوالب الجاهزة (Presets)
  /provider use <id_or_preset>      تفعيل مزود محفوظ أو قالب جاهز (مثل gemini, openai, ollama, openrouter...)
  /provider set <url> [model] [key] تعيين مزود مخصص مباشرة بالرابط والموديل والمفتاح
  /provider key <api_key>           تعيين أو تحديث مفتاح API للمزود النشط وحفظه
  /provider test                    اختبار الاتصال بالمزود النشط وجلب قائمة النماذج المتاحة
  /model                            عرض النموذج النشط وحجم نافذة السياق
  /model <model_name>               تبديل النموذج ديناميكياً مع تحديث نافذة السياق تلقائياً
  /reasoning [on|off|auto] [effort] ضبط التفكير العميق (effort: low | medium | high)
  /reviewer [on|off]                تفعيل/تعطيل المراجع التلقائي (Auto-Reviewer)
  /auto-compact [on|off]            تفعيل/تعطيل الضغط التلقائي للسياق""",
    "tools": """[أوامر الأدوات / Tools Control]
  /tools                  عرض جميع الأدوات المسجلة (28+ أداة) وحالتها (مفعّلة / معطّلة)
  /tool-enable <name>     تفعيل أداة معينة وحفظ الحالة في data/tools_config.json
  /tool-disable <name>    تعطيل أداة معينة وحفظ الحالة في data/tools_config.json""",
    "skills": """[أوامر المهارات الذاتية / Skills Control]
  /skills                 عرض المهارات المخصصة المحفوظة والمهارات النشطة
  /skill-enable <name>    تفعيل مهارة متخصصة للوكيل
  /skill-disable <name>   تعطيل مهارة نشطة""",
    "security": """[أوامر الأمان والقدرات ومساحة العمل / Security, Capabilities & Workspace]
  /status                           عرض تقرير شامل لحالة المحرك والقدرات والمزود والأمان
  /workspace [path|off]             تفعيل عزل مجلد مشروع محدد أو off للوضع العام
  /extra-roots [p1;p2|clear]        إضافة مجلدات إضافية مسموحة للمشروع أو مسحها
  /security [scope] [on|off]        ضبط الصلاحيات: read, write, edit, delete, sysread, yolo
  /yolo [on|off|safe|file_ops|full] التبديل السريع بين مستويات الاستقلالية
  /mouse-enable | /mouse-disable    السماح أو منع التحكم بالماوس الحقيقي
  /vision-enable | /vision-disable  السماح أو منع التقاط الشاشة والرؤية البصرية
  /calibrate                        عرض مقاييس الشاشة أو تشغيل معالج المعايرة""",
    "souls": """[أوامر الشخصيات / Souls]
  /souls                  عرض جميع الشخصيات (المدمجة والمخصصة) مع تحديد النشطة
  /soul <id>              تغيير شخصية الوكيل النشطة (مثل: playful, professional, software_engineer...)""",
    "sessions": """[أوامر الجلسات / Sessions]
  /sessions               عرض قائمة الجلسات المحفوظة في data/sessions.json
  /session save [title]   حفظ المحادثة الحالية كجلسة في السجل
  /session load <id>      تحميل محادثة سابقة إلى سياق المحرك الحالي
  /session delete <id>    حذف جلسة محفوظة""",
    "whatsapp": """[أوامر موصل واتساب / WhatsApp Connector]
  /whatsapp status        عرض حالة اتصال جسر واتساب
  /whatsapp start         تشغيل موصل واتساب وربطه بالمحرك
  /whatsapp stop          إيقاف موصل واتساب""",
}


def _configure_logging(verbose: bool = False) -> None:
    level = logging.INFO if verbose else logging.WARNING
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        force=True,
    )
    if not verbose:
        logging.getLogger("CLI_Launcher").setLevel(logging.INFO)


logger = logging.getLogger("CLI_Launcher")


def _is_port_available(host: str, port: int) -> bool:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.4)
            return s.connect_ex((host, port)) != 0
    except Exception:
        return True


def _normalize_base_url(url: str) -> str:
    clean_url = (url or "").strip().rstrip("/")
    if "generativelanguage.googleapis.com" in clean_url.lower() and not clean_url.endswith("/openai"):
        clean_url = "https://generativelanguage.googleapis.com/v1beta/openai"
    return clean_url


def _format_args(args: Dict[str, Any], max_len: int = 160) -> str:
    try:
        raw = json.dumps(args, ensure_ascii=False)
    except Exception:
        raw = str(args)
    if len(raw) > max_len:
        return raw[:max_len] + "..."
    return raw


def _save_disabled_tools(disabled_tools: set) -> None:
    tools_path = get_data_file("data/tools_config.json")
    tools_path.parent.mkdir(parents=True, exist_ok=True)
    existing: Dict[str, Any] = {}
    if tools_path.exists():
        try:
            with open(tools_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                if isinstance(loaded, dict):
                    existing = loaded
        except Exception:
            pass
    existing["disabled_tools"] = sorted(disabled_tools)
    with open(tools_path, "w", encoding="utf-8") as f:
        json.dump(existing, f, indent=2, ensure_ascii=False)


def _print_overview_help() -> None:
    print(
        "\n" + "=" * 68 + "\n"
        "TaliGent-NextGen CLI — دليل الأوامر السريع\n"
        "للتفاصيل الكاملة راجع ملف: CLI_HELP.md\n"
        "أو اكتب: /help <topic>  (المواضيع: engine, provider, tools, skills, security, souls, sessions, whatsapp)\n"
        + "-" * 68 + "\n"
        + CLI_HELP_TOPICS["engine"] + "\n\n"
        + CLI_HELP_TOPICS["provider"] + "\n\n"
        + CLI_HELP_TOPICS["tools"] + "\n\n"
        + CLI_HELP_TOPICS["skills"] + "\n\n"
        + CLI_HELP_TOPICS["security"] + "\n\n"
        + CLI_HELP_TOPICS["souls"] + "\n\n"
        + CLI_HELP_TOPICS["sessions"] + "\n\n"
        + CLI_HELP_TOPICS["whatsapp"] + "\n"
        + "  /logs [on|off]          تفعيل/تعطيل سجلات النظام التفصيلية (INFO logs)\n"
        + "  exit | quit | /exit     إغلاق واجهة CLI والمحرك بأمان\n"
        + "=" * 68
    )


class CLIConsole:
    """Coordinates terminal I/O, bus event streaming, permission prompts, and interactive commands."""

    def __init__(
        self,
        config: AppConfig,
        engine: CoreEngine,
        llm_client: LLMClient,
        tool_registry: Any,
        bus_manager: Any,
        freeze_controller: FreezeController,
        session_manager: SessionManager,
        verbose: bool = False,
    ) -> None:
        self.config = config
        self.engine = engine
        self.llm = llm_client
        self.tools = tool_registry
        self.bus = bus_manager
        self.freeze = freeze_controller
        self.sessions = session_manager
        self.provider_mgr = get_provider_manager()
        self.active_provider_id = "config_default"
        self.whatsapp_manager: Optional[Any] = None
        self.whatsapp_task: Optional[asyncio.Task] = None
        self.verbose = verbose

        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._input_queue: asyncio.Queue[Optional[str]] = asyncio.Queue()
        self._pending_permission: Optional[Tuple[str, asyncio.Future]] = None
        self._pending_credential: Optional[Tuple[List[str], Dict[str, str], asyncio.Future]] = None
        self._goal_done_event = asyncio.Event()
        self._saw_busy = False
        self._prompt_visible = False

    def start_stdin_reader(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

        def _reader() -> None:
            while True:
                try:
                    line = sys.stdin.readline()
                except Exception:
                    line = ""
                if not line:
                    loop.call_soon_threadsafe(self._input_queue.put_nowait, None)
                    break
                loop.call_soon_threadsafe(self._input_queue.put_nowait, line.rstrip("\r\n"))

        t = threading.Thread(target=_reader, name="CLI-StdinReader", daemon=True)
        t.start()

    def show_prompt(self, text: str = "User Goal > ") -> None:
        sys.stdout.write(text)
        sys.stdout.flush()
        self._prompt_visible = True

    def emit(self, text: str, reprompt: bool = True) -> None:
        if self._prompt_visible:
            sys.stdout.write("\n")
            self._prompt_visible = False
        print(text, flush=True)
        if reprompt:
            if self._pending_permission:
                self.show_prompt("Permission [y/n] > ")
            elif self._pending_credential:
                fields, collected, _ = self._pending_credential
                next_field = fields[len(collected)]
                self.show_prompt(f"Credential ({next_field}) > ")
            else:
                self.show_prompt()

    async def on_bus_message(self, msg: Any) -> None:
        if isinstance(msg, Thought):
            self.emit(f"💭 {msg.text}")
        elif isinstance(msg, ToolCall):
            self.emit(f"🛠️  Tool: {msg.name}({_format_args(msg.args)})")
        elif isinstance(msg, ToolResult):
            if msg.ok:
                out = (msg.output or "").strip()
                if len(out) > 600:
                    out = out[:600] + "\n... [مقتطع للعرض]"
                suffix = f"\n   {out}" if out else ""
                self.emit(f"✅ Result ({msg.duration_ms:.0f}ms){suffix}")
            else:
                err = (msg.error or "Unknown error").strip()
                self.emit(f"❌ Error ({msg.duration_ms:.0f}ms): {err}")
        elif isinstance(msg, AssistantResponse):
            meta = []
            if getattr(msg, "duration_sec", 0):
                meta.append(f"{msg.duration_sec:.1f}s")
            if getattr(msg, "tokens", 0):
                meta.append(f"{msg.tokens} tok")
            meta_str = f" ({', '.join(meta)})" if meta else ""
            self.emit(f"\n🤖 TaliGent{meta_str}:\n{msg.text}\n")
            if getattr(msg, "is_completion", False):
                self._goal_done_event.set()
        elif isinstance(msg, FreezeEvent):
            if msg.frozen:
                self.emit(f"🧊 FREEZE: {msg.reason} — اكتب /resume للمتابعة أو /stop للإيقاف.")
            else:
                self.emit("▶️ تم استئناف التنفيذ.")
        elif isinstance(msg, PermissionRequest):
            loop = asyncio.get_running_loop()
            fut = loop.create_future()
            self._pending_permission = (msg.capability, fut)
            self.emit(
                f"\n🔐 طلب إذن [{msg.capability}]: {msg.reason}\n"
                "   هل تسمح بالمتابعة؟ (y/n)"
            )
        elif isinstance(msg, StateChange):
            if msg.state != EngineState.IDLE.value:
                self._saw_busy = True
            elif self._saw_busy:
                self._saw_busy = False
                self._goal_done_event.set()
            if self.verbose:
                self.emit(f"⚡ State -> {msg.state}")
        elif isinstance(msg, Log) and self.verbose:
            self.emit(f"[{msg.level}] {msg.msg}")

    async def request_credential(
        self, title: str, fields: List[str], reason: str
    ) -> Optional[Dict[str, str]]:
        """Interactive Zero-Retention credential prompt routed through the unified stdin queue."""
        loop = asyncio.get_running_loop()
        fut: asyncio.Future = loop.create_future()
        self._pending_credential = (list(fields), {}, fut)
        self.emit(
            f"\n🔑 {title}\n"
            f"   السبب: {reason}\n"
            f"   الحقول المطلوبة: {', '.join(fields)} (اكتب /cancel للإلغاء)"
        )
        try:
            return await asyncio.wait_for(fut, timeout=180.0)
        except Exception:
            self._pending_credential = None
            return None

    async def apply_model(self, model_name: str) -> int:
        if model_name:
            self.llm.model_name = model_name
        cw = await LLMClient.fetch_model_context_window(
            self.llm.base_url, self.llm.api_key, self.llm.model_name
        )
        if getattr(self.config, "llm", None) and cw:
            self.config.llm.context_window = cw
        return cw

    async def apply_provider_config(
        self, provider: str, base_url: str, api_key: Optional[str], model_name: str
    ) -> int:
        if base_url:
            self.llm.base_url = _normalize_base_url(base_url)
        if api_key is not None:
            self.llm.api_key = api_key
        if model_name:
            self.llm.model_name = model_name
        if provider:
            self.active_provider_id = provider
        cw = await LLMClient.fetch_model_context_window(
            self.llm.base_url, self.llm.api_key, self.llm.model_name
        )
        if getattr(self.config, "llm", None) and cw:
            self.config.llm.context_window = cw
        return cw

    async def start_whatsapp(self) -> str:
        if self.whatsapp_manager is not None:
            return "ℹ️ موصل واتساب مهيّأ بالفعل."
        try:
            from connectors.whatsapp.whatsapp_manager import WhatsAppManager

            self.whatsapp_manager = WhatsAppManager(
                broadcast=self.bus.broadcast_raw,
                session_manager=self.sessions,
                llm_client=self.llm,
                engine=self.engine,
            )
            self.whatsapp_manager.goal_handler = self.engine.set_goal
            self.bus.whatsapp_handler = self.whatsapp_manager.handle_command
            self.tools.whatsapp_manager = self.whatsapp_manager
            self.engine.whatsapp_manager = self.whatsapp_manager

            async def _on_wa_bus(msg_obj: Any) -> None:
                if getattr(msg_obj, "type", None) == "assistant_response":
                    resp_text = getattr(msg_obj, "text", "")
                    if resp_text and self.whatsapp_manager:
                        await self.whatsapp_manager.on_engine_assistant_response(resp_text)

            self.bus.add_listener(_on_wa_bus)
            self.whatsapp_task = asyncio.create_task(self.whatsapp_manager.start())
            return "✅ تم تشغيل موصل واتساب وربطه بالمحرك الأساسي."
        except Exception as e:
            self.whatsapp_manager = None
            return f"❌ تعذر تشغيل موصل واتساب: {e}"

    def _print_status(self) -> None:
        stats = self.engine.get_context_stats()
        active_soul = soul_manager.get_active_soul()
        reasoning_state = (
            "AUTO"
            if getattr(self.llm, "reasoning_enabled", None) is None
            else ("ON" if self.llm.reasoning_enabled else "OFF")
        )
        effort = getattr(self.llm, "reasoning_effort", "") or "default"
        disabled_cnt = len(getattr(self.tools, "disabled_tools", set()))
        total_tools = len(getattr(self.tools, "tools", {}))
        custom_skills = self.tools.skill_manager.list_skills()
        print("\n=== TALI-GENT CLI STATUS ===")
        print(f"- Engine State:    {self.engine.state.value}")
        print(f"- Current Goal:    {self.engine.current_goal or '(idle)'}")
        print(f"- Queued Goals:    {len(self.engine.goal_queue)}")
        print(f"- Active Soul:     {active_soul.icon} {active_soul.id} ({active_soul.name})")
        print(f"- LLM Provider:    {self.active_provider_id} @ {self.llm.base_url}")
        print(f"- Active Model:    {self.llm.model_name}")
        print(f"- API Key Set:     {'YES' if bool(self.llm.api_key) else 'NO'}")
        print(f"- Context Usage:   {stats['current_tokens']} / {stats['limit_tokens']} tokens ({stats['percentage']:.1f}%)")
        print(f"- Reasoning:       {reasoning_state} (effort: {effort})")
        print(f"- Auto-Reviewer:   {'ON' if self.engine.auto_reviewer_enabled else 'OFF'}")
        print(f"- Auto-Compact:    {'ON' if stats['is_auto_compact'] else 'OFF'}")
        print(f"- YOLO Mode:       {self.engine.yolo_mode}")
        print(f"- Registered Tools:{total_tools} (disabled: {disabled_cnt})")
        print(f"- Custom Skills:   {len(custom_skills)}")
        print("=============================")
        print(capabilities.get_status_text())

    async def handle_slash_command(self, text: str) -> Optional[bool]:
        """Handle CLI slash commands. Returns False to exit, True if handled, None if not a slash cmd."""
        stripped = text.strip()
        lower = stripped.lower()

        if lower in ("exit", "quit", "/exit", "/quit"):
            return False

        if not stripped.startswith("/"):
            return None

        parts = stripped.split(maxsplit=1)
        cmd = parts[0].lower()
        arg = parts[1].strip() if len(parts) > 1 else ""

        # ---- Help ----
        if cmd in ("/help", "/commands"):
            if arg and arg.lower() in CLI_HELP_TOPICS:
                print("\n" + CLI_HELP_TOPICS[arg.lower()])
            else:
                _print_overview_help()
            return True

        # ---- Engine & Execution ----
        if cmd == "/steer":
            if not arg:
                print("⚠️ الصيغة: /steer <التوجيه الفوري>")
            else:
                self.engine.inject_steering_directive(arg)
                print(f"🎯 تم إرسال التوجيه الفوري للمحرك: {arg}")
            return True

        if cmd in ("/stop", "/cancel"):
            self.engine.cancel_current_goal()
            print("🛑 تم إرسال إشارة إيقاف المهمة الحالية وتوليد الموديل.")
            return True

        if cmd == "/resume":
            self.freeze.resume()
            print("▶️ تم إرسال إشارة الاستئناف.")
            return True

        if cmd == "/clear":
            self.engine.clear_session()
            print("🧹 تم مسح الجلسة الحالية وذاكرة المحادثة.")
            return True

        if cmd == "/compact":
            stats = await self.engine.manual_compact_context()
            print(f"🧠 تم ضغط السياق: {stats['current_tokens']} / {stats['limit_tokens']} tokens ({stats['percentage']:.1f}%)")
            return True

        if cmd == "/context":
            stats = self.engine.get_context_stats()
            print(
                f"📊 Context: {stats['current_tokens']} / {stats['limit_tokens']} tokens "
                f"({stats['percentage']:.1f}%) | Steps: {stats['history_steps']} | Queue: {stats['queue_count']}"
            )
            return True

        if cmd == "/queue":
            q = self.engine.get_queued_goals()
            if not q:
                print("📭 طابور الأهداف فارغ.")
            else:
                print("📋 الأهداف المنتظرة في الطابور:")
                for idx, item in enumerate(q):
                    print(f"  [{idx}] {item}")
            return True

        if cmd == "/queue-clear":
            cnt = self.engine.clear_goal_queue()
            print(f"🗑️ تم مسح {cnt} هدف من الطابور.")
            return True

        if cmd == "/queue-remove":
            idx = int(arg) if arg.lstrip("-").isdigit() else -1
            removed = self.engine.remove_queued_goal(idx)
            print(f"🗑️ تم حذف: {removed}" if removed else "📭 لا يوجد هدف بهذا الفهرس.")
            return True

        # ---- Status & Logs ----
        if cmd in ("/status", "/caps"):
            self._print_status()
            return True

        if cmd == "/logs":
            flag = arg.lower()
            if flag in ("on", "true", "1"):
                self.verbose = True
            elif flag in ("off", "false", "0"):
                self.verbose = False
            else:
                self.verbose = not self.verbose
            _configure_logging(self.verbose)
            print(f"📝 السجلات التفصيلية (INFO): {'ON' if self.verbose else 'OFF'}")
            return True

        # ---- Providers & Models ----
        if cmd == "/provider":
            await self._handle_provider_cmd(arg)
            return True

        if cmd == "/model":
            if not arg:
                cw = getattr(self.config.llm, "context_window", 128000)
                print(f"🤖 النموذج النشط: {self.llm.model_name} (نافذة السياق: {cw} tokens)")
            else:
                cw = await self.apply_model(arg)
                print(f"✅ تم التبديل إلى النموذج: {self.llm.model_name} (Context Window: {cw} tokens)")
            return True

        if cmd == "/reasoning":
            tokens = arg.lower().split()
            if not tokens:
                cur_en = getattr(self.llm, "reasoning_enabled", None)
                cur_ef = getattr(self.llm, "reasoning_effort", "") or "default"
                print(f"🧠 Reasoning: enabled={cur_en} | effort={cur_ef}")
                return True
            for tok in tokens:
                if tok in ("on", "true", "enable"):
                    self.llm.reasoning_enabled = True
                elif tok in ("off", "false", "disable"):
                    self.llm.reasoning_enabled = False
                elif tok in ("auto", "default", "none"):
                    self.llm.reasoning_enabled = None
                elif tok in ("low", "medium", "high"):
                    self.llm.reasoning_effort = tok
                    if getattr(self.llm, "reasoning_enabled", None) is None:
                        self.llm.reasoning_enabled = True
                else:
                    print(f"⚠️ خيار غير معروف '{tok}'. استخدم: on|off|auto و low|medium|high")
                    return True
            print(
                f"✅ Reasoning محدث -> enabled={getattr(self.llm, 'reasoning_enabled', None)}, "
                f"effort={getattr(self.llm, 'reasoning_effort', '') or 'default'}"
            )
            return True

        if cmd == "/reviewer":
            flag = arg.lower()
            if flag in ("on", "true", "1"):
                self.engine.auto_reviewer_enabled = True
            elif flag in ("off", "false", "0"):
                self.engine.auto_reviewer_enabled = False
            else:
                self.engine.auto_reviewer_enabled = not self.engine.auto_reviewer_enabled
            print(f"🔍 المراجع التلقائي (Auto-Reviewer): {'ON' if self.engine.auto_reviewer_enabled else 'OFF'}")
            return True

        if cmd == "/auto-compact":
            flag = arg.lower()
            if flag in ("on", "true", "1"):
                val = True
            elif flag in ("off", "false", "0"):
                val = False
            else:
                val = not self.engine.is_auto_compact_enabled()
            self.engine.auto_compact_context = val
            capabilities.auto_compact_context = val
            self.provider_mgr.set_auto_compact_context(val)
            print(f"🧠 الضغط التلقائي للسياق: {'ON' if val else 'OFF'}")
            return True

        # ---- Tools & Skills ----
        if cmd in ("/tools", "/capabilities"):
            disabled = getattr(self.tools, "disabled_tools", set())
            all_tools = sorted(getattr(self.tools, "tools", {}).keys())
            print(f"\n🛠️  الأدوات المسجلة في ToolRegistry ({len(all_tools)} أداة):")
            for idx, tname in enumerate(all_tools, 1):
                st = "❌ DISABLED" if tname in disabled else "✅ ENABLED"
                print(f"  {idx:2d}. {tname:<24} [{st}]")
            return True

        if cmd == "/tool-enable":
            if not arg:
                print("⚠️ الصيغة: /tool-enable <tool_name>")
            elif arg not in self.tools.tools:
                print(f"❌ الأداة '{arg}' غير مسجلة. اكتب /tools لعرض الأسماء.")
            else:
                self.tools.disabled_tools.discard(arg)
                _save_disabled_tools(self.tools.disabled_tools)
                print(f"✅ تم تفعيل الأداة '{arg}' وحفظ الإعداد.")
            return True

        if cmd == "/tool-disable":
            if not arg:
                print("⚠️ الصيغة: /tool-disable <tool_name>")
            elif arg not in self.tools.tools:
                print(f"❌ الأداة '{arg}' غير مسجلة. اكتب /tools لعرض الأسماء.")
            else:
                self.tools.disabled_tools.add(arg)
                _save_disabled_tools(self.tools.disabled_tools)
                print(f"🚫 تم تعطيل الأداة '{arg}' وحفظ الإعداد.")
            return True

        if cmd == "/skills":
            custom = self.tools.skill_manager.list_skills()
            print(f"\n🧬 المهارات المخصصة المحفوظة ({len(custom)}):")
            if not custom:
                print("  (لا توجد مهارات مخصصة منشأة بعد — يمكن للوكيل إنشاؤها عبر create_skill)")
            for s in custom:
                print(f"  - {s.get('name')}: {s.get('description', '')}")
            active = sorted(capabilities.active_skills)
            print(f"✨ المهارات المفعّلة يدوياً: {', '.join(active) if active else '(none)'}")
            return True

        # ---- Workspace & Security ----
        if cmd == "/workspace":
            if not arg:
                print(f"📁 مساحة العمل الحالية: {capabilities.workspace_root or 'General System (No isolation)'}")
            elif arg.lower() in ("off", "none", "clear", "general"):
                print(capabilities.set_workspace(None))
            else:
                print(capabilities.set_workspace(arg))
            return True

        if cmd == "/extra-roots":
            if not arg:
                roots = getattr(capabilities, "extra_roots", [])
                print(f"📂 المجلدات الإضافية: {roots if roots else '(none)'}")
            elif arg.lower() in ("clear", "none", "off"):
                capabilities.set_extra_roots([])
                print("🧹 تم مسح المجلدات الإضافية.")
            else:
                roots = [r.strip() for r in arg.split(";") if r.strip()]
                capabilities.set_extra_roots(roots)
                print(f"✅ تم تعيين المجلدات الإضافية: {roots}")
            return True

        if cmd == "/security":
            self._handle_security_cmd(arg)
            return True

        if cmd == "/yolo":
            mode = arg.lower()
            if mode in ("on", "full", "true", "1"):
                capabilities.set_security_scopes(
                    allow_read=True, allow_write=True, allow_edit=True,
                    allow_delete=True, allow_system_read=True, full_yolo=True
                )
                self.engine.yolo_mode = "full"
                print("🔥 تم تفعيل وضع Full YOLO بالكامل.")
            elif mode in ("file_ops", "files"):
                capabilities.set_security_scopes(
                    allow_read=True, allow_write=True, allow_edit=True,
                    allow_delete=False, full_yolo=False
                )
                self.engine.yolo_mode = "file_ops"
                print("📂 تم التبديل إلى وضع File Ops (كتابة وتعديل تلقائي، حذف بإذن).")
            elif mode in ("off", "safe", "false", "0"):
                capabilities.set_security_scopes(allow_delete=False, full_yolo=False)
                self.engine.yolo_mode = "safe"
                print("🛡️ تم التبديل إلى الوضع الآمن (Safe Mode).")
            else:
                print(f"🛡️ وضع الاستقلالية الحالي: {self.engine.yolo_mode} (full_yolo={capabilities.full_yolo})")
            return True

        # ---- Souls ----
        if cmd == "/souls":
            active = soul_manager.get_active_soul()
            print("\n🎭 الشخصيات المتاحة (Souls):")
            for s in soul_manager.get_all_souls():
                mark = " <= ACTIVE" if s.id == active.id else ""
                print(f"  {s.icon} {s.id:<20} | {s.name}{mark}")
            return True

        if cmd == "/soul":
            if not arg:
                active = soul_manager.get_active_soul()
                print(f"🎭 الشخصية النشطة: {active.icon} {active.id} ({active.name})")
            else:
                ids = {s.id for s in soul_manager.get_all_souls()}
                if arg not in ids:
                    print(f"❌ الشخصية '{arg}' غير موجودة. اكتب /souls لعرض القائمة.")
                else:
                    soul_manager.set_active_soul(arg)
                    s = soul_manager.get_active_soul()
                    print(f"✅ تم تفعيل الشخصية: {s.icon} {s.name}")
            return True

        # ---- Sessions ----
        if cmd == "/sessions":
            all_s = self.sessions.get_all_sessions()
            print(f"\n💬 الجلسات المحفوظة ({len(all_s)}):")
            for s in all_s[:25]:
                ws = f" [{s.get('workspace_root')}]" if s.get("workspace_root") else ""
                msgs_n = len(s.get("messages", []))
                print(f"  - {s.get('id')} | {s.get('timestamp', '')} | {s.get('title', '')} ({msgs_n} msgs){ws}")
            return True

        if cmd == "/session":
            await self._handle_session_cmd(arg)
            return True

        # ---- WhatsApp ----
        if cmd == "/whatsapp":
            sub = arg.lower() or "status"
            if sub == "start":
                print(await self.start_whatsapp())
            elif sub == "status":
                if not self.whatsapp_manager:
                    print("📱 موصل واتساب غير مشغّل في هذه الجلسة. شغّله بـ: /whatsapp start")
                else:
                    res = await self.whatsapp_manager.handle_command("whatsapp_status", {})
                    print(json.dumps(res, ensure_ascii=False, indent=2))
            elif sub == "stop":
                if not self.whatsapp_manager:
                    print("ℹ️ موصل واتساب غير مشغّل.")
                else:
                    res = await self.whatsapp_manager.handle_command("whatsapp_stop", {})
                    print(json.dumps(res, ensure_ascii=False, indent=2))
            else:
                print("⚠️ الصيغة: /whatsapp [status|start|stop]")
            return True

        # ---- BrainDB ----
        if cmd == "/brain":
            from core.brain_db import brain_db
            parts_b = arg.split(None, 1)
            sub_b = parts_b[0].lower() if parts_b else "stats"
            rest_b = parts_b[1].strip() if len(parts_b) > 1 else ""
            if sub_b in ("stats", "status", "info"):
                st = brain_db.get_stats()
                print(
                    f"\n🧠 BrainDB ({st['db_path']}):\n"
                    f"  - Playbooks: {st['playbooks']}\n"
                    f"  - Tool Recipes: {st['tool_recipes']}\n"
                    f"  - Error Solutions: {st['error_solutions']}\n"
                    f"  - Negative Constraints: {st['negative_constraints']}\n"
                    f"  - Skills Catalog: {st['skills_catalog']}\n"
                )
            elif sub_b == "search":
                if not rest_b:
                    print("⚠️ الصيغة: /brain search <كلمات البحث>")
                else:
                    res = brain_db.query_for_goal(rest_b, limit=6)
                    print(res if res else "ℹ️ لا توجد نتائج مطابقة في BrainDB.")
            elif sub_b in ("sync", "sync-skills"):
                n = brain_db.sync_skills_to_registry(self.tools)
                print(f"✅ تم مزامنة {n} مهارة من BrainDB إلى ToolRegistry.")
            else:
                print("⚠️ الصيغة: /brain [stats|search <query>|sync-skills]")
            return True

        # ---- Calibrate ----
        if cmd in ("/calibrate", "/calib", "/screen-calibrate"):
            calibration_manager.detect_screen_metrics()
            print(
                f"🖥️  الشاشة: {calibration_manager.screen_width}x{calibration_manager.screen_height} | "
                f"Virtual: ({calibration_manager.virtual_left},{calibration_manager.virtual_top}) "
                f"{calibration_manager.virtual_width}x{calibration_manager.virtual_height} | "
                f"DPI Scale: {calibration_manager.dpi_scale:.2f} | Calibrated: {calibration_manager.is_calibrated}"
            )
            return True

        # Fallback to shared CapabilityManager slash commands (/mouse-*, /vision-*, /skill-*)
        cap_res = capabilities.handle_command(stripped)
        if cap_res is not None:
            print(cap_res)
            return True

        print(f"⚠️ أمر غير معروف '{cmd}'. اكتب /help لعرض الأوامر المتاحة.")
        return True

    async def _handle_provider_cmd(self, arg: str) -> None:
        if not arg:
            print(
                f"🌐 المزود النشط: {self.active_provider_id}\n"
                f"   URL:   {self.llm.base_url}\n"
                f"   Model: {self.llm.model_name}\n"
                f"   Key:   {'***' + self.llm.api_key[-4:] if len(self.llm.api_key) >= 4 else ('SET' if self.llm.api_key else 'NOT SET')}"
            )
            return

        parts = arg.split(maxsplit=1)
        sub = parts[0].lower()
        rest = parts[1].strip() if len(parts) > 1 else ""

        if sub == "list":
            print("\n📦 المزودات المحفوظة (data/providers.json):")
            for p in self.provider_mgr.list_providers():
                mark = " <= SAVED ACTIVE" if p.is_active else ""
                print(f"  - {p.id:<14} | {p.name:<22} | {p.base_url} | model={p.default_model}{mark}")
            print("\n⚡ القوالب الجاهزة (Presets للاستخدام مع /provider use <name>):")
            for pid, info in PROVIDER_PRESETS.items():
                print(f"  - {pid:<14} | {info['name']:<26} | {info['base_url']} (default: {info['default_model']})")
            return

        if sub == "use":
            if not rest:
                print("⚠️ الصيغة: /provider use <id_or_preset>")
                return
            key = rest.lower()
            saved = {p.id.lower(): p for p in self.provider_mgr.list_providers()}
            if key in saved:
                p = saved[key]
                self.provider_mgr.set_active_provider(p.id)
                cw = await self.apply_provider_config(p.id, p.base_url, p.api_key, p.default_model)
                print(f"✅ تم تفعيل المزود المحفوظ '{p.id}' ({self.llm.base_url}) | Model={self.llm.model_name} | Context={cw}")
                return
            if key in PROVIDER_PRESETS:
                preset = PROVIDER_PRESETS[key]
                existing_key = saved[key].api_key if key in saved else ""
                cfg = ProviderConfig(
                    id=key,
                    name=preset["name"],
                    type=preset["type"],
                    base_url=preset["base_url"],
                    api_key=existing_key,
                    default_model=preset["default_model"],
                    is_active=True,
                )
                self.provider_mgr.save_provider(cfg)
                self.provider_mgr.set_active_provider(key)
                cw = await self.apply_provider_config(key, cfg.base_url, cfg.api_key, cfg.default_model)
                print(f"✅ تم تفعيل القالب '{key}' ({self.llm.base_url}) | Model={self.llm.model_name} | Context={cw}")
                if not cfg.api_key and key not in ("lm_studio", "ollama", "omniroute"):
                    print("ℹ️ لتعيين مفتاح API اكتب: /provider key <YOUR_API_KEY>")
                return
            print(f"❌ لم يتم العثور على المزود '{rest}'. اكتب /provider list لعرض الخيارات.")
            return

        if sub == "set":
            tokens = rest.split()
            if not tokens:
                print("⚠️ الصيغة: /provider set <base_url> [model] [api_key]")
                return
            url = _normalize_base_url(tokens[0])
            model = tokens[1] if len(tokens) > 1 else self.llm.model_name
            key = tokens[2] if len(tokens) > 2 else self.llm.api_key
            cfg = ProviderConfig(
                id="custom",
                name="Custom Provider",
                type="custom",
                base_url=url,
                api_key=key,
                default_model=model,
                is_active=True,
            )
            self.provider_mgr.save_provider(cfg)
            self.provider_mgr.set_active_provider("custom")
            cw = await self.apply_provider_config("custom", url, key, model)
            print(f"✅ تم ضبط المزود المخصص: {self.llm.base_url} | Model={self.llm.model_name} | Context={cw}")
            return

        if sub == "key":
            if not rest:
                print("⚠️ الصيغة: /provider key <api_key>")
                return
            self.llm.api_key = rest
            saved = {p.id: p for p in self.provider_mgr.list_providers()}
            if self.active_provider_id in saved:
                p = saved[self.active_provider_id]
                p.api_key = rest
                p.is_active = True
                self.provider_mgr.save_provider(p)
            print("✅ تم تحديث مفتاح API للمزود النشط.")
            return

        if sub == "test":
            print(f"🔌 جاري اختبار الاتصال بـ {self.llm.base_url} ...")
            ok, msg, models = await LLMClient.test_connection(self.llm.base_url, self.llm.api_key)
            icon = "✅" if ok else "❌"
            print(f"{icon} {msg}")
            if models:
                print(f"📋 النماذج المتاحة ({len(models)}):")
                for m in models[:25]:
                    print(f"  - {m}")
                if len(models) > 25:
                    print(f"  ... و{len(models) - 25} نموذجاً إضافياً")
            return

        print("⚠️ الصيغة: /provider [list | use <name> | set <url> [model] [key] | key <api_key> | test]")

    def _handle_security_cmd(self, arg: str) -> None:
        if not arg:
            print(capabilities.get_status_text())
            return
        tokens = arg.lower().split()
        target = tokens[0]
        flag_str = tokens[1] if len(tokens) > 1 else ""
        flag = None
        if flag_str in ("on", "true", "1", "enable"):
            flag = True
        elif flag_str in ("off", "false", "0", "disable"):
            flag = False

        if target in ("safe", "file_ops", "full"):
            # Delegate to /yolo logic
            if target == "full":
                capabilities.set_security_scopes(True, True, True, True, True, True)
            elif target == "file_ops":
                capabilities.set_security_scopes(True, True, True, False, None, False)
            else:
                capabilities.set_security_scopes(allow_delete=False, full_yolo=False)
            self.engine.yolo_mode = target
            print(f"✅ تم ضبط نطاق الأمان إلى: {target}")
            return

        scope_map = {
            "read": ("allow_read", "قراءة الملفات"),
            "write": ("allow_write", "إنشاء الملفات"),
            "edit": ("allow_edit", "تعديل الملفات"),
            "delete": ("allow_delete", "حذف الملفات"),
            "sysread": ("allow_system_read", "قراءة النظام"),
            "yolo": ("full_yolo", "Full YOLO"),
        }
        if target not in scope_map:
            print("⚠️ النطاقات المتاحة: safe | file_ops | full | read | write | edit | delete | sysread | yolo")
            return
        attr, label = scope_map[target]
        new_val = (not getattr(capabilities, attr)) if flag is None else flag
        capabilities.set_security_scopes(**{attr: new_val})
        print(f"✅ {label} ({attr}): {'ON' if new_val else 'OFF'}")

    async def _handle_session_cmd(self, arg: str) -> None:
        parts = arg.split(maxsplit=1)
        sub = parts[0].lower() if parts else ""
        rest = parts[1].strip() if len(parts) > 1 else ""

        if sub == "save":
            title = rest or (self.engine.last_completed_goal or "CLI Session")
            msgs = []
            for turn in self.engine.conversation_history:
                msgs.append({
                    "role": turn.get("role", "user"),
                    "text": turn.get("content", ""),
                })
            sess = self.sessions.create_new_session(
                title=title[:80],
                workspace_root=capabilities.workspace_root,
            )
            sess["messages"] = msgs
            self.sessions.save_or_update_session(sess)
            print(f"💾 تم حفظ الجلسة: {sess['id']} ({sess['title']})")
        elif sub == "load":
            if not rest:
                print("⚠️ الصيغة: /session load <session_id>")
                return
            sess = self.sessions.get_session(rest)
            if not sess:
                print(f"❌ الجلسة '{rest}' غير موجودة.")
                return
            conv = []
            for m in sess.get("messages", []):
                role = m.get("role", "user")
                txt = m.get("text") or m.get("content") or ""
                if txt:
                    conv.append({"role": role, "content": txt})
            self.engine.conversation_history = conv
            if sess.get("workspace_root"):
                capabilities.set_workspace(sess["workspace_root"])
            print(f"✅ تم تحميل الجلسة '{sess.get('title')}' ({len(conv)} رسالة).")
        elif sub == "delete":
            if not rest:
                print("⚠️ الصيغة: /session delete <session_id>")
                return
            self.sessions.delete_session(rest)
            print(f"🗑️ تم حذف الجلسة '{rest}'.")
        else:
            print("⚠️ الصيغة: /session [save [title] | load <id> | delete <id>]")

    async def run_interactive(self, initial_goal: Optional[str] = None, run_once: bool = False) -> None:
        loop = asyncio.get_running_loop()
        self.start_stdin_reader(loop)

        if initial_goal:
            self._goal_done_event.clear()
            self._saw_busy = False
            self.engine.set_goal(initial_goal)

        if not run_once:
            self.show_prompt()

        while True:
            if run_once:
                get_task = asyncio.create_task(self._input_queue.get())
                done_task = asyncio.create_task(self._goal_done_event.wait())
                finished, pending = await asyncio.wait(
                    {get_task, done_task}, return_when=asyncio.FIRST_COMPLETED
                )
                for p in pending:
                    p.cancel()
                if done_task in finished:
                    break
                line = get_task.result()
            else:
                line = await self._input_queue.get()

            if line is None:
                break
            self._prompt_visible = False
            text = line.lstrip("\ufeff").strip()

            # Route input to pending interactive credential request if active
            if self._pending_credential is not None:
                fields, collected, fut = self._pending_credential
                if text.lower() in ("/cancel", "/stop", "cancel"):
                    self._pending_credential = None
                    if not fut.done():
                        fut.set_result(None)
                    self.show_prompt()
                    continue
                cur_field = fields[len(collected)]
                collected[cur_field] = line
                if len(collected) >= len(fields):
                    self._pending_credential = None
                    if not fut.done():
                        fut.set_result(collected)
                    self.show_prompt()
                else:
                    next_field = fields[len(collected)]
                    self.show_prompt(f"Credential ({next_field}) > ")
                continue

            # Route input to pending permission request if active
            if self._pending_permission is not None:
                cap, fut = self._pending_permission
                low = text.lower()
                if low in ("y", "yes", "1", "ok", "نعم", "موافق"):
                    self._pending_permission = None
                    if not fut.done():
                        fut.set_result(True)
                    self.engine.resolve_permission(cap, True)
                    print(f"✅ تمت الموافقة على '{cap}'.")
                    self.show_prompt()
                    continue
                elif low in ("n", "no", "0", "لا", "رفض"):
                    self._pending_permission = None
                    if not fut.done():
                        fut.set_result(False)
                    self.engine.resolve_permission(cap, False)
                    print(f"🚫 تم رفض '{cap}'.")
                    self.show_prompt()
                    continue
                elif low in ("/stop", "/cancel"):
                    self._pending_permission = None
                    if not fut.done():
                        fut.set_result(False)
                    self.engine.resolve_permission(cap, False)
                    self.engine.cancel_current_goal()
                    self.show_prompt()
                    continue
                else:
                    print("⚠️ يرجى الإجابة بـ y (نعم) أو n (لا):")
                    self.show_prompt("Permission [y/n] > ")
                    continue

            if not text:
                self.show_prompt()
                continue

            try:
                handled = await self.handle_slash_command(text)
            except Exception as cmd_err:
                print(f"❌ خطأ أثناء تنفيذ الأمر: {cmd_err}")
                self.show_prompt()
                continue
            if handled is False:
                break
            if handled is True:
                self.show_prompt()
                continue

            # Normal natural-language goal
            self.engine.set_goal(text)
            self.show_prompt()


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="TaliGent-NextGen CLI — Terminal Control Interface"
    )
    parser.add_argument("-g", "--goal", type=str, default=None, help="تنفيذ هدف مباشر عند التشغيل")
    parser.add_argument("--once", action="store_true", help="الخروج تلقائياً بعد انتهاء الهدف الممرر عبر --goal")
    parser.add_argument("-w", "--workspace", type=str, default=None, help="مسار مجلد المشروع للعزل (Workspace Isolation)")
    parser.add_argument("-p", "--provider", type=str, default=None, help="تفعيل مزود أو قالب جاهز عند التشغيل (مثل gemini, openai, ollama)")
    parser.add_argument("-m", "--model", type=str, default=None, help="تحديد اسم النموذج عند التشغيل")
    parser.add_argument("--base-url", type=str, default=None, help="تحديد رابط API مخصص للمزود")
    parser.add_argument("--api-key", type=str, default=None, help="تحديد مفتاح API للمزود")
    parser.add_argument("--yolo", choices=["safe", "file_ops", "full"], default=None, help="ضبط مستوى الاستقلالية (YOLO)")
    parser.add_argument("--reviewer", action="store_true", help="تفعيل المراجع التلقائي (Auto-Reviewer)")
    parser.add_argument("--no-vision", action="store_true", help="تعطيل التقاط الشاشة البصري")
    parser.add_argument("--no-mouse", action="store_true", help="تعطيل التحكم بالماوس")
    parser.add_argument("--no-bus", action="store_true", help="عدم فتح خادم WebSocket Bus")
    parser.add_argument("--port", type=int, default=None, help="منفذ خادم WebSocket Bus")
    parser.add_argument("--whatsapp", action="store_true", help="تشغيل موصل واتساب مع الجلسة")
    parser.add_argument("-v", "--verbose", action="store_true", help="عرض سجلات النظام التفصيلية (INFO)")
    return parser.parse_args()


def _load_core_modules() -> None:
    global AppConfig, AssistantResponse, CoreEngine, EngineState, FreezeController
    global FreezeEvent, LLMClient, Log, PermissionRequest, ProviderConfig
    global SessionManager, StateChange, Thought, ToolCall, ToolResult
    global calibration_manager, capabilities, get_data_file, get_provider_manager
    global init_bus, init_tools, init_vision, soul_manager

    from core.bus import init_bus
    from core.calibration import calibration_manager
    from core.capabilities import capabilities
    from core.config import AppConfig, ProviderConfig, get_provider_manager
    from core.engine import CoreEngine
    from core.llm_client import LLMClient
    from core.messages import (
        AssistantResponse,
        FreezeEvent,
        Log,
        PermissionRequest,
        StateChange,
        Thought,
        ToolCall,
        ToolResult,
    )
    from core.paths import get_data_file
    from core.sessions import SessionManager
    from core.souls import soul_manager
    from core.state import EngineState, FreezeController
    from core.tools import init_tools
    from core.vision import init_vision


async def main() -> None:
    args = _parse_args()
    _configure_logging(args.verbose)
    _load_core_modules()

    engine: Optional[CoreEngine] = None
    bus_task: Optional[asyncio.Task] = None
    engine_task: Optional[asyncio.Task] = None
    console: Optional[CLIConsole] = None

    try:
        config = AppConfig.load_config("config/default.yaml")
        if args.port:
            config.bus.port = args.port

        freeze_controller = FreezeController()
        vision_provider = init_vision(config)
        tool_registry = init_tools(config, freeze_controller)
        bus_manager = init_bus(config, freeze_controller)
        session_manager = SessionManager()
        bus_manager.session_manager = session_manager

        llm_client = LLMClient(base_url=config.llm.base_url, model_name=config.llm.model)

        engine = CoreEngine(
            config=config,
            bus_client=bus_manager,
            vision_provider=vision_provider,
            tool_registry=tool_registry,
            freeze_controller=freeze_controller,
            llm_client=llm_client,
        )

        console = CLIConsole(
            config=config,
            engine=engine,
            llm_client=llm_client,
            tool_registry=tool_registry,
            bus_manager=bus_manager,
            freeze_controller=freeze_controller,
            session_manager=session_manager,
            verbose=args.verbose,
        )

        # Apply startup flags
        if args.workspace:
            capabilities.set_workspace(args.workspace)
        if args.no_vision:
            capabilities.vision_enabled = False
        if args.no_mouse:
            capabilities.mouse_enabled = False
        if args.reviewer:
            engine.auto_reviewer_enabled = True
        if args.yolo:
            engine.yolo_mode = args.yolo
            if args.yolo == "full":
                capabilities.set_security_scopes(True, True, True, True, True, True)
            elif args.yolo == "file_ops":
                capabilities.set_security_scopes(True, True, True, False, None, False)
            else:
                capabilities.set_security_scopes(allow_delete=False, full_yolo=False)

        if args.provider:
            await console._handle_provider_cmd(f"use {args.provider}")
        if args.base_url:
            llm_client.base_url = _normalize_base_url(args.base_url)
        if args.api_key is not None:
            llm_client.api_key = args.api_key
        if args.model:
            await console.apply_model(args.model)

        # Wire ALL bus handlers for full parity with headless_server.py
        bus_manager.goal_handler = engine.set_goal
        bus_manager.clear_handler = engine.clear_session
        bus_manager.steer_handler = engine.inject_steering_directive
        bus_manager.pop_queue_handler = engine.remove_queued_goal_by_text
        bus_manager.clear_queue_handler = engine.clear_goal_queue
        bus_manager.stop_handler = engine.cancel_current_goal
        bus_manager.compact_handler = engine.manual_compact_context
        bus_manager.permission_handler = engine.resolve_permission
        bus_manager.model_handler = console.apply_model
        bus_manager.provider_config_handler = console.apply_provider_config

        def on_auto_reviewer_toggle(enabled: bool) -> None:
            engine.auto_reviewer_enabled = bool(enabled)

        def on_reasoning_update(enabled: Any, effort: Any) -> None:
            llm_client.reasoning_enabled = None if enabled is None else bool(enabled)
            llm_client.reasoning_effort = str(effort or "").lower()

        def on_security_update(scopes: Dict[str, Any]) -> None:
            capabilities.set_security_scopes(
                allow_read=scopes.get("allow_read", capabilities.allow_read),
                allow_write=scopes.get("allow_write", capabilities.allow_write),
                allow_edit=scopes.get("allow_edit", capabilities.allow_edit),
                allow_delete=scopes.get("allow_delete", capabilities.allow_delete),
                allow_system_read=scopes.get("allow_system_read", capabilities.allow_system_read),
                full_yolo=scopes.get("full_yolo", capabilities.full_yolo),
            )
            if scopes.get("full_yolo"):
                engine.yolo_mode = "full"

        bus_manager.auto_reviewer_handler = on_auto_reviewer_toggle
        bus_manager.reasoning_handler = on_reasoning_update
        bus_manager.security_handler = on_security_update
        bus_manager.workspace_handler = capabilities.set_workspace

        # Wire Zero-Retention credential prompt & CLI event listener
        tool_registry.credential_callback = console.request_credential
        bus_manager.add_listener(console.on_bus_message)

        # Check LLM availability without blocking startup (so user can switch providers via /provider)
        llm_ok = await llm_client.check_connection()

        # Start Bus WebSocket server only if requested and port is free
        bus_status = "disabled (--no-bus)"
        if not args.no_bus:
            if _is_port_available(config.bus.host, config.bus.port):
                bus_task = asyncio.create_task(bus_manager.run_server())
                bus_status = f"ws://{config.bus.host}:{config.bus.port}"
            else:
                bus_status = f"local-only (port {config.bus.port} already in use)"

        engine_task = asyncio.create_task(engine.start())

        if args.whatsapp:
            wa_msg = await console.start_whatsapp()
            print(wa_msg)

        print("\n" + "=" * 68)
        print("TaliGent-NextGen CLI — Terminal Control Interface")
        print(f"LLM:     {llm_client.model_name} @ {llm_client.base_url} [{'ONLINE' if llm_ok else 'OFFLINE'}]")
        print(f"Bus:     {bus_status}")
        print(f"Tools:   {len(tool_registry.tools)} active | Custom Skills: {len(tool_registry.skill_manager.list_skills())}")
        print(f"Soul:    {soul_manager.get_active_soul().icon} {soul_manager.get_active_soul().id}")
        if not llm_ok:
            print("⚠️  تنبيه: الخادم المحلي غير متاح حالياً؛ يمكنك تشغيل LM Studio أو التبديل بـ /provider use <preset>")
        print("اكتب هدفك مباشرة، أو /help للأوامر، أو راجع CLI_HELP.md")
        print("=" * 68)

        await console.run_interactive(initial_goal=args.goal, run_once=args.once)

    except Exception as e:
        logger.error(f"CLI Launcher error: {e}", exc_info=True)
    finally:
        if console and console.whatsapp_task and not console.whatsapp_task.done():
            console.whatsapp_task.cancel()
        if engine:
            engine.stop()
        if engine_task and not engine_task.done():
            engine_task.cancel()
        if bus_task and not bus_task.done():
            bus_task.cancel()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
