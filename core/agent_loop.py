import asyncio
import base64
import json
import logging
import re
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

try:
    import cv2
except Exception:
    cv2 = None

from core.capabilities import capabilities
from core.llm_client import LLMClient
from core.messages import AssistantResponse, PermissionRequest, Thought, ToolCall, ToolResult
from core.state import EngineState
from core.strings import t_msg

logger = logging.getLogger("AgentLoop")


@dataclass
class AgentRunResult:
    ok: bool
    final_text: str = ""
    steps_taken: int = 0
    files_modified: List[str] = field(default_factory=list)
    tool_history: List[Dict[str, Any]] = field(default_factory=list)
    created_plan: Optional[Dict[str, Any]] = None
    aborted: bool = False
    error: str = ""
    comfy_media: str = ""
    steered_stop: bool = False
    final_messages: List[Dict[str, Any]] = field(default_factory=list)


class AgentLoop:
    """Clean, domain-neutral Native Multi-Turn OpenAI tool-calling loop for one focused task or stage."""

    _ALIASES = {
        "view_file": "read_file",
        "open_file": "read_file",
        "cat": "read_file",
        "read": "read_file",
        "edit_file": "replace_file_content",
        "patch_file": "replace_file_content",
        "patch": "replace_file_content",
        "create_file": "write_file",
        "ls": "list_dir",
        "dir": "list_dir",
        "grep": "search_files",
        "search_code": "search_files",
        "find_in_files": "search_files",
        "search": "web_search",
        "google": "web_search",
        "websearch": "web_search",
        "search_web": "web_search",
        "fetch": "fetch_web_page",
        "get_page": "fetch_web_page",
        "click_element": "invoke_element",
        "focus_window": "manage_window",
        "switch_window": "manage_window",
    }

    _MUTATING_TOOLS = {"write_file", "replace_file_content", "patch_file", "edit_file", "create_file"}
    _READ_TOOLS = {"read_file", "list_dir", "search_files"}

    def __init__(
        self,
        llm: LLMClient,
        tools: Any,
        bus: Any,
        config: Any,
        freeze_controller: Any,
        permission_requester: Callable[[str, str], Any],
        state_setter: Callable[[EngineState], Any],
        is_cancelled: Callable[[], bool],
        pop_steering: Callable[[], Optional[str]],
        on_step_recorded: Optional[Callable[[str, Dict[str, Any], bool], None]] = None,
    ) -> None:
        self.llm = llm
        self.tools = tools
        self.bus = bus
        self.config = config
        self.freeze_controller = freeze_controller
        self._request_permission = permission_requester
        self._set_state = state_setter
        self._is_cancelled = is_cancelled
        self._pop_steering = pop_steering
        self._on_step_recorded = on_step_recorded

    @staticmethod
    def format_compact_args(tool_name: str, args: Optional[Dict[str, Any]]) -> str:
        """Compact oversized write/edit arguments for concise step logs and pruning."""
        if not isinstance(args, dict):
            return str(args or "")
        compact: Dict[str, Any] = {}
        for k, v in args.items():
            if isinstance(v, str):
                if tool_name in ("write_file", "create_file") and k in ("content", "text", "code", "body"):
                    compact[k] = f"<{len(v)} chars, {v.count(chr(10)) + 1} lines>"
                elif tool_name in ("replace_file_content", "edit_file", "patch_file") and k in ("target", "replacement"):
                    compact[k] = f"<{len(v)} chars>"
                elif tool_name == "create_skill" and k == "code":
                    compact[k] = f"<{len(v)} chars>"
                elif len(v) > 280:
                    compact[k] = v[:280] + f"... <+{len(v) - 280} chars>"
                else:
                    compact[k] = v
            else:
                compact[k] = v
        try:
            return json.dumps(compact, ensure_ascii=False)
        except Exception:
            return str(compact)

    @classmethod
    def normalize_tool_call(cls, tool_name: str, raw_args: Any = None) -> Tuple[str, Dict[str, Any]]:
        """Map minimal common aliases and argument shapes without regex command rewriting."""
        name = str(tool_name or "").strip()
        low = name.lower()
        if low in cls._ALIASES:
            name = cls._ALIASES[low]

        args: Dict[str, Any] = {}
        if isinstance(raw_args, dict):
            args.update(raw_args)
        elif isinstance(raw_args, str) and raw_args.strip():
            if name == "run_command":
                args["command"] = raw_args
            elif name == "web_search":
                args["query"] = raw_args
            elif name == "fetch_web_page":
                args["url"] = raw_args
            elif name == "launch_app":
                args["target"] = raw_args
            elif name in ("read_file", "list_dir"):
                args["path"] = raw_args

        if name in ("read_file", "write_file", "list_dir", "search_files", "replace_file_content") and "path" not in args:
            for alt in ("file_path", "filepath", "filename", "file", "target_file", "directory", "folder", "dir", "path_"):
                if alt in args:
                    args["path"] = args.pop(alt)
                    break
        if name == "replace_file_content":
            if "target" not in args:
                for alt in ("old", "old_string", "find", "target_content"):
                    if alt in args:
                        args["target"] = str(args.pop(alt))
                        break
            if "replacement" not in args:
                for alt in ("new", "new_string", "replace", "replacement_content"):
                    if alt in args:
                        args["replacement"] = str(args.pop(alt))
                        break
        if name == "run_command" and "command" not in args:
            for alt in ("cmd", "script", "powershell"):
                if alt in args:
                    args["command"] = str(args.pop(alt))
                    break
        return name, args

    @classmethod
    def prune_messages(
        cls,
        messages: List[Dict[str, Any]],
        context_window: int = 30976,
        auto_compact: Optional[bool] = None,
        threshold_pct: int = 75,
    ) -> None:
        """Keep system prompt, initial task brief, and recent turns intact; respect auto_compact toggle strictly."""
        if len(messages) <= 4:
            return
        if auto_compact is None:
            auto_compact = bool(getattr(capabilities, "auto_compact_context", True))
        cw = context_window if (context_window and context_window >= 1000) else 30976
        pct_ratio = max(0.40, min(0.95, float(threshold_pct or 75) / 100.0))
        hard_budget = max(22000, int(cw * 3.2))
        soft_budget = int(hard_budget * pct_ratio)
        keep_recent_groups = 4

        def _msg_chars(m: Dict[str, Any]) -> int:
            c = m.get("content")
            c_len = len(json.dumps(c, ensure_ascii=False)) if isinstance(c, list) else len(str(c or ""))
            t_len = len(json.dumps(m.get("tool_calls") or [], ensure_ascii=False)) if m.get("tool_calls") else 0
            return c_len + t_len

        def _build_groups() -> List[Tuple[int, int]]:
            grps: List[Tuple[int, int]] = []
            idx = 2
            n = len(messages)
            while idx < n:
                m = messages[idx]
                if m.get("role") == "assistant" and isinstance(m.get("tool_calls"), list) and m.get("tool_calls"):
                    end = idx + 1
                    while end < n and messages[end].get("role") == "tool":
                        end += 1
                    grps.append((idx, end))
                    idx = end
                else:
                    grps.append((idx, idx + 1))
                    idx += 1
            return grps

        def _compact_tool_msg(m: Dict[str, Any]) -> int:
            c_str = str(m.get("content") or "")
            if len(c_str) <= 1800:
                return 0
            new_c = (
                c_str[:1200]
                + "\n... [earlier tool output compacted due to context budget]\n"
                + c_str[-350:]
            )
            m["content"] = new_c
            return len(c_str) - len(new_c)

        groups = _build_groups()
        if not groups:
            return

        # Always strip processed base64 images older than 3 recent groups so multimodal memory stays clean
        if len(groups) > 3:
            for s, e in groups[:-3]:
                for idx in range(s, e):
                    m = messages[idx]
                    if m.get("role") == "user" and isinstance(m.get("content"), list):
                        texts = [p.get("text", "") for p in m["content"] if isinstance(p, dict) and p.get("type") == "text"]
                        m["content"] = "\n".join(t for t in texts if t) or "[earlier image omitted]"

        # When auto-compaction is DISABLED by the user, NEVER truncate or drop conversation turns!
        if not auto_compact:
            return

        # Phase A: Lossless compaction of old mutating-tool payloads beyond keep_recent_groups
        if len(groups) > 2:
            for s, e in groups[:-2]:
                for idx in range(s, e):
                    m = messages[idx]
                    role = m.get("role")
                    if role == "assistant" and isinstance(m.get("tool_calls"), list):
                        for tc in m["tool_calls"]:
                            fn = tc.get("function") if isinstance(tc, dict) else None
                            if not isinstance(fn, dict):
                                continue
                            fname = str(fn.get("name") or "")
                            if fname not in cls._MUTATING_TOOLS and fname != "create_skill":
                                continue
                            raw_arg = str(fn.get("arguments") or "")
                            if len(raw_arg) > 800:
                                try:
                                    parsed = json.loads(raw_arg)
                                    if isinstance(parsed, dict):
                                        fn["arguments"] = cls.format_compact_args(fname, parsed)
                                    else:
                                        fn["arguments"] = json.dumps({"_compacted": f"<{len(raw_arg)} chars>"})
                                except Exception:
                                    fn["arguments"] = json.dumps({"_compacted": f"<{len(raw_arg)} chars>"})

        # Phase B: Budget-triggered compaction of older tool outputs beyond soft_budget
        total_chars = sum(_msg_chars(m) for m in messages)
        if total_chars > soft_budget and len(groups) > keep_recent_groups:
            for s, e in groups[:-keep_recent_groups]:
                for idx in range(s, e):
                    if messages[idx].get("role") == "tool":
                        total_chars -= _compact_tool_msg(messages[idx])
                        if total_chars <= soft_budget:
                            break
                if total_chars <= soft_budget:
                    break

        # Fallback if a single huge non-final group still pushes total_chars over hard_budget
        groups = _build_groups()
        total_chars = sum(_msg_chars(m) for m in messages)
        if total_chars > hard_budget and len(groups) > 1:
            for s, e in groups[:-1]:
                for idx in range(s, e):
                    if messages[idx].get("role") == "tool":
                        total_chars -= _compact_tool_msg(messages[idx])
                        if total_chars <= hard_budget:
                            break
                if total_chars <= hard_budget:
                    break

    async def _summarize_and_compact_messages(
        self,
        messages: List[Dict[str, Any]],
        context_window: int,
        threshold_pct: int,
    ) -> None:
        """Intelligently summarize older atomic turn groups instead of blindly dropping context."""
        if len(messages) <= 6:
            return
        cw = context_window if (context_window and context_window >= 1000) else 30976
        pct_ratio = max(0.40, min(0.95, float(threshold_pct or 75) / 100.0))
        trigger_chars = max(18000, int(cw * 3.0 * pct_ratio))

        def _msg_chars(m: Dict[str, Any]) -> int:
            c = m.get("content")
            c_len = len(json.dumps(c, ensure_ascii=False)) if isinstance(c, list) else len(str(c or ""))
            t_len = len(json.dumps(m.get("tool_calls") or [], ensure_ascii=False)) if m.get("tool_calls") else 0
            return c_len + t_len

        if sum(_msg_chars(m) for m in messages) <= trigger_chars:
            return

        # Build atomic turn groups starting after system prompt (0) and initial user brief (1)
        groups: List[Tuple[int, int]] = []
        idx = 2
        n = len(messages)
        while idx < n:
            m = messages[idx]
            if m.get("role") == "assistant" and isinstance(m.get("tool_calls"), list) and m.get("tool_calls"):
                end = idx + 1
                while end < n and messages[end].get("role") == "tool":
                    end += 1
                groups.append((idx, end))
                idx = end
            else:
                groups.append((idx, idx + 1))
                idx += 1

        if len(groups) <= 4:
            return

        summarize_end = groups[-4][0]
        old_slice = messages[2:summarize_end]
        if not old_slice:
            return

        transcript: List[str] = []
        for m in old_slice:
            role = m.get("role", "user")
            content = m.get("content")
            if isinstance(content, list):
                content = "\n".join(p.get("text", "") for p in content if isinstance(p, dict) and p.get("type") == "text")
            if role == "assistant" and m.get("tool_calls"):
                calls = ", ".join(tc.get("function", {}).get("name", "tool") for tc in m["tool_calls"] if isinstance(tc, dict))
                transcript.append(f"[ASSISTANT CALLED]: {calls} | {(str(content or ''))[:400]}")
            elif role == "tool":
                transcript.append(f"[TOOL {m.get('name', 'tool')}]: {str(content or '')[:700]}")
            elif content:
                transcript.append(f"[{role.upper()}]: {str(content)[:1000]}")

        if not transcript or not hasattr(self.llm, "chat_completion"):
            return

        before_tokens = max(1, sum(_msg_chars(m) for m in messages) // 4)
        call_id = f"compact_auto_{int(time.time() * 1000)}"
        await self._broadcast_raw({
            "type": "tool_call",
            "call_id": call_id,
            "name": "compact_context",
            "args": {"mode": "auto", "threshold_pct": threshold_pct},
        })
        await self._broadcast_raw({
            "type": "compact_status",
            "active": True,
            "message": f"Auto-compacting context ({before_tokens:,} tokens)...",
        })

        compacted_ok = False
        compact_out = "Auto-compaction skipped (empty summary)."
        try:
            summary = await self.llm.chat_completion(
                [
                    {
                        "role": "system",
                        "content": (
                            "Summarize these earlier agent steps cleanly so execution continues WITHOUT repeating finished work or losing constraints.\n"
                            "Include: (1) completed actions & exact file paths/commands, (2) verified findings/errors solved, (3) remaining work."
                        ),
                    },
                    {"role": "user", "content": "\n".join(transcript)[-16000:]},
                ],
                temperature=0.15,
            )
            summary_txt = (summary or "").strip()
            if summary_txt:
                tail_msgs = messages[summarize_end:]
                # Keep system prompt (0), initial task brief (1), rolling summary, and recent 4 atomic groups
                rolling_msg = {"role": "user", "content": f"[AUTO-COMPACTED PROGRESS SUMMARY OF EARLIER STEPS]:\n{summary_txt[:3500]}"}
                messages[:] = [messages[0], messages[1], rolling_msg] + tail_msgs
                after_tokens = max(1, sum(_msg_chars(m) for m in messages) // 4)
                compacted_ok = True
                compact_out = f"Auto-compacted context ({before_tokens:,} -> {after_tokens:,} tokens)."
        except Exception as exc:
            compact_out = f"Auto-compaction failed: {exc}"
            logger.debug(f"Auto-compact LLM summarization skipped cleanly: {exc}")

        await self._broadcast_raw({
            "type": "tool_result",
            "call_id": call_id,
            "name": "compact_context",
            "ok": compacted_ok,
            "output": compact_out,
        })
        await self._broadcast_raw({
            "type": "compact_status",
            "active": False,
            "ok": compacted_ok,
            "compacted": compacted_ok,
            "message": compact_out,
            "engine_busy": True,
        })

    @staticmethod
    def _sanitize_final_messages(msgs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Shallow-copy messages and strip base64 image payloads for cross-turn session persistence."""
        out: List[Dict[str, Any]] = []
        for m in msgs:
            if not isinstance(m, dict):
                continue
            item = dict(m)
            c = item.get("content")
            if isinstance(c, list):
                texts = [
                    str(p.get("text") or "")
                    for p in c
                    if isinstance(p, dict) and p.get("type") == "text"
                ]
                has_img = any(isinstance(p, dict) and p.get("type") == "image_url" for p in c)
                txt = "\n".join(t for t in texts if t).strip()
                if has_img:
                    txt = f"{txt}\n[attached image previously analyzed]".strip() if txt else "[attached image previously analyzed]"
                item["content"] = txt
            out.append(item)
        return out

    async def _broadcast_raw(self, payload: Dict[str, Any]) -> None:
        if hasattr(self.bus, "broadcast_raw"):
            try:
                await self.bus.broadcast_raw(payload)
            except Exception:
                pass

    def _context_window(self) -> int:
        cw = getattr(getattr(self.config, "llm", None), "context_window", 30976)
        return cw if cw and cw >= 1000 else 30976

    def _emit_context_stats(self, messages: List[Dict[str, Any]], steps_taken: int) -> Dict[str, Any]:
        window_limit = self._context_window()
        last_prompt_tokens = getattr(self.llm, "last_usage", {}).get("prompt_tokens") if getattr(self, "llm", None) else None
        if last_prompt_tokens:
            current_tokens = int(last_prompt_tokens)
        else:
            chars = sum(
                (len(json.dumps(m.get("content"), ensure_ascii=False)) if isinstance(m.get("content"), list) else len(str(m.get("content") or "")))
                + (len(json.dumps(m.get("tool_calls"), ensure_ascii=False)) if m.get("tool_calls") else 0)
                for m in messages
            )
            current_tokens = max(120, chars // 4)
        pct = min(100.0, (current_tokens / window_limit) * 100.0)
        return {
            "current_tokens": current_tokens,
            "limit_tokens": window_limit,
            "window_limit": window_limit,
            "percentage": pct,
            "history_steps": steps_taken,
        }

    @staticmethod
    def _strip_images(messages: List[Dict[str, Any]]) -> None:
        for m in messages:
            if isinstance(m.get("content"), list):
                txt = "\n".join(p.get("text", "") for p in m["content"] if isinstance(p, dict) and p.get("type") == "text")
                m["content"] = txt or "[image removed]"

    @staticmethod
    def _capture_screenshot_b64(vision_provider: Any) -> Optional[str]:
        if not vision_provider or not capabilities.vision_enabled or cv2 is None:
            return None
        try:
            frame = vision_provider.get_latest_frame()
            if frame is None:
                return None
            h, w = frame.shape[:2]
            if w > 1280:
                frame = cv2.resize(frame, (1280, int(h * (1280.0 / float(w)))), interpolation=cv2.INTER_AREA)
            ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 75])
            if ok:
                return base64.b64encode(buf).decode("utf-8")
        except Exception as e:
            logger.debug(f"Screenshot encode failed: {e}")
        return None

    async def _execute_single_tool(
        self,
        name: str,
        args: Dict[str, Any],
        vision_provider: Any = None,
        lang: str = "en",
    ) -> Tuple[bool, str, Optional[str], Optional[Dict[str, Any]]]:
        """Run permission checks, bounds clamping, and execute one tool cleanly."""
        if name == "request_permission":
            cap = str(args.get("capability") or "mouse").lower()
            reason = str(args.get("reason") or t_msg("permission_default_reason", lang))
            allowed = await self._request_permission(cap, reason)
            if allowed:
                return True, f"Permission for '{cap}' granted by user. Proceed.", None, None
            return False, f"Permission for '{cap}' denied by user.", None, None

        if name in ("take_screenshot", "screenshot") and not capabilities.vision_enabled:
            return False, "BLOCKED: Screen vision is disabled (/vision-disable).", None, None

        if name in ("click", "move_mouse", "drag") and not args.get("element_id") and not capabilities.mouse_enabled:
            return False, "BLOCKED: Physical mouse control is disabled (/mouse-disable). Use run_command or file tools.", None, None

        if name in ("click", "move_mouse") and "x" in args and "y" in args:
            try:
                from core.calibration import calibration_manager
                min_x, min_y, max_x, max_y = calibration_manager.get_virtual_bounds()
                args["x"] = max(min_x, min(max_x, int(args["x"])))
                args["y"] = max(min_y, min(max_y, int(args["y"])))
            except Exception:
                pass

        import uuid
        call_id = f"tc_{uuid.uuid4().hex[:10]}"
        tc_obj = ToolCall(type="tool_call", name=name, args=args, call_id=call_id)
        await self.bus.publish(tc_obj)
        await self._set_state(EngineState.EXECUTING)

        mouse_tool = getattr(self.tools, "mouse", None)
        if mouse_tool:
            mouse_tool.last_set_position = None

        published_result = False
        try:
            raw = await self.tools.execute(tc_obj)
            await self._set_state(EngineState.THINKING)

            if isinstance(raw, dict):
                ok = bool(raw.get("ok", True))
                out_s = str(raw.get("output") or "").strip()
                err_s = str(raw.get("error") or "").strip()
                exit_c = raw.get("exit_code", 0 if ok else -1)
                dur = float(raw.get("duration_ms") or 0.0)
                img_b64 = raw.get("_image_base64")
            elif isinstance(raw, ToolResult):
                ok = bool(raw.ok)
                out_s = str(raw.output or "").strip()
                err_s = str(raw.error or "").strip()
                exit_c = raw.exit_code
                dur = float(raw.duration_ms or 0.0)
                img_b64 = None
            else:
                ok = True
                out_s = str(raw or "").strip()
                err_s = ""
                exit_c = 0
                dur = 0.0
                img_b64 = None

            if ok and not img_b64 and name in ("take_screenshot", "screenshot"):
                img_b64 = self._capture_screenshot_b64(vision_provider)

            await self.bus.publish(ToolResult(
                type="tool_result",
                ok=ok,
                output=out_s[:4000] if out_s else None,
                error=err_s[:2000] if err_s else None,
                duration_ms=dur,
                exit_code=exit_c,
                call_id=call_id,
            ))
            published_result = True
        except BaseException as exc:
            if not published_result:
                try:
                    await self.bus.publish(ToolResult(
                        type="tool_result",
                        ok=False,
                        error=f"{type(exc).__name__}: {exc}"[:400] or "Tool execution aborted",
                        duration_ms=0.0,
                        exit_code=-1,
                        call_id=call_id,
                    ))
                except BaseException:
                    pass
                try:
                    await self._set_state(EngineState.THINKING)
                except BaseException:
                    pass
            raise

        out_cap = min(18000, max(8000, int(self._context_window() * 0.35)))
        if ok:
            content = f"OK\n{out_s[:out_cap]}" if out_s else "OK"
        else:
            err_detail = err_s or out_s or "Tool execution failed"
            content = f"FAILED (exit_code={exit_c}): {err_detail[:4000]}"

        return ok, content, img_b64, (raw if isinstance(raw, dict) else None)

    @staticmethod
    def _is_answer_only_interrupt(directive: str) -> bool:
        """Detect direct stop/status/question interrupts that MUST reply in plain text with tools=[]."""
        low = str(directive or "").strip().lower()
        if not low:
            return False
        # Explicit imperative edit/execute verbs keep tools enabled
        exec_hints = ("create file", "write file", "run command", "install ", "generate ", "اكتب ملف", "انشئ ملف", "أنشئ ملف", "شغل ", "شغّل ", "عدل ", "عدّل ", "اصنع ", "ولد ", "ولّد ", "افتح ")
        has_qmark = ("?" in low or "؟" in low)
        ar_stop_q = (
            "ماذا تفعل", "شو عم", "شو صار", "ايش صار", "اش صار", "لماذا", "ليش",
            "رد ", "رد!", "رد ولاك", "جاوب", "أجب", "اجب", "توقف", "وقف",
            "كفاية", "بس خلاص", "احكي", "اعترف", "خبرني", "ماذا يحدث", "تجاهل",
        )
        en_stop_q = (
            "what are you doing", "what happened", "why are you", "stop", "halt",
            "answer me", "reply", "respond", "explain", "ignoring",
        )
        de_stop_q = (
            "was machst", "warum", "stopp", "halte an", "antworte", "erkläre", "ignorier",
        )
        if any(m in low for m in ar_stop_q + en_stop_q + de_stop_q):
            return True
        if has_qmark and not any(v in low for v in exec_hints):
            return True
        return False

    @staticmethod
    def _format_steering_override(directive: str) -> str:
        return (
            f"[URGENT USER OVERRIDE — HIGHEST PRIORITY]: The user just interrupted you with a direct message:\n\"{directive}\"\n"
            "STOP whatever previous subtask, click loop, or plan you were doing immediately.\n"
            "- If the user asked a direct question or told you to stop/explain (e.g. 'ماذا تفعل', 'توقف', 'أجبني', 'stop', 'what are you doing'), DO NOT call ANY more tools — answer the user directly in plain text RIGHT NOW.\n"
            "- Otherwise, immediately obey the user's new instruction above in your very next step."
        )

    @staticmethod
    def _detect_periodic_cycle(recent_sigs: List[Tuple[str, str]]) -> Optional[int]:
        """Detect 2-step or 3-step repeating tool-call cycles repeated 3+ times in a row."""
        for period in (2, 3):
            need = period * 3
            if len(recent_sigs) >= need:
                tail = recent_sigs[-need:]
                pat = tail[:period]
                if tail == pat * 3:
                    return period
        return None

    async def _call_llm_turn(
        self,
        messages: List[Dict[str, Any]],
        tools_schema: List[Dict[str, Any]],
        on_thought_update: Callable[[str], None],
        temperature: float = 0.0,
        concise_retry_level: int = 0,
    ) -> Optional[Dict[str, Any]]:
        """Call native chat_turn when supported; fall back cleanly to get_decision for legacy models/mocks."""
        if hasattr(self.llm, "chat_turn"):
            kw_extra: Dict[str, Any] = {"concise_retry_level": concise_retry_level} if concise_retry_level > 0 else {}
            turn_res = await self.llm.chat_turn(
                messages,
                tools=tools_schema,
                temperature=temperature,
                on_thought_update=on_thought_update,
                **kw_extra,
            )
            import core.bus as _cb_turn
            if turn_res is None and (self._is_cancelled() or getattr(_cb_turn, "comfy_steer_requested", False)):
                return None
            if turn_res is None and any(isinstance(m.get("content"), list) for m in messages):
                self._strip_images(messages)
                turn_res = await self.llm.chat_turn(
                    messages,
                    tools=tools_schema,
                    temperature=temperature,
                    on_thought_update=on_thought_update,
                    **kw_extra,
                )
            if not (isinstance(turn_res, dict) and turn_res.get("_fallback_legacy")):
                return turn_res

        # Legacy single-turn JSON fallback
        sys_txt = str(messages[0].get("content") or "") if messages else ""
        transcript_parts = []
        for m in messages[1:]:
            r = m.get("role", "user")
            c = m.get("content")
            if isinstance(c, list):
                c = "\n".join(p.get("text", "") for p in c if isinstance(p, dict) and p.get("type") == "text")
            if m.get("tool_calls"):
                tc_desc = ", ".join(tc["function"]["name"] for tc in m["tool_calls"] if isinstance(tc, dict) and tc.get("function"))
                transcript_parts.append(f"[ASSISTANT TOOL_CALLS]: {tc_desc}")
            elif c:
                transcript_parts.append(f"[{r.upper()}]: {str(c)[:2000]}")
        dec = await self.llm.get_decision(
            sys_txt + "\n\nRespond strictly in JSON: {\"thought\": str, \"response\": str, \"done\": bool, \"action\": {\"name\": str, \"args\": dict} | null}",
            "\n\n".join(transcript_parts),
            on_thought_update=on_thought_update,
        )
        if not isinstance(dec, dict):
            return None
        action = dec.get("action")
        raw_tcs: List[Dict[str, Any]] = []
        parsed_tcs: List[Dict[str, Any]] = []
        if isinstance(action, dict) and action.get("name"):
            tname = str(action["name"]).strip()
            targs = action.get("args") if isinstance(action.get("args"), dict) else {}
            tid = "legacy_call_0"
            parsed_tcs.append({"id": tid, "name": tname, "args": targs, "parse_error": ""})
            raw_tcs.append({"id": tid, "type": "function", "function": {"name": tname, "arguments": json.dumps(targs, ensure_ascii=False)}})
        return {
            "thought": str(dec.get("thought") or "").strip(),
            "content": str(dec.get("response") or "").strip(),
            "tool_calls": parsed_tcs,
            "raw_tool_calls": raw_tcs,
            "finish_reason": "tool_calls" if parsed_tcs else "stop",
            "usage": {},
        }

    async def run(
        self,
        system_prompt: str,
        user_prompt: str,
        tools_schema: List[Dict[str, Any]],
        max_steps: int = 16,
        attached_image: Optional[str] = None,
        stop_on_create_plan: bool = False,
        require_plan_call: bool = False,
        vision_provider: Any = None,
        lang: str = "en",
        history_messages: Optional[List[Dict[str, Any]]] = None,
        session_messages: Optional[List[Dict[str, Any]]] = None,
    ) -> AgentRunResult:
        initial_content: Any = (
            [
                {"type": "text", "text": user_prompt},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{attached_image}"}},
            ]
            if attached_image else user_prompt
        )
        messages: List[Dict[str, Any]] = [
            {"role": "system", "content": system_prompt},
        ]
        if session_messages:
            for sm in session_messages:
                if not isinstance(sm, dict):
                    continue
                if str(sm.get("role") or "").lower() == "system":
                    s_txt = str(sm.get("content") or "").strip()
                    if s_txt:
                        messages[0]["content"] = f"{messages[0]['content']}\n\n[PRIOR CONVERSATION SUMMARY]:\n{s_txt[:6000]}"
                    continue
                messages.append(dict(sm))
        else:
            user_req_tail = user_prompt.rsplit("User Request:\n", 1)[-1].strip() if "User Request:\n" in user_prompt else user_prompt.strip()
            auto_compact_on_init = bool(getattr(capabilities, "auto_compact_context", True))
            hist_list = list(history_messages or [])
            raw_hist = hist_list[-20:] if auto_compact_on_init else hist_list
            char_cap = 8000 if auto_compact_on_init else 24000
            for h_idx, h_msg in enumerate(raw_hist):
                if not isinstance(h_msg, dict):
                    continue
                raw_role = str(h_msg.get("role") or "").lower()
                txt = str(h_msg.get("content") or h_msg.get("text") or "").strip()
                if not txt:
                    continue
                if raw_role == "system":
                    messages[0]["content"] = f"{messages[0]['content']}\n\n[PRIOR CONVERSATION SUMMARY]:\n{txt[:6000]}"
                    continue
                role = "user" if raw_role == "user" else "assistant"
                if h_idx == len(raw_hist) - 1 and role == "user" and txt == user_req_tail:
                    continue
                messages.append({"role": role, "content": txt[:char_cap]})
        messages.append({"role": "user", "content": initial_content})

        steps_taken = 0
        files_modified: List[str] = []
        tool_history: List[Dict[str, Any]] = []
        comfy_media = ""
        last_fail_sig: Optional[Tuple[str, str, str]] = None
        identical_fail_streak = 0
        last_read_sig: Optional[Tuple[str, str]] = None
        identical_read_streak = 0
        last_any_call_sig: Optional[Tuple[str, str]] = None
        identical_any_call_streak = 0
        recent_sigs: List[Tuple[str, str]] = []
        cycle_block_count = 0
        was_steered = False
        force_text_only_next_turn = False
        halt_synthesized = False
        last_output_sig: Optional[Tuple[str, str]] = None
        identical_output_streak = 0
        read_counts: Dict[Tuple[str, str], int] = {}
        wrapup_nudged = False
        failure_nudged_once = False
        plan_nudged_once = False
        empty_streak = 0
        loop = asyncio.get_running_loop()

        def _on_live_thought(live_text: str) -> None:
            if not live_text or not hasattr(self.bus, "broadcast_raw") or loop.is_closed():
                return
            try:
                coro = self.bus.broadcast_raw({"type": "thought", "live": True, "text": live_text})
                try:
                    asyncio.run_coroutine_threadsafe(coro, loop)
                except Exception:
                    coro.close()
            except Exception:
                pass

        for step_idx in range(max_steps):
            if self.freeze_controller.is_frozen:
                await self.freeze_controller.wait_if_frozen()
            if self._is_cancelled():
                return AgentRunResult(ok=False, steps_taken=steps_taken, files_modified=files_modified, tool_history=tool_history, aborted=True, final_messages=self._sanitize_final_messages(messages[1:]))

            steer_msg = self._pop_steering()
            if steer_msg:
                import core.bus as _cb_st
                _cb_st.comfy_steer_requested = False
                was_steered = True
                if self._is_answer_only_interrupt(steer_msg):
                    force_text_only_next_turn = True
                recent_sigs.clear()
                cycle_block_count = 0
                last_fail_sig = None
                identical_fail_streak = 0
                last_any_call_sig = None
                identical_any_call_streak = 0
                last_read_sig = None
                identical_read_streak = 0
                last_output_sig = None
                identical_output_streak = 0
                messages.append({"role": "user", "content": self._format_steering_override(steer_msg)})

            auto_compact_on = bool(getattr(capabilities, "auto_compact_context", True))
            thresh_pct = int(getattr(capabilities, "compaction_threshold", 75) or 75)
            if auto_compact_on:
                await self._summarize_and_compact_messages(messages, self._context_window(), thresh_pct)
            self.prune_messages(messages, self._context_window(), auto_compact=auto_compact_on, threshold_pct=thresh_pct)
            await self._broadcast_raw({"type": "thought_reset"})
            await self._set_state(EngineState.THINKING)

            if empty_streak > 0:
                turn_temp = min(0.55, 0.25 + 0.10 * empty_streak)
            else:
                turn_temp = 0.35 if (identical_fail_streak > 0 or (tool_history and not tool_history[-1]["ok"])) else 0.2
            active_tools_for_turn = [] if force_text_only_next_turn else tools_schema
            try:
                turn_res = await self._call_llm_turn(
                    messages,
                    active_tools_for_turn,
                    _on_live_thought,
                    temperature=turn_temp,
                    concise_retry_level=empty_streak,
                )
            except asyncio.CancelledError:
                if self._is_cancelled():
                    raise
                steer_now = self._pop_steering()
                if steer_now:
                    import core.bus as _cb_st2
                    _cb_st2.comfy_steer_requested = False
                    was_steered = True
                    if self._is_answer_only_interrupt(steer_now):
                        force_text_only_next_turn = True
                    recent_sigs.clear()
                    cycle_block_count = 0
                    messages.append({"role": "user", "content": self._format_steering_override(steer_now)})
                    continue
                raise
            await self._broadcast_raw({"type": "context_stats", **self._emit_context_stats(messages, steps_taken)})

            if self._is_cancelled():
                return AgentRunResult(ok=False, steps_taken=steps_taken, files_modified=files_modified, tool_history=tool_history, aborted=True, final_messages=self._sanitize_final_messages(messages[1:]))

            if not isinstance(turn_res, dict):
                steer_after_abort = self._pop_steering()
                if steer_after_abort:
                    import core.bus as _cb_st3
                    _cb_st3.comfy_steer_requested = False
                    was_steered = True
                    if self._is_answer_only_interrupt(steer_after_abort):
                        force_text_only_next_turn = True
                    recent_sigs.clear()
                    cycle_block_count = 0
                    last_fail_sig = None
                    identical_fail_streak = 0
                    last_any_call_sig = None
                    identical_any_call_streak = 0
                    last_read_sig = None
                    identical_read_streak = 0
                    last_output_sig = None
                    identical_output_streak = 0
                    messages.append({"role": "user", "content": self._format_steering_override(steer_after_abort)})
                    continue
                err_txt = str(getattr(self.llm, "last_error", "") or "LLM did not return a valid response.")
                return AgentRunResult(ok=False, final_text=err_txt, steps_taken=steps_taken, files_modified=files_modified, tool_history=tool_history, error=err_txt, final_messages=self._sanitize_final_messages(messages[1:]))

            thought = str(turn_res.get("thought") or "").strip()
            full_thought = str(turn_res.get("full_thought") or thought or "").strip()
            content = str(turn_res.get("content") or "").strip()
            tcalls = turn_res.get("tool_calls") or []
            raw_tcalls = turn_res.get("raw_tool_calls") or []

            if thought:
                await self.bus.publish(Thought(type="thought", text=thought))

            if tcalls:
                empty_streak = 0
                messages.append({
                    "role": "assistant",
                    "content": content or None,
                    "tool_calls": raw_tcalls,
                })
                pending_images: List[str] = []
                halt_error = ""

                for idx, tc in enumerate(tcalls):
                    tc_id = str(tc.get("id") or f"call_{idx}")
                    raw_name = str(tc.get("name") or "").strip()
                    parse_err = str(tc.get("parse_error") or "").strip()

                    if self._is_cancelled():
                        for rem in tcalls[idx:]:
                            messages.append({"role": "tool", "tool_call_id": str(rem.get("id") or ""), "name": str(rem.get("name") or "tool"), "content": "(cancelled)"})
                        return AgentRunResult(ok=False, steps_taken=steps_taken, files_modified=files_modified, tool_history=tool_history, aborted=True, final_messages=self._sanitize_final_messages(messages[1:]))

                    if parse_err or not raw_name:
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tc_id,
                            "name": raw_name or "tool",
                            "content": f"ERROR: invalid tool arguments JSON ({parse_err or 'missing name'}). Retry with valid JSON.",
                        })
                        continue

                    t_name, t_args = self.normalize_tool_call(raw_name, tc.get("args"))
                    steps_taken += 1

                    try:
                        any_sig = (t_name, json.dumps(t_args, sort_keys=True, ensure_ascii=False))
                    except Exception:
                        any_sig = (t_name, str(t_args))

                    if any_sig == last_any_call_sig:
                        identical_any_call_streak += 1
                    else:
                        last_any_call_sig = any_sig
                        identical_any_call_streak = 1

                    if identical_any_call_streak >= 2:
                        dup_err = "Duplicate identical tool call blocked. Do not repeat the exact same call; proceed to the next step or answer the user directly."
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tc_id,
                            "name": t_name,
                            "content": dup_err,
                        })
                        tool_history.append({
                            "name": t_name,
                            "args": dict(t_args),
                            "ok": False,
                            "summary": f"{t_name}(duplicate) -> BLOCKED",
                            "output_preview": dup_err,
                        })
                        if identical_any_call_streak >= 3:
                            halt_error = dup_err
                            for rem in tcalls[idx + 1:]:
                                messages.append({"role": "tool", "tool_call_id": str(rem.get("id") or ""), "name": str(rem.get("name") or "tool"), "content": "(halted)"})
                            break
                        continue

                    recent_sigs.append(any_sig)
                    if len(recent_sigs) > 12:
                        recent_sigs = recent_sigs[-12:]
                    cyc_period = self._detect_periodic_cycle(recent_sigs)
                    if cyc_period is not None:
                        cycle_block_count += 1
                        cyc_err = (
                            f"REPEATING CYCLE BLOCKED ({cyc_period}-step loop repeated 3 times with no state change). "
                            "Do NOT keep looping the same click/wait/read_page_source sequence! "
                            "Switch to a completely different approach (e.g., click(element_id=..., button='double'), "
                            "drag_and_drop, select_file_in_dialog, hotkey, gui_batch, take_screenshot(window_title=..., annotate=True), "
                            "or creative_app_control), OR stop calling tools and explain the exact blocker to the user."
                        )
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tc_id,
                            "name": t_name,
                            "content": cyc_err,
                        })
                        tool_history.append({
                            "name": t_name,
                            "args": dict(t_args),
                            "ok": False,
                            "summary": f"{t_name}(cycle-{cyc_period}) -> BLOCKED",
                            "output_preview": cyc_err,
                        })
                        if cycle_block_count >= 2:
                            halt_error = cyc_err
                            for rem in tcalls[idx + 1:]:
                                messages.append({"role": "tool", "tool_call_id": str(rem.get("id") or ""), "name": str(rem.get("name") or "tool"), "content": "(halted)"})
                            break
                        continue

                    ok_flag, result_text, img_b64, raw_dict = await self._execute_single_tool(
                        t_name, t_args, vision_provider=vision_provider, lang=lang
                    )
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tc_id,
                        "name": t_name,
                        "content": result_text,
                    })

                    summary_str = f"{t_name}({self.format_compact_args(t_name, t_args)}) -> {'OK' if ok_flag else 'FAILED'}"
                    tool_history.append({
                        "name": t_name,
                        "args": dict(t_args),
                        "ok": ok_flag,
                        "summary": summary_str,
                        "output_preview": result_text[:900],
                    })
                    if self._on_step_recorded:
                        try:
                            self._on_step_recorded(summary_str, {"name": t_name, "args": dict(t_args), "ok": ok_flag, "error_sig": "" if ok_flag else result_text[:200]}, ok_flag)
                        except Exception:
                            pass

                    if ok_flag and t_name in self._MUTATING_TOOLS:
                        fpath = str(t_args.get("path") or "").strip()
                        if fpath and fpath not in files_modified:
                            files_modified.append(fpath)

                    if ok_flag and (t_name in self._MUTATING_TOOLS or t_name == "run_command"):
                        read_counts.clear()

                    if ok_flag and t_name in ("taligent_self_control", "mcp_call"):
                        try:
                            from core.mcp_client import mcp_client_manager
                            non_mcp = [sch for sch in tools_schema if not str((sch.get("function") or {}).get("name") or "").startswith("mcp__")]
                            fresh_mcp = mcp_client_manager.get_openai_tool_schemas(disabled=getattr(self.tools, "disabled_tools", set()))
                            tools_schema[:] = non_mcp + fresh_mcp
                        except Exception:
                            pass

                    if ok_flag and t_name in ("comfyui", "comfyui_control", "comfyui_studio_run") and "/view?" in result_text:
                        pm = re.search(r"\[USED_PROMPT\][\s\S]*?\[/USED_PROMPT\]", result_text)
                        mlines = [ln.strip() for ln in result_text.splitlines() if re.search(r"(!\[[^\]]*\]\(https?://[^)]+\)|\[[^\]]+\]\(file:///[^)]+\))", ln)]
                        if mlines:
                            comfy_media = (f"{pm.group(0)}\n" if pm else "") + "\n".join(mlines)

                    if img_b64:
                        pending_images.append(img_b64)

                    if ok_flag and stop_on_create_plan and t_name == "create_plan":
                        for rem in tcalls[idx + 1:]:
                            messages.append({"role": "tool", "tool_call_id": str(rem.get("id") or ""), "name": str(rem.get("name") or "tool"), "content": "(skipped after plan creation)"})
                        plan_state = raw_dict.get("state") if isinstance(raw_dict, dict) else None
                        return AgentRunResult(
                            ok=True,
                            final_text=content or result_text,
                            steps_taken=steps_taken,
                            files_modified=files_modified,
                            tool_history=tool_history,
                            created_plan=plan_state,
                            final_messages=self._sanitize_final_messages(messages[1:]),
                        )

                    # Minimal honest loop protection: 3 consecutive identical failures or 3 identical consecutive reads
                    if ok_flag:
                        last_fail_sig = None
                        identical_fail_streak = 0
                        if t_name in self._READ_TOOLS:
                            r_sig = (t_name, json.dumps(t_args, sort_keys=True, ensure_ascii=False))
                            read_counts[r_sig] = read_counts.get(r_sig, 0) + 1
                            if read_counts[r_sig] >= 3 and messages and messages[-1].get("role") == "tool":
                                messages[-1]["content"] = (
                                    str(messages[-1]["content"])
                                    + "\n[Note: You already read this exact file/range with no edits since; proceed to edit or run verification instead of re-reading.]"
                                )
                            if r_sig == last_read_sig:
                                identical_read_streak += 1
                            else:
                                last_read_sig = r_sig
                                identical_read_streak = 1
                            if identical_read_streak >= 3:
                                halt_error = f"Repeated identical read '{t_name}' 3 times in a row without progress."
                                for rem in tcalls[idx + 1:]:
                                    messages.append({"role": "tool", "tool_call_id": str(rem.get("id") or ""), "name": str(rem.get("name") or "tool"), "content": "(halted)"})
                                break
                        else:
                            last_read_sig = None
                            identical_read_streak = 0
                    else:
                        last_read_sig = None
                        identical_read_streak = 0
                        sig_arg = str(t_args.get("path") or "").strip().lower() if t_name in self._MUTATING_TOOLS else json.dumps(t_args, sort_keys=True, ensure_ascii=False)
                        f_sig = (t_name, sig_arg, re.sub(r"\s+", " ", result_text)[:120].lower())
                        if f_sig == last_fail_sig:
                            identical_fail_streak += 1
                        else:
                            last_fail_sig = f_sig
                            identical_fail_streak = 1
                        if identical_fail_streak >= 3:
                            halt_error = result_text[:600]
                            for rem in tcalls[idx + 1:]:
                                messages.append({"role": "tool", "tool_call_id": str(rem.get("id") or ""), "name": str(rem.get("name") or "tool"), "content": "(halted)"})
                            break

                    # Track identical output returned repeatedly even with slightly tweaked command args
                    out_norm = re.sub(r"\s+", " ", result_text or "")[:240].strip().lower()
                    out_sig = (t_name, out_norm)
                    if ok_flag and out_norm and t_name not in ("wait",):
                        if out_sig == last_output_sig:
                            identical_output_streak += 1
                        else:
                            last_output_sig = out_sig
                            identical_output_streak = 1
                        if identical_output_streak >= 3:
                            halt_error = f"Tool '{t_name}' returned identical output 3 times in a row with no progress."
                            for rem in tcalls[idx + 1:]:
                                messages.append({"role": "tool", "tool_call_id": str(rem.get("id") or ""), "name": str(rem.get("name") or "tool"), "content": "(halted)"})
                            break

                    extra_steer = self._pop_steering()
                    steered_tool = isinstance(raw_dict, dict) and bool(raw_dict.get("steered"))
                    if extra_steer or steered_tool:
                        import core.bus as _cb_st4
                        _cb_st4.comfy_steer_requested = False
                        was_steered = True
                        if extra_steer and self._is_answer_only_interrupt(extra_steer):
                            force_text_only_next_turn = True
                        elif steered_tool:
                            err_hint = str((raw_dict or {}).get("error") or (raw_dict or {}).get("output") or "")
                            if self._is_answer_only_interrupt(err_hint):
                                force_text_only_next_turn = True
                        recent_sigs.clear()
                        cycle_block_count = 0
                        last_fail_sig = None
                        identical_fail_streak = 0
                        last_any_call_sig = None
                        identical_any_call_streak = 0
                        last_read_sig = None
                        identical_read_streak = 0
                        last_output_sig = None
                        identical_output_streak = 0
                    if extra_steer:
                        for rem in tcalls[idx + 1:]:
                            messages.append({"role": "tool", "tool_call_id": str(rem.get("id") or ""), "name": str(rem.get("name") or "tool"), "content": "(preempted by user steering)"})
                        messages.append({"role": "user", "content": self._format_steering_override(extra_steer)})
                        break
                    if steered_tool:
                        for rem in tcalls[idx + 1:]:
                            messages.append({"role": "tool", "tool_call_id": str(rem.get("id") or ""), "name": str(rem.get("name") or "tool"), "content": "(preempted by user steering)"})
                        break

                if halt_error:
                    if not halt_synthesized:
                        halt_synthesized = True
                        force_text_only_next_turn = True
                        messages.append({
                            "role": "user",
                            "content": (
                                f"[LOOP STOPPED — ANSWER USER NOW]: Execution was halted to prevent repeated/redundant tool calls ({halt_error[:260]}). "
                                "DO NOT call any more tools. In the user's language, honestly summarize what you already measured/completed, "
                                "the exact blocker that stopped you, and the concrete next step."
                            ),
                        })
                        continue
                    return AgentRunResult(
                        ok=False,
                        final_text=t_msg("loop_halted_3x", lang, error=halt_error),
                        steps_taken=steps_taken,
                        files_modified=files_modified,
                        tool_history=tool_history,
                        error=halt_error,
                        steered_stop=bool(was_steered),
                        final_messages=self._sanitize_final_messages(messages[1:]),
                    )

                for b64_img in pending_images:
                    messages.append({
                        "role": "user",
                        "content": [
                            {"type": "text", "text": "Attached image from tool inspection/screenshot:"},
                            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64_img}"}},
                        ],
                    })
                if not stop_on_create_plan and not wrapup_nudged and max_steps >= 8 and step_idx == max_steps - 2:
                    wrapup_nudged = True
                    messages.append({
                        "role": "user",
                        "content": "[Stage step budget notice: 2 turns remaining in this stage. Apply your targeted fix and run the verification check now, or summarize exact remaining issues.]",
                    })
                continue

            # Model returned no tool calls
            if content:
                empty_streak = 0
                messages.append({"role": "assistant", "content": content})
                # CRITICAL: When steered or forced text-only synthesis, NEVER nudge back into tool loops!
                if was_steered or force_text_only_next_turn or halt_synthesized:
                    return AgentRunResult(
                        ok=True,
                        final_text=content,
                        steps_taken=steps_taken,
                        files_modified=files_modified,
                        tool_history=tool_history,
                        comfy_media=comfy_media,
                        steered_stop=bool(was_steered),
                        final_messages=self._sanitize_final_messages(messages[1:]),
                    )
                if stop_on_create_plan and require_plan_call and not plan_nudged_once:
                    plan_nudged_once = True
                    messages.append({
                        "role": "user",
                        "content": "Do not output a text plan or start writing files directly. Call `create_plan(objective, tasks, rules)` now to organize the work into 2-6 small verifiable stages.",
                    })
                    continue
                if tool_history and not tool_history[-1]["ok"] and not failure_nudged_once:
                    failure_nudged_once = True
                    messages.append({
                        "role": "user",
                        "content": "The last tool failed. Diagnose the exact error and call a tool right now to fix or retry cleanly (only reply with plain text if the error genuinely cannot be resolved without user intervention).",
                    })
                    continue
                return AgentRunResult(
                    ok=True,
                    final_text=content,
                    steps_taken=steps_taken,
                    files_modified=files_modified,
                    tool_history=tool_history,
                    comfy_media=comfy_media,
                    final_messages=self._sanitize_final_messages(messages[1:]),
                )

            empty_streak += 1
            if empty_streak <= 3:
                if len(full_thought) > 2200:
                    digest = full_thought[:800] + "\n...[truncated]...\n" + full_thought[-1400:]
                else:
                    digest = full_thought
                thought_hint = f"\nYour partial notes from the interrupted reasoning:\n{digest}\n\n" if digest else "\n"
                recovery_prompt = (
                    "[THINKING OVERFLOW RECOVERY — ACTION REQUIRED NOW]: Your previous turn ran out of budget inside <think> "
                    "without emitting a tool call or final answer (do NOT enumerate words or lines one-by-one like '1. word -> correct'!)."
                    f"{thought_hint}"
                    "Keep <think> strictly under 4 short sentences, do NOT re-check unchanged words, and IMMEDIATELY emit your tool call "
                    "(for large files, apply edits in focused batches via `replace_file_content` or `write_file` using forward-slash paths like \"D:/folder/file.md\") "
                    "or write your final answer now."
                )
                prev_c = str(messages[-1].get("content") or "") if messages else ""
                if messages and messages[-1].get("role") == "user" and (
                    prev_c.startswith("[THINKING OVERFLOW RECOVERY") or prev_c.startswith("[EMPTY TURN RECOVERY]:")
                ):
                    messages[-1] = {"role": "user", "content": recovery_prompt}
                else:
                    messages.append({"role": "user", "content": recovery_prompt})
                continue
            last_tool_info = f" ({tool_history[-1].get('summary', '')})" if tool_history else ""
            honest_err = f"{t_msg('empty_model_response', lang)}{last_tool_info}"
            return AgentRunResult(
                ok=False,
                final_text=honest_err,
                steps_taken=steps_taken,
                files_modified=files_modified,
                tool_history=tool_history,
                error="empty_model_response_after_steps" if tool_history else "empty_model_response",
                comfy_media=comfy_media,
                final_messages=self._sanitize_final_messages(messages[1:]),
            )

        return AgentRunResult(
            ok=False,
            final_text=t_msg("max_steps_reached", lang, max_steps=max_steps),
            steps_taken=steps_taken,
            files_modified=files_modified,
            tool_history=tool_history,
            error=f"max_steps ({max_steps}) reached",
            comfy_media=comfy_media,
            final_messages=self._sanitize_final_messages(messages[1:]),
        )
