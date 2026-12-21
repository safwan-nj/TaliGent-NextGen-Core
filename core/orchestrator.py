import time
import logging
import os
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from core.agent_loop import AgentLoop, AgentRunResult
from core.capabilities import capabilities
from core.llm_client import LLMClient
from core.messages import Thought
from core.state import EngineState
from core.strings import (
    COMFYUI_MEDIA_DIRECTIVE,
    DIRECT_SYSTEM_PROMPT,
    GREETING_PHRASES,
    PLANNER_SYSTEM_PROMPT,
    RESUME_PHRASES,
    WORKER_SYSTEM_PROMPT,
    detect_lang,
    t_msg,
)
from core.task_store import TaskStore

logger = logging.getLogger("TaskOrchestrator")


class TaskOrchestrator:
    """Clean Plan-Then-Execute stage coordinator with isolated per-stage contexts."""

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
        vision_provider: Any = None,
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
        self.vision = vision_provider
        self._on_step_recorded = on_step_recorded
        self._session_plan: Dict[str, Any] = TaskStore.default_state()
        self._last_lang: str = ""

    def reset_session(self) -> None:
        self._session_plan = TaskStore.default_state()
        self._last_lang = ""

    def _resolve_lang(self, text: str = "") -> str:
        lang = detect_lang(text, getattr(capabilities, "ui_language", "") or self._last_lang)
        if lang:
            self._last_lang = lang
        return lang

    def _new_loop(self) -> AgentLoop:
        return AgentLoop(
            llm=self.llm,
            tools=self.tools,
            bus=self.bus,
            config=self.config,
            freeze_controller=self.freeze_controller,
            permission_requester=self._request_permission,
            state_setter=self._set_state,
            is_cancelled=self._is_cancelled,
            pop_steering=self._pop_steering,
            on_step_recorded=self._on_step_recorded,
        )

    @staticmethod
    def _build_workspace_snapshot(ws_root: Optional[str]) -> str:
        if not ws_root or not os.path.isdir(ws_root):
            return ""
        skip_dirs = {".git", "node_modules", "__pycache__", ".taligent", "venv", "voices_env"}
        lines = [f"Workspace root: {ws_root}"]
        rel_files = []
        top_dirs = []
        try:
            entries = sorted(
                e for e in os.listdir(ws_root)
                if not e.startswith(".") and e not in skip_dirs
            )
            for name in entries:
                full = os.path.join(ws_root, name)
                if os.path.isfile(full):
                    rel_files.append(name)
                elif os.path.isdir(full):
                    top_dirs.append(name)
                    try:
                        sub_entries = sorted(
                            s for s in os.listdir(full)
                            if not s.startswith(".") and s not in skip_dirs
                        )
                        for sub in sub_entries:
                            sub_full = os.path.join(full, sub)
                            rel = f"{name}/{sub}"
                            if os.path.isfile(sub_full):
                                rel_files.append(rel)
                            elif os.path.isdir(sub_full):
                                top_dirs.append(rel)
                    except Exception:
                        pass
            if top_dirs:
                lines.append(f"Directories: {', '.join(top_dirs[:20])}")
            if rel_files:
                lines.append(f"Files: {', '.join(rel_files[:40])}")
            if not top_dirs and not rel_files:
                lines.append("Files: (workspace is empty)")
        except Exception:
            pass

        extra_roots = list(getattr(capabilities, "extra_roots_display", None) or getattr(capabilities, "extra_roots", None) or [])
        if extra_roots:
            extra_blocks = []
            for er in extra_roots:
                try:
                    if not er or not os.path.isdir(er):
                        continue
                    e_dirs, e_files = [], []
                    for entry in sorted(e for e in os.listdir(er) if not e.startswith(".") and e not in skip_dirs):
                        full = os.path.join(er, entry)
                        if os.path.isfile(full):
                            e_files.append(entry)
                        elif os.path.isdir(full):
                            e_dirs.append(entry)
                    block = [f"- Extra Root: {er}"]
                    if e_dirs:
                        block.append(f"  Directories: {', '.join(e_dirs[:15])}")
                    if e_files:
                        block.append(f"  Files: {', '.join(e_files[:25])}")
                    extra_blocks.append("\n".join(block))
                except Exception:
                    pass
            if extra_blocks:
                lines.append("Attached Extra Workspace Folders (FULL READ/WRITE/EDIT ACCESS GRANTED — NO PERMISSION NEEDED):")
                lines.extend(extra_blocks)

        return "\n".join(lines)

    @staticmethod
    def _is_comfy_enabled() -> bool:
        try:
            from core.integrations import integrations_manager
            cfg = integrations_manager.load_config().get("comfyui", {})
            return bool(cfg.get("enabled", True))
        except Exception:
            return True

    @classmethod
    def _detect_domain(cls, goal: str = "", plan_state: Optional[Dict[str, Any]] = None, ws_root: Optional[str] = None) -> str:
        """Select active tool domain purely from enabled integrations — never by message keyword guessing."""
        return "comfy_media" if cls._is_comfy_enabled() else "general"

    def _tools_for(self, domain: str, mode: str, goal: str = "") -> List[Dict[str, Any]]:
        eff_domain = "comfy_media" if (domain == "comfy_media" or self._is_comfy_enabled()) else "general"
        return self.tools.get_openai_tool_schemas(
            domain=eff_domain,
            include_gui=bool(capabilities.mouse_enabled),
            include_vision=bool(capabilities.vision_enabled),
            allow_ffmpeg=True,
            include_whatsapp=bool(getattr(self.tools, "whatsapp_manager", None)),
            mode=mode,
            include_desktop=bool(capabilities.mouse_enabled),
            include_web=True,
            allow_tts=True,
            include_skill_creator=False,
        )

    @classmethod
    def _is_resume_request(cls, goal: str) -> bool:
        clean = (goal or "").strip().lower()
        if not clean or len(clean) > 45:
            return False
        return any(p in clean for p in RESUME_PHRASES)

    @classmethod
    def _needs_upfront_planning(cls, goal: str, plan_state: Dict[str, Any], ws_root: Optional[str] = None) -> bool:
        txt = (goal or "").strip()
        if not txt:
            return False
        lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
        bullet_lines = sum(
            1 for ln in lines
            if ln.startswith(("-", "*", "•"))
            or (len(ln) >= 2 and ln[0].isdigit() and ln[1] in (".", ")"))
        )
        if len(txt) >= 320 or (bullet_lines >= 3 and len(txt) >= 200):
            return True
        if ws_root and os.path.isdir(ws_root) and len(txt) >= 140:
            try:
                skip = {".git", ".taligent", "node_modules", "__pycache__", "venv", "voices_env"}
                has_entries = any(
                    not e.startswith(".") and e not in skip
                    for e in os.listdir(ws_root)
                )
            except Exception:
                has_entries = True
            is_single_question = len(lines) <= 1 and txt.endswith(("?", "\u061f"))
            if not has_entries and not is_single_question:
                return True
        return False

    @staticmethod
    def _build_attempt_handoff(res: AgentRunResult) -> str:
        """Build an actionable summary of prior stage work so retries verify or patch instead of re-reading everything."""
        lines: List[str] = ["PREVIOUS ATTEMPT FAILED / STOPPED:"]
        if res.error:
            lines.append(f"- Stop reason: {res.error[:240]}")
        if res.files_modified:
            lines.append(f"- Files already created/modified on disk: {', '.join(res.files_modified[:15])}")
        failed_entry = next((t for t in reversed(res.tool_history) if t.get("ok") is False), None)
        cmd_entry = next(
            (t for t in reversed(res.tool_history) if t.get("name") == "run_command" and t.get("output_preview")),
            None,
        )
        if failed_entry and failed_entry.get("output_preview"):
            lines.append(f"- Latest failed tool ({failed_entry.get('name')}):\n{str(failed_entry['output_preview'])[:900]}")
        elif cmd_entry and cmd_entry.get("output_preview"):
            lines.append(f"- Latest command output ({cmd_entry.get('summary')}):\n{str(cmd_entry['output_preview'])[:900]}")
        if res.tool_history:
            recent = [str(t.get("summary") or "") for t in res.tool_history[-4:] if t.get("summary")]
            if recent:
                lines.append("- Recent actions:\n  " + "\n  ".join(recent))
        lines.append(
            "Workspace files from the previous attempt are already on disk. "
            "Do NOT blindly re-read every file from line 1; run the verification command first "
            "or inspect ONLY the failing file/symbol, apply the targeted fix, and verify."
        )
        return "\n".join(lines)

    def _build_worker_prompt(
        self,
        ws_root: Optional[str],
        plan_state: Dict[str, Any],
        task: Dict[str, Any],
        pos_idx: int,
        total_tasks: int,
        user_note: str = "",
    ) -> str:
        parts: List[str] = []
        ws_snap = self._build_workspace_snapshot(ws_root)
        if ws_snap:
            parts.append(ws_snap)

        if plan_state.get("objective"):
            parts.append(f"Project Objective: {plan_state['objective']}")

        spec_preview = TaskStore.read_spec(ws_root, fallback_state=self._session_plan, max_chars=2500)
        if spec_preview:
            spec_ref = plan_state.get("spec_file") or ".taligent/spec.md"
            parts.append(f"Project Specification ({spec_ref}):\n{spec_preview}")

        rules = plan_state.get("rules") or []
        if rules:
            parts.append("Project Rules:\n" + "\n".join(f"- {r}" for r in rules))

        done_tasks = [t for t in (plan_state.get("tasks") or []) if t.get("status") == "done"]
        if done_tasks:
            done_lines = []
            for dt in done_tasks:
                res_tail = f" — {dt['result'].splitlines()[0][:140]}" if dt.get("result") else ""
                done_lines.append(f"- [x] Stage {dt['id']}: {dt['title']}{res_tail}")
            parts.append("Completed Prior Stages:\n" + "\n".join(done_lines))

        if user_note and not self._is_resume_request(user_note):
            parts.append(f"User Instruction: {user_note}")

        files_list = task.get("files") or []
        stage_lines = [
            f"ASSIGNED STAGE ({pos_idx}/{total_tasks}):",
            f"- Stage ID: {task.get('id')}",
            f"- Title: {task.get('title')}",
        ]
        if task.get("details"):
            stage_lines.append(f"- Details: {task['details']}")
        if files_list:
            stage_lines.append(f"- Target files: {', '.join(files_list)}")
        if task.get("verify"):
            stage_lines.append(f"- Verification check (MUST run and pass): {task['verify']}")
        parts.append("\n".join(stage_lines))

        prev_res = str(task.get("result") or "").strip()
        if prev_res:
            parts.append(
                f"Previous Attempt State (resuming stage):\n{prev_res}\n"
                "Run the verification check or inspect only the failing file first instead of re-reading all existing files blindly."
            )
        return "\n\n".join(parts)

    async def _execute_plan(
        self,
        ws_root: Optional[str],
        plan_state: Dict[str, Any],
        user_note: str = "",
        attached_image: Optional[str] = None,
        resume_failed: bool = False,
        lang: str = "",
    ) -> AgentRunResult:
        all_files: List[str] = []
        all_history: List[Dict[str, Any]] = []
        total_steps = 0
        last_reply = ""
        last_comfy_media = ""
        img_pending = attached_image
        stage_lang = lang or self._resolve_lang(plan_state.get("objective") or user_note)
        plan_t0 = time.monotonic()

        async def _emit_orchestrator_watcher(active: bool, text: str = "", pct: Optional[int] = None, step_info: str = "") -> None:
            if hasattr(self.bus, "broadcast_raw"):
                try:
                    await self.bus.broadcast_raw({
                        "type": "watcher_status",
                        "active": active,
                        "elapsed_sec": int(max(0, time.monotonic() - plan_t0)),
                        "status_text": text,
                        "progress_pct": pct,
                        "step_info": step_info,
                    })
                except Exception:
                    pass

        try:
            import core.bus as _cb_orch
            while True:
                if self._is_cancelled():
                    return AgentRunResult(ok=False, steps_taken=total_steps, files_modified=all_files, tool_history=all_history, aborted=True)
                if getattr(_cb_orch, "comfy_steer_requested", False):
                    return AgentRunResult(ok=True, final_text=last_reply, steps_taken=total_steps, files_modified=all_files, tool_history=all_history, comfy_media=last_comfy_media, steered_stop=True)

                plan_state = TaskStore.load(ws_root, fallback_state=self._session_plan)
                task = TaskStore.next_pending_task(plan_state, include_failed=resume_failed)
                resume_failed = False
                if not task:
                    break

                tasks = plan_state.get("tasks") or []
                total_tasks = len(tasks)
                tid = str(task.get("id"))
                pos_idx = next((i for i, t in enumerate(tasks, 1) if str(t.get("id")) == tid), 1)

                TaskStore.update_task(tid, "in_progress", workspace_root=ws_root, fallback_state=self._session_plan)
                plan_state = TaskStore.load(ws_root, fallback_state=self._session_plan)

                stage_title = str(task.get("title") or tid)
                pct_val = int(((pos_idx - 1) / max(1, total_tasks)) * 100)
                await _emit_orchestrator_watcher(
                    True,
                    text=t_msg("stage_progress", stage_lang, pos=pos_idx, total=total_tasks, title=stage_title),
                    pct=max(5, pct_val),
                    step_info=f"Orchestrator {pos_idx}/{total_tasks}",
                )

                await self.bus.publish(Thought(
                    type="thought",
                    text=t_msg("stage_progress", stage_lang, pos=pos_idx, total=total_tasks, title=task.get("title")),
                ))

                domain = self._detect_domain(f"{plan_state.get('objective', '')} {task.get('title', '')}", plan_state, ws_root)
                sys_prompt = WORKER_SYSTEM_PROMPT + (f"\n\n{COMFYUI_MEDIA_DIRECTIVE}" if domain != "coding_app" else "")
                worker_tools = self._tools_for(domain, "worker", f"{plan_state.get('objective', '')} {task.get('title', '')}")

                stage_prompt = self._build_worker_prompt(ws_root, plan_state, task, pos_idx, total_tasks, user_note=user_note)
                _cfg_steps = int(getattr(capabilities, "max_steps", 0) or 0)
                worker_max_steps = max(5, min(60, _cfg_steps)) if _cfg_steps > 0 else 28
                retry_max_steps = max(5, min(60, _cfg_steps)) if _cfg_steps > 0 else 20
                res = await self._new_loop().run(
                    system_prompt=sys_prompt,
                    user_prompt=stage_prompt,
                    tools_schema=worker_tools,
                    max_steps=worker_max_steps,
                    attached_image=img_pending,
                    stop_on_create_plan=False,
                    vision_provider=self.vision,
                    lang=stage_lang,
                )
                img_pending = None
                total_steps += res.steps_taken
                all_history.extend(res.tool_history)
                stage_files = list(res.files_modified)
                for f in res.files_modified:
                    if f not in all_files:
                        all_files.append(f)
                if res.comfy_media:
                    last_comfy_media = res.comfy_media

                if res.aborted:
                    return AgentRunResult(ok=False, steps_taken=total_steps, files_modified=all_files, tool_history=all_history, aborted=True)
                if getattr(res, "steered_stop", False):
                    return AgentRunResult(
                        ok=True,
                        final_text=res.final_text,
                        steps_taken=total_steps,
                        files_modified=all_files,
                        tool_history=all_history,
                        comfy_media=last_comfy_media,
                        steered_stop=True,
                        final_messages=res.final_messages,
                    )

                if not res.ok:
                    logger.info(f"Stage {tid} failed ({res.error}); retrying once in a fresh context.")
                    fresh_stage_prompt = self._build_worker_prompt(ws_root, plan_state, task, pos_idx, total_tasks, user_note=user_note)
                    retry_prompt = f"{fresh_stage_prompt}\n\n{self._build_attempt_handoff(res)}"
                    res = await self._new_loop().run(
                        system_prompt=sys_prompt,
                        user_prompt=retry_prompt,
                        tools_schema=worker_tools,
                        max_steps=retry_max_steps,
                        stop_on_create_plan=False,
                        vision_provider=self.vision,
                        lang=stage_lang,
                    )
                    total_steps += res.steps_taken
                    all_history.extend(res.tool_history)
                    for f in res.files_modified:
                        if f not in stage_files:
                            stage_files.append(f)
                        if f not in all_files:
                            all_files.append(f)
                    if res.comfy_media:
                        last_comfy_media = res.comfy_media
                    if res.aborted:
                        return AgentRunResult(ok=False, steps_taken=total_steps, files_modified=all_files, tool_history=all_history, aborted=True)
                    if getattr(res, "steered_stop", False):
                        return AgentRunResult(
                            ok=True,
                            final_text=res.final_text,
                            steps_taken=total_steps,
                            files_modified=all_files,
                            tool_history=all_history,
                            comfy_media=last_comfy_media,
                            steered_stop=True,
                            final_messages=res.final_messages,
                        )

                if res.ok:
                    last_reply = res.final_text
                    files_note = f" | Files: {', '.join(stage_files)}" if stage_files else ""
                    note = (res.final_text.strip()[:260] + files_note).strip()
                    TaskStore.update_task(tid, "done", result=note, workspace_root=ws_root, fallback_state=self._session_plan)
                    TaskStore.record_milestone(f"[Stage {tid}] {task.get('title')}{files_note}", workspace_root=ws_root, fallback_state=self._session_plan)
                else:
                    failed_entry = next((t for t in reversed(res.tool_history) if t.get("ok") is False), None)
                    if not failed_entry:
                        failed_entry = next(
                            (t for t in reversed(res.tool_history) if t.get("name") == "run_command" and t.get("output_preview")),
                            None,
                        )
                    fail_parts: List[str] = []
                    if res.error:
                        fail_parts.append(res.error[:120])
                    elif res.final_text:
                        fail_parts.append(res.final_text[:120])
                    if stage_files:
                        fail_parts.append(f"Files: {', '.join(stage_files[:8])}")
                    if failed_entry and failed_entry.get("output_preview"):
                        fail_parts.append(f"Last {failed_entry.get('name')}: {str(failed_entry['output_preview'])[:220]}")
                    fail_note = " | ".join(fail_parts)[:500]
                    TaskStore.update_task(tid, "failed", result=fail_note, workspace_root=ws_root, fallback_state=self._session_plan)
                    summary = TaskStore.render_summary(TaskStore.load(ws_root, fallback_state=self._session_plan))
                    err_body = res.final_text or res.error or t_msg("stage_failed_default", stage_lang)
                    return AgentRunResult(
                        ok=False,
                        final_text=t_msg(
                            "stage_stopped",
                            stage_lang,
                            pos=pos_idx,
                            total=total_tasks,
                            title=task.get("title"),
                            err=err_body,
                            summary=summary,
                        ),
                        steps_taken=total_steps,
                        files_modified=all_files,
                        tool_history=all_history,
                        error=res.error,
                        comfy_media=last_comfy_media,
                    )

        finally:
            await _emit_orchestrator_watcher(False)

        final_summary = TaskStore.render_summary(TaskStore.load(ws_root, fallback_state=self._session_plan))
        has_tool_failure = any(t.get("ok") is False for t in all_history)
        if has_tool_failure and last_reply:
            final_text = last_reply
        else:
            msg_parts = [t_msg("all_stages_done", stage_lang)]
            if last_reply:
                msg_parts.append(last_reply)
            if final_summary:
                msg_parts.append(final_summary)
            if last_comfy_media and "/view?" not in "\n".join(msg_parts):
                msg_parts.append(last_comfy_media)
            final_text = "\n\n".join(msg_parts)
        return AgentRunResult(
            ok=True,
            final_text=final_text,
            steps_taken=total_steps,
            files_modified=all_files,
            tool_history=all_history,
            comfy_media=last_comfy_media,
        )

    async def handle_goal(
        self,
        goal: str,
        conversation_history: Optional[List[Dict[str, str]]] = None,
        attached_image: Optional[str] = None,
        session_messages: Optional[List[Dict[str, Any]]] = None,
    ) -> AgentRunResult:
        clean_goal = (goal or "").strip()
        low = clean_goal.lower().strip("!.? \t\u061f\u060c")
        lang = self._resolve_lang(clean_goal)

        if low in GREETING_PHRASES:
            return AgentRunResult(ok=True, final_text=t_msg("greeting_reply", lang))

        ws_root = capabilities.workspace_root
        thinking_enabled = bool(getattr(self.llm, "reasoning_enabled", False))
        ws_snap = self._build_workspace_snapshot(ws_root)

        # Keep up to the last 8 clean non-empty turns from the active conversation thread
        recent_lines: List[str] = []
        for msg in (conversation_history or [])[-8:]:
            role = "User" if str(msg.get("role") or "").lower() == "user" else "Assistant"
            txt = str(msg.get("content") or msg.get("text") or "").strip()
            if txt and txt != clean_goal:
                recent_lines.append(f"{role}: {txt[:1500]}")

        domain = self._detect_domain(clean_goal, self._session_plan if thinking_enabled else {}, ws_root)

        # Multi-stage planning & plan resumption are strictly gated on the UI Thinking toggle
        if thinking_enabled:
            if (
                bool(self._session_plan.get("tasks"))
                and TaskStore.has_incomplete_plan(self._session_plan, include_failed=True)
                and self._is_resume_request(clean_goal)
            ):
                logger.info("Resuming active session TaskStore plan (thinking enabled).")
                return await self._execute_plan(
                    ws_root,
                    self._session_plan,
                    user_note=clean_goal,
                    attached_image=attached_image,
                    resume_failed=True,
                    lang=lang,
                )

            if self._needs_upfront_planning(clean_goal, self._session_plan, ws_root):
                await self.bus.publish(Thought(type="thought", text=t_msg("planning_started", lang)))
                planner_tools = self._tools_for(domain, "planner", clean_goal)
                planner_parts: List[str] = []
                if ws_snap:
                    planner_parts.append(ws_snap)
                if recent_lines:
                    planner_parts.append("Recent Thread Messages:\n" + "\n".join(recent_lines))
                planner_parts.append(f"User Specification:\n{clean_goal}")
                planner_parts.append(
                    "Inspect the workspace briefly only if needed, then call `create_plan` "
                    "to break this specification into clean verifiable stages."
                )
                plan_res = await self._new_loop().run(
                    system_prompt=PLANNER_SYSTEM_PROMPT,
                    user_prompt="\n\n".join(planner_parts),
                    tools_schema=planner_tools,
                    max_steps=6,
                    attached_image=attached_image,
                    stop_on_create_plan=True,
                    require_plan_call=True,
                    vision_provider=self.vision,
                    lang=lang,
                )
                if plan_res.aborted:
                    return plan_res
                if plan_res.created_plan and plan_res.created_plan.get("tasks"):
                    self._session_plan.clear()
                    self._session_plan.update(plan_res.created_plan)
                    TaskStore.save(self._session_plan, workspace_root=ws_root, fallback_state=self._session_plan)
                    summary = TaskStore.render_summary(self._session_plan)
                    await self.bus.publish(Thought(type="thought", text=t_msg("plan_approved", lang, summary=summary)))
                    return await self._execute_plan(ws_root, self._session_plan, attached_image=None, lang=lang)

        # Direct execution (default whenever Thinking toggle is OFF, or simple requests when ON)
        sys_prompt = DIRECT_SYSTEM_PROMPT + (f"\n\n{COMFYUI_MEDIA_DIRECTIVE}" if self._is_comfy_enabled() else "")
        direct_tools = [
            t for t in self._tools_for(domain, "direct", clean_goal)
            if (t.get("function") or {}).get("name") not in ("create_plan", "project_plan")
        ]

        ctx_parts: List[str] = []
        if ws_snap:
            ctx_parts.append(ws_snap)
        ctx_parts.append(f"User Request:\n{clean_goal}")

        _direct_cfg_steps = int(getattr(capabilities, "max_steps", 0) or 0)
        direct_max_steps = max(5, min(60, _direct_cfg_steps)) if _direct_cfg_steps > 0 else 20
        direct_res = await self._new_loop().run(
            system_prompt=sys_prompt,
            user_prompt="\n\n".join(ctx_parts),
            tools_schema=direct_tools,
            max_steps=direct_max_steps,
            attached_image=attached_image,
            stop_on_create_plan=False,
            vision_provider=self.vision,
            lang=lang,
            history_messages=conversation_history,
            session_messages=session_messages,
        )

        if direct_res.comfy_media and "/view?" not in (direct_res.final_text or ""):
            direct_res.final_text = f"{direct_res.final_text}\n\n{direct_res.comfy_media}".strip()
        return direct_res
