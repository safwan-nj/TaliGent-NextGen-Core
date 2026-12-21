import asyncio
import json
import logging
import os
import re
import threading
import time
from typing import Any, Dict, List, Optional

from core.capabilities import capabilities
from core.config import AppConfig
from core.llm_client import LLMClient
from core.messages import AssistantResponse, FreezeEvent, PermissionRequest, StateChange, Thought
from core.orchestrator import TaskOrchestrator
from core.state import EngineState, FreezeController
from core.strings import detect_lang, t_msg
from core.task_store import TaskStore

logger = logging.getLogger("CoreEngine")


class CoreEngine:
    """Thin public facade connecting UI/Bus/Launchers/WhatsApp to TaskOrchestrator and AgentLoop."""

    def __init__(
        self,
        config: AppConfig,
        bus_client: Any,
        vision_provider: Any,
        tool_registry: Any,
        freeze_controller: Any,
        llm_client: LLMClient,
    ) -> None:
        self.config = config
        self.bus = bus_client
        self.vision = vision_provider
        self.tools = tool_registry
        self.freeze_controller = freeze_controller
        self.llm = llm_client

        self.state = EngineState.IDLE
        self.current_goal: Optional[str] = None
        self.goal_queue: List[str] = []
        self.conversation_history: List[Dict[str, str]] = []
        self.session_messages: List[Dict[str, Any]] = []
        self.active_session_id: str = ""
        self.last_completed_goal: Optional[str] = None
        self.history: List[str] = []
        self.structured_history: List[Dict[str, Any]] = []
        self.step_count: int = 0

        self.auto_reviewer_enabled: bool = True
        self.auto_compact_context: bool = True
        self.yolo_mode: str = "full" if capabilities.full_yolo else "safe"
        self.mouse_permission_granted: bool = False
        self.whatsapp_manager: Any = None
        self.attached_image_base64: Optional[str] = None
        self.goal_start_time: float = time.time()
        self.fps_interval: float = 1.0 / max(1.0, float(getattr(getattr(config, "vision", None), "capture_fps", 5.0)))

        self._cancel_requested: bool = False
        self._steer_interrupt: bool = False
        self._steer_queue: List[str] = []
        self._active_step_task: Optional[asyncio.Task] = None
        self._permission_future: Optional[asyncio.Future] = None
        self._stop_monitor = threading.Event()
        self.monitor_thread: Optional[threading.Thread] = None
        self._is_compacting: bool = False
        self._compacted_summary: Optional[str] = None
        self._session_titled: bool = False
        self._ui_lang: str = ""

        self.orchestrator = TaskOrchestrator(
            llm=self.llm,
            tools=self.tools,
            bus=self.bus,
            config=self.config,
            freeze_controller=self.freeze_controller,
            permission_requester=self._request_user_permission,
            state_setter=self._set_state,
            is_cancelled=lambda: self._cancel_requested,
            pop_steering=self._pop_steering,
            vision_provider=self.vision,
            on_step_recorded=self._record_step,
        )
        # Unified single plan/spec fallback state for tools without a workspace folder
        self._session_mission = self.orchestrator._session_plan

        if self.tools is not None:
            try:
                setattr(self.tools, "engine", self)
            except Exception:
                pass

    def _record_step(self, summary: str, entry: Dict[str, Any], _ok: bool) -> None:
        self.step_count += 1
        self.history.append(f"Step {self.step_count}: {summary}")
        self.structured_history.append(entry)

    def _pop_steering(self) -> Optional[str]:
        return self._steer_queue.pop(0) if self._steer_queue else None

    async def _broadcast_raw(self, payload: Dict[str, Any]) -> None:
        if hasattr(self.bus, "broadcast_raw"):
            try:
                await self.bus.broadcast_raw(payload)
            except Exception:
                pass

    async def _set_state(self, state: EngineState) -> None:
        if state != self.state:
            self.state = state
            await self.bus.publish(StateChange(type="state_change", state=state.value))
            if state == EngineState.IDLE:
                await self._broadcast_window_glow(False)

    async def _broadcast_window_glow(self, active: bool, window_query: Optional[str] = None) -> None:
        try:
            if not active:
                await self._broadcast_raw({"type": "window_glow", "active": False})
                return
            from core.ui_automation import ui_automation_manager
            bounds = ui_automation_manager.get_target_window_bounds(window_query)
            if bounds and bounds.get("rect"):
                await self._broadcast_raw({
                    "type": "window_glow",
                    "active": True,
                    "rect": bounds["rect"],
                    "title": bounds.get("title", ""),
                    "mode": "PURPLE_CYAN",
                })
        except Exception as e:
            logger.debug(f"_broadcast_window_glow error: {e}")

    def _lang(self, text: str = "") -> str:
        lang = detect_lang(text, getattr(capabilities, "ui_language", "") or self._ui_lang)
        if lang:
            self._ui_lang = lang
        return lang

    @staticmethod
    def _derive_fallback_title(goal: str, lang: str = "") -> str:
        txt = (goal or "").strip()
        txt = re.sub(r"[A-Za-z]:\\[^\s]+", "", txt)
        txt = re.sub(r"https?://[^\s]+", "", txt)
        first_line = txt.strip().splitlines()[0] if txt.strip() else ""
        short = " ".join(first_line.split()[:6]).strip(" :,\u060c-.")
        if len(short) > 42:
            short = short[:42].rstrip(" :,\u060c-.") + "..."
        resolved_lang = lang or detect_lang(goal, getattr(capabilities, "ui_language", ""))
        return short or t_msg("default_session_title", resolved_lang)

    def resolve_permission(self, capability: str, allowed: bool, value: Optional[str] = None) -> None:
        logger.info(f"Resolving permission for '{capability}': allowed={allowed}")
        cap = (capability or "").lower()
        if allowed:
            if cap == "mouse":
                self.mouse_permission_granted = True
                capabilities.mouse_enabled = True
            elif cap == "vision":
                capabilities.vision_enabled = True
            elif cap in ("read", "read_file", "list_dir", "system_read"):
                capabilities.allow_read = True
                capabilities.allow_system_read = True
            elif cap in ("write", "write_file"):
                capabilities.allow_write = True
            elif cap in ("edit", "edit_file"):
                capabilities.allow_edit = True
            elif cap in ("delete", "delete_ops"):
                capabilities.allow_delete = True
        if self._permission_future and not self._permission_future.done():
            self._permission_future.set_result(allowed)

    async def _request_user_permission(self, cap: str, reason: str) -> bool:
        await self._set_state(EngineState.RESTRICTED)
        self._permission_future = asyncio.get_running_loop().create_future()
        await self.bus.publish(PermissionRequest(type="permission_request", capability=cap, reason=reason))
        try:
            allowed = bool(await asyncio.wait_for(self._permission_future, timeout=60.0))
        except (asyncio.TimeoutError, asyncio.CancelledError):
            allowed = False
        finally:
            self._permission_future = None
            await self._set_state(EngineState.THINKING)
        if allowed:
            self.resolve_permission(cap, True)
        return allowed

    def set_goal(
        self,
        goal: str,
        conversation_context: Optional[List[Dict[str, str]]] = None,
        attached_image: Optional[str] = None,
        session_id: Optional[str] = None,
    ) -> None:
        clean_goal = (goal or "").strip()
        if not clean_goal:
            return
        cur_lang = self._lang(clean_goal)

        clean_sid = str(session_id or "").strip()
        if clean_sid:
            if self.active_session_id and clean_sid != self.active_session_id:
                self.session_messages = []
                self._compacted_summary = None
                self.conversation_history = []
                if getattr(self.llm, "last_usage", None) is not None:
                    self.llm.last_usage = {}
            self.active_session_id = clean_sid

        if conversation_context is not None and not self.session_messages:
            if self._compacted_summary:
                non_sys = [m for m in conversation_context if m.get("role") != "system"]
                self.conversation_history = [{"role": "system", "content": self._compacted_summary}] + non_sys[-6:]
            else:
                self.conversation_history = list(conversation_context)

            # Backfill .taligent/spec.md if missing when resuming an older/long session
            ws = capabilities.workspace_root
            if ws and os.path.isdir(ws):
                sp = TaskStore.spec_path(ws)
                if sp and not sp.is_file():
                    for msg in self.conversation_history:
                        if str(msg.get("role") or "").lower() != "user":
                            continue
                        m_txt = str(msg.get("content") or msg.get("text") or "").strip()
                        if len(m_txt) >= 350:
                            TaskStore.save_spec(m_txt, ws, fallback_state=self._session_mission)
                            break

        if self.current_goal and self.state in (EngineState.THINKING, EngineState.EXECUTING):
            self.goal_queue.append(clean_goal)
            q_pos = len(self.goal_queue)
            logger.info(f"Engine busy; queued goal at position {q_pos}: '{clean_goal[:80]}'")
            try:
                loop = asyncio.get_running_loop()
                loop.create_task(self.bus.publish(Thought(type="thought", text=t_msg("goal_queued", cur_lang, goal=clean_goal, position=q_pos))))
            except Exception:
                pass
            return

        self._activate_goal(clean_goal, attached_image=attached_image)

    def _activate_goal(self, goal: str, attached_image: Optional[str] = None) -> None:
        logger.info(f"Activating goal: {goal[:160]}")
        self._lang(goal)
        self._cancel_requested = False
        self._steer_interrupt = False
        self._steer_queue.clear()
        self.current_goal = goal
        self.history = []
        self.structured_history = []
        self.step_count = 0
        self.goal_start_time = time.time()
        self.attached_image_base64 = None
        if attached_image:
            self.attached_image_base64 = attached_image.split(",", 1)[1] if "," in attached_image else attached_image
        if hasattr(self.llm, "total_tokens_accumulated"):
            self.llm.total_tokens_accumulated = 0
        try:
            import core.bus as _cb
            _cb.clear_long_task_interrupt()
        except Exception:
            pass
        self.freeze_controller.resume()
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self._broadcast_raw({"type": "goal_started", "goal": goal}))
        except Exception:
            pass

    def inject_steering_directive(self, directive: str) -> bool:
        clean = (directive or "").strip()
        if not clean:
            return False
        if not self.current_goal or self.state == EngineState.IDLE:
            self.set_goal(clean)
            return True
        logger.info(f"Queuing live steering directive: '{clean[:120]}'")
        if not self._steer_queue or self._steer_queue[-1] != clean:
            self._steer_queue.append(clean)
        self._steer_interrupt = True
        try:
            import core.bus as _cb
            _cb.request_long_task_interrupt("steer", clean)
            if getattr(_cb, "comfy_watcher_active", False):
                def _interrupt_comfy_steer() -> None:
                    try:
                        import urllib.request
                        from core.integrations import integrations_manager
                        base = str((integrations_manager.load_config().get("comfyui") or {}).get("base_url") or "http://127.0.0.1:8188").strip().rstrip("/")
                        req = urllib.request.Request(f"{base}/interrupt", data=b"{}", headers={"Content-Type": "application/json"}, method="POST")
                        urllib.request.urlopen(req, timeout=3.0).read()
                    except Exception:
                        pass
                threading.Thread(target=_interrupt_comfy_steer, daemon=True).start()
        except Exception:
            pass
        if hasattr(self.llm, "abort"):
            try:
                self.llm.abort()
            except Exception:
                pass
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self.bus.publish(Thought(type="thought", text=t_msg("steering_received", self._lang(clean), directive=clean))))
        except Exception:
            pass
        return True

    def cancel_current_goal(self) -> None:
        self._cancel_requested = True
        self._steer_interrupt = False
        self._steer_queue.clear()
        try:
            import core.bus as _cb
            _cb.request_long_task_interrupt("cancel", "")
        except Exception:
            pass

        def _interrupt_comfy() -> None:
            try:
                import urllib.request
                from core.integrations import integrations_manager
                base = str((integrations_manager.load_config().get("comfyui") or {}).get("base_url") or "http://127.0.0.1:8188").strip().rstrip("/")
                req = urllib.request.Request(f"{base}/interrupt", data=b"{}", headers={"Content-Type": "application/json"}, method="POST")
                urllib.request.urlopen(req, timeout=3.0).read()
            except Exception:
                pass
        threading.Thread(target=_interrupt_comfy, daemon=True).start()

        if self._permission_future and not self._permission_future.done():
            try:
                self._permission_future.set_result(False)
            except Exception:
                self._permission_future.cancel()
        self._permission_future = None

        if hasattr(self.llm, "abort"):
            try:
                self.llm.abort()
            except Exception:
                pass
        if self._active_step_task and not self._active_step_task.done():
            self._active_step_task.cancel()

        cancelled = self.current_goal
        self.current_goal = None
        self.goal_queue.clear()
        self.history = []
        self.structured_history = []
        self.step_count = 0

        if not cancelled:
            try:
                asyncio.get_running_loop().create_task(self._set_state(EngineState.IDLE))
            except Exception:
                pass
            return

        stop_lang = self._lang(cancelled)
        self.conversation_history.append({"role": "user", "content": cancelled[:1000]})
        self.conversation_history.append({"role": "assistant", "content": t_msg("task_stopped_by_user", stop_lang)})
        msg = t_msg("goal_cancelled", stop_lang, goal=cancelled[:140] + ("..." if len(cancelled) > 140 else ""))
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self.bus.publish(AssistantResponse(type="assistant_response", text=msg, is_completion=False, duration_sec=0.0, tokens=0)))
            loop.create_task(self._set_state(EngineState.IDLE))
        except Exception:
            pass

    def clear_session(self) -> None:
        logger.info("Clearing CoreEngine session state.")
        self._cancel_requested = False
        self._steer_interrupt = False
        self._steer_queue.clear()
        if hasattr(self.llm, "abort"):
            try:
                self.llm.abort()
            except Exception:
                pass
        if self._active_step_task and not self._active_step_task.done():
            self._active_step_task.cancel()
        self.goal_queue.clear()
        self.conversation_history = []
        self.session_messages = []
        self.active_session_id = ""
        self.history = []
        self.structured_history = []
        self.attached_image_base64 = None
        self.current_goal = None
        self.last_completed_goal = None
        self.step_count = 0
        self._session_titled = False
        self._compacted_summary = None
        self._ui_lang = ""
        self.orchestrator.reset_session()
        self._session_mission = self.orchestrator._session_plan
        self.state = EngineState.IDLE

    def is_auto_compact_enabled(self) -> bool:
        return bool(self.auto_compact_context)

    def get_queued_goals(self) -> List[str]:
        return list(self.goal_queue)

    def clear_goal_queue(self) -> int:
        cnt = len(self.goal_queue)
        self.goal_queue.clear()
        return cnt

    def remove_queued_goal(self, index: int) -> Optional[str]:
        try:
            return self.goal_queue.pop(index)
        except IndexError:
            return None

    def remove_queued_goal_by_text(self, text: str = "", index: int = 0) -> Optional[str]:
        clean = (text or "").strip()
        if clean:
            for i, g in enumerate(self.goal_queue):
                if g.strip() == clean or clean in g:
                    return self.goal_queue.pop(i)
        return self.remove_queued_goal(index)

    def get_context_stats(self) -> Dict[str, Any]:
        window_limit = getattr(getattr(self.config, "llm", None), "context_window", 30976) or 30976
        if window_limit < 1000:
            window_limit = 30976
        last_prompt_tokens = getattr(self.llm, "last_usage", {}).get("prompt_tokens") if getattr(self, "llm", None) else None
        if last_prompt_tokens:
            current_tokens = int(last_prompt_tokens)
        elif self.session_messages:
            chars = 0
            for m in self.session_messages:
                c = m.get("content")
                c_len = len(json.dumps(c, ensure_ascii=False)) if isinstance(c, list) else len(str(c or ""))
                t_len = len(json.dumps(m.get("tool_calls") or [], ensure_ascii=False)) if m.get("tool_calls") else 0
                chars += c_len + t_len
            current_tokens = max(120, chars // 4)
        else:
            chars = sum(len(s) for s in self.history) + sum(len(str(m.get("content") or "")) for m in self.conversation_history)
            current_tokens = max(120, chars // 4)
        pct = min(100.0, (current_tokens / window_limit) * 100.0)
        return {
            "current_tokens": current_tokens,
            "limit_tokens": window_limit,
            "window_limit": window_limit,
            "percentage": pct,
            "is_auto_compact": self.is_auto_compact_enabled(),
            "history_steps": len(self.history),
            "queue_count": len(self.goal_queue),
        }

    @staticmethod
    def _group_session_messages(msgs: List[Dict[str, Any]]) -> List[List[Dict[str, Any]]]:
        """Group session messages into atomic turns so assistant(tool_calls) stays paired with tool outputs."""
        groups: List[List[Dict[str, Any]]] = []
        idx = 0
        n = len(msgs)
        while idx < n:
            m = msgs[idx]
            if m.get("role") == "assistant" and isinstance(m.get("tool_calls"), list) and m.get("tool_calls"):
                end = idx + 1
                while end < n and msgs[end].get("role") == "tool":
                    end += 1
                groups.append(msgs[idx:end])
                idx = end
            else:
                groups.append([m])
                idx += 1
        return groups

    @staticmethod
    def _format_session_msg(m: Dict[str, Any]) -> str:
        role = str(m.get("role") or "user").lower()
        content = m.get("content")
        if isinstance(content, list):
            content = "\n".join(p.get("text", "") for p in content if isinstance(p, dict) and p.get("type") == "text")
        if role == "assistant" and m.get("tool_calls"):
            calls = ", ".join(tc.get("function", {}).get("name", "tool") for tc in m["tool_calls"] if isinstance(tc, dict))
            return f"[ASSISTANT CALLED]: {calls} | {str(content or '')[:400]}"
        if role == "tool":
            return f"[TOOL {m.get('name', 'tool')}]: {str(content or '')[:900]}"
        return f"[{role.upper()}]: {str(content or '')[:1800]}"

    async def manual_compact_context(
        self,
        preserve_last_steps: int = 3,
        conversation_context: Optional[List[Dict[str, str]]] = None,
    ) -> Dict[str, Any]:
        if self._is_compacting:
            return self.get_context_stats()
        self._is_compacting = True
        ok = True
        compacted = False
        lang = self._lang()
        status_msg = t_msg("compact_already_light", lang)
        call_id = f"compact_manual_{int(time.time() * 1000)}"
        try:
            if conversation_context and len(self.conversation_history) <= 2 and not self.session_messages:
                self.conversation_history = list(conversation_context)
            stats_before = self.get_context_stats()
            before_tokens = int(stats_before.get("current_tokens", 0) or 0)
            has_content = bool(len(self.session_messages) > 2 or len(self.conversation_history) > 2 or self.history)
            if has_content:
                await self._broadcast_raw({
                    "type": "tool_call",
                    "call_id": call_id,
                    "name": "compact_context",
                    "args": {"mode": "manual", "preserve_last_steps": preserve_last_steps},
                })
                await self._broadcast_raw({"type": "compact_status", "active": True, "message": t_msg("compact_running", lang)})
                keep_tail = max(2, min(6, int(preserve_last_steps) + 1))
                conv_tail = [
                    {"role": m.get("role", "user"), "content": str(m.get("content") or m.get("text") or "")[:3000]}
                    for m in self.conversation_history[-keep_tail:]
                ]
                preserved_session_tail: List[Dict[str, Any]] = []
                if self.session_messages:
                    groups = self._group_session_messages(self.session_messages)
                    keep_groups = min(keep_tail, max(1, len(groups) - 1)) if len(groups) > 1 else len(groups)
                    older_groups = groups[:-keep_groups] if keep_groups < len(groups) else []
                    preserved_session_tail = [dict(m) for grp in groups[-keep_groups:] for m in grp]
                    raw_lines = [self._format_session_msg(m) for grp in older_groups for m in grp]
                else:
                    older_msgs = self.conversation_history[:-keep_tail] if len(self.conversation_history) > keep_tail else []
                    raw_lines = [
                        f"[{m.get('role', 'user')}]: {str(m.get('content') or m.get('text') or '')[:1800]}"
                        for m in older_msgs
                    ] + [str(h) for h in self.history[-20:]]

                # Include active TaskStore objective & stages so compaction NEVER causes task amnesia
                ws_root = capabilities.workspace_root
                try:
                    from core.task_store import TaskStore
                    plan_snapshot = TaskStore.load(ws_root, fallback_state=self._session_mission)
                    if plan_snapshot and plan_snapshot.get("tasks"):
                        raw_lines.append("[ACTIVE TASK PLAN]:\n" + TaskStore.render_summary(plan_snapshot))
                except Exception:
                    pass

                summary_text = ""
                if raw_lines:
                    compaction_prompt = (
                        "Produce a high-fidelity technical state handoff summary of this conversation so the assistant can continue seamlessly WITHOUT repeating completed steps or losing constraints.\n"
                        "Preserve exact file paths, URLs, ports, tool names, user preferences, and decisions.\n"
                        "Structure strictly into these 5 concise sections (match the user's conversation language):\n"
                        "1. Core Objective & Fixed User Constraints\n"
                        "2. Completed Work & Exact File Paths Modified/Created\n"
                        "3. Approved Technical Decisions, Ports, Tools & Settings\n"
                        "4. Remaining Tasks & Exact Next Step\n"
                        "5. Errors Already Solved (Do Not Repeat)"
                    )
                    try:
                        summary = await self.llm.chat_completion(
                            [
                                {"role": "system", "content": compaction_prompt},
                                {"role": "user", "content": "\n".join(raw_lines)[-24000:]},
                            ],
                            temperature=0.15,
                        )
                        summary_text = (summary or "").strip()[:5000]
                    except Exception:
                        summary_text = "\n".join(raw_lines[-10:])[:3000]
                if summary_text:
                    tagged_summary = f"[COMPACTED CONVERSATION MEMORY]\n{summary_text}"
                    self._compacted_summary = tagged_summary
                    if self.session_messages:
                        self.session_messages = [{"role": "system", "content": tagged_summary}] + preserved_session_tail
                    self.conversation_history = [{"role": "system", "content": tagged_summary}] + conv_tail
                    self.history = [tagged_summary]
                    if getattr(self.llm, "last_usage", None) is not None:
                        self.llm.last_usage = {}
                    after_tokens = int(self.get_context_stats().get("current_tokens", 0) or 0)
                    compacted = True
                    status_msg = t_msg("compact_done", lang, before=before_tokens, after=after_tokens)
                await self._broadcast_raw({
                    "type": "tool_result",
                    "call_id": call_id,
                    "name": "compact_context",
                    "ok": True,
                    "output": status_msg,
                })
        except Exception as e:
            ok = False
            status_msg = t_msg("compact_failed", lang, error=e)
            await self._broadcast_raw({
                "type": "tool_result",
                "call_id": call_id,
                "name": "compact_context",
                "ok": False,
                "output": status_msg,
            })
        finally:
            self._is_compacting = False
            busy = bool(self.current_goal and self.state in (EngineState.THINKING, EngineState.EXECUTING))
            stats = self.get_context_stats()
            await self._broadcast_raw({"type": "context_stats", **stats})
            await self._broadcast_raw({
                "type": "compact_status",
                "active": False,
                "ok": ok,
                "compacted": compacted,
                "message": status_msg,
                "stats": stats,
                "engine_busy": busy,
            })
        return stats

    async def start(self) -> None:
        logger.info("Starting CoreEngine (Clean Modular Orchestrator Mode)...")
        self.monitor_thread = threading.Thread(target=self._mouse_monitor_loop, daemon=True, name="EngineMonitorThread")
        self.monitor_thread.start()
        await self.run_loop()

    def stop(self) -> None:
        self._stop_monitor.set()

    def _mouse_monitor_loop(self) -> None:
        try:
            tol = max(250, int(getattr(getattr(self.config, "guard", None), "tolerance_px", 250)))
            mouse_tool = getattr(self.tools, "mouse", None)
            while not self._stop_monitor.is_set():
                if self.state == EngineState.EXECUTING and not self.freeze_controller.is_frozen:
                    expected = getattr(mouse_tool, "last_set_position", None)
                    if expected is not None and not getattr(mouse_tool, "is_moving", False):
                        curr = getattr(mouse_tool, "position", None)
                        if curr and abs(curr[0] - expected[0]) > tol and abs(curr[1] - expected[1]) > tol:
                            self.freeze_controller.freeze("User mouse override detected")
                self._stop_monitor.wait(0.12)
        except Exception as e:
            logger.debug(f"Mouse monitor loop stopped: {e}")

    async def run_loop(self) -> None:
        logger.info("CoreEngine loop started.")
        while not self._stop_monitor.is_set():
            if self.freeze_controller.is_frozen:
                await self.bus.publish(FreezeEvent(type="freeze_event", frozen=True, reason=self.freeze_controller.reason or ""))
                await self.freeze_controller.wait_if_frozen()
                await self.bus.publish(FreezeEvent(type="freeze_event", frozen=False, reason="resumed"))

            if self._cancel_requested:
                self._cancel_requested = False
                await self._set_state(EngineState.IDLE)
                await asyncio.sleep(0.2)
                continue

            if not self.current_goal:
                await self._set_state(EngineState.IDLE)
                await asyncio.sleep(0.2)
                continue

            goal_text = self.current_goal
            img_b64 = self.attached_image_base64
            self.attached_image_base64 = None

            if not self._session_titled and not self.conversation_history:
                title = self._derive_fallback_title(goal_text, lang=self._lang(goal_text))
                if title:
                    self._session_titled = True
                    await self._broadcast_raw({"type": "session_title_updated", "title": title})

            goal_lang = self._lang(goal_text)
            try:
                await self._set_state(EngineState.THINKING)
                self._active_step_task = asyncio.create_task(
                    self.orchestrator.handle_goal(
                        goal_text,
                        list(self.conversation_history),
                        attached_image=img_b64,
                        session_messages=list(self.session_messages),
                    )
                )
                res = await self._active_step_task
            except asyncio.CancelledError:
                logger.info("Active goal execution cancelled.")
                self.current_goal = None
                self.goal_queue.clear()
                self._cancel_requested = False
                await self._set_state(EngineState.IDLE)
                continue
            except Exception as err:
                logger.error(f"Goal execution failed unexpectedly: {err}", exc_info=True)
                err_reply = t_msg("goal_failed", goal_lang, error=err)
                await self.bus.publish(AssistantResponse(
                    type="assistant_response",
                    text=err_reply,
                    is_completion=False,
                    duration_sec=time.time() - self.goal_start_time,
                    tokens=getattr(self.llm, "total_tokens_accumulated", 0),
                ))
                self.current_goal = None
                await self._set_state(EngineState.IDLE)
                continue
            finally:
                self._active_step_task = None

            if self._cancel_requested or res.aborted:
                self.current_goal = None
                self.goal_queue.clear()
                self._cancel_requested = False
                await self._set_state(EngineState.IDLE)
                continue

            reply_text = (res.final_text or "").strip() or t_msg("goal_completed", goal_lang)
            is_real_completion = bool(res.ok and (res.steps_taken > 0 or res.files_modified))
            duration = time.time() - self.goal_start_time
            tokens = getattr(self.llm, "total_tokens_accumulated", 0)

            await self.bus.publish(AssistantResponse(
                type="assistant_response",
                text=reply_text,
                is_completion=is_real_completion,
                duration_sec=duration,
                tokens=tokens,
            ))

            if getattr(res, "final_messages", None):
                self.session_messages = list(res.final_messages)
            self.last_completed_goal = goal_text
            self.conversation_history.append({"role": "user", "content": goal_text})
            self.conversation_history.append({"role": "assistant", "content": reply_text})
            hist_cap = 20 if self.is_auto_compact_enabled() else 120
            if len(self.conversation_history) > hist_cap:
                self.conversation_history = self.conversation_history[-hist_cap:]

            self.current_goal = None
            if self.goal_queue:
                next_g = self.goal_queue.pop(0)
                await self.bus.publish(Thought(type="thought", text=t_msg("goal_start_queued", self._lang(next_g), goal=next_g)))
                self._activate_goal(next_g)
            else:
                await self._set_state(EngineState.IDLE)
