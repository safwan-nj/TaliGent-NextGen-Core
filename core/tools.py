import sys
import os
import time
import json
import subprocess
import asyncio
import inspect
import logging
from pathlib import Path
from typing import Callable, Any, List, Dict, Optional
from core.config import AppConfig
from core.paths import build_isolated_subprocess_env
from core.state import FreezeController
from tools.mouse import MouseController
from tools.keyboard import KeyboardController
from tools.pc_control import PCController
from core.ui_automation import ui_automation_manager
from core.calibration import calibration_manager
from tools.window_manager import WindowManager
from tools.clipboard_manager import ClipboardManager
from tools.skill_creator import SkillManager

logger = logging.getLogger("ToolRegistry")

class ToolRegistry:
    """
    Registry for all executable agent tools in the system.
    Equips the agent with 15 production-ready tools including:
    - control_pc (Universal PC & OS control tool)
    - invoke_element (Programmatic element activation - Zero Mouse)
    - read_page_source / inspect_ui (Active window & accessibility tree inspector)
    - set_element_value (Direct programmatic input entry)
    - calibrate_screen (Multi-point screen & mouse calibration grid)
    - manage_window (Focus, maximize, minimize, close windows)
    - manage_clipboard (Clipboard read/write)
    - take_screenshot, click, move_mouse, type_text, hotkey, wait, run_command, launch_app
    """
    def __init__(self, config: AppConfig, freeze_controller: FreezeController):
        self.config = config
        self.freeze = freeze_controller
        self.tools: Dict[str, Callable] = {}
        self.disabled_tools = set()
        try:
            cfg_path = Path(__file__).resolve().parent.parent / "data" / "tools_config.json"
            if cfg_path.exists():
                with open(cfg_path, "r", encoding="utf-8") as f:
                    self.disabled_tools = set(json.load(f).get("disabled_tools", []))
        except Exception:
            pass
        
        # Initialize controllers
        self.mouse = MouseController(freeze_controller)
        self.keyboard = KeyboardController(freeze_controller)
        self.pc_controller = PCController(
            self.mouse,
            self.keyboard,
            self._run_command_handler,
            self._launch_app_handler
        )
        self.skill_manager = SkillManager(self)
        
        self._register_default_tools()
        self.skill_manager.load_all_custom_skills()
        try:
            from core.brain_db import brain_db
            brain_db.sync_skills_to_registry(self)
        except Exception as e:
            print(f"[ToolRegistry] BrainDB skill sync skipped: {e}")
        # Re-assert native upgraded handlers so legacy BrainDB skill snapshots never overwrite them
        self.register("ffmpeg_studio_tool", self._ffmpeg_studio_tool_handler)
        self.register("ltx_desktop_tool", self._ltx_desktop_tool_handler)
        self.register("creative_app_control", self._creative_app_control_handler)
        self.register("comfyui_architect", self._comfyui_architect_handler)

    def _register_default_tools(self):
        # 1. Universal Master Tool
        self.register("control_pc", self._control_pc_handler)

        # 2. Programmatic Accessibility & DOM Control (Zero Mouse)
        self.register("invoke_element", self._invoke_element_handler)
        self.register("read_page_source", self._read_page_source_handler)
        self.register("inspect_ui", self._read_page_source_handler)
        self.register("set_element_value", self._set_element_value_handler)

        # 3. Screen Calibration
        self.register("calibrate_screen", self._calibrate_screen_handler)

        # 4. Window & Clipboard Management
        self.register("manage_window", self._manage_window_handler)
        self.register("manage_clipboard", self._manage_clipboard_handler)

        # 5. Direct Execution, Workspace Code & Web Intelligence Tools
        self.register("run_command", self._run_command_handler)
        self.register("launch_app", self._launch_app_handler)
        self.register("read_file", self._read_file_handler)
        self.register("search_files", self._search_files_handler)
        self.register("list_dir", self._list_dir_handler)
        self.register("write_file", self._write_file_handler)
        self.register("replace_file_content", self._replace_file_content_handler)
        self.register("patch_file", self._replace_file_content_handler)
        self.register("edit_file", self._replace_file_content_handler)
        self.register("web_search", self._web_search_handler)
        self.register("fetch_web_page", self._fetch_web_page_handler)

        # 6. Interactive GUI & Hardware Simulation Tools
        self.register("click", self._click_handler)
        self.register("drag_and_drop", self._drag_and_drop_handler)
        self.register("drag", self._drag_and_drop_handler)
        self.register("scroll", self._scroll_handler)
        self.register("select_file_in_dialog", self._select_file_in_dialog_handler)
        self.register("gui_batch", self._gui_batch_handler)
        self.register("move_mouse", self._move_mouse_handler)
        self.register("type_text", self._type_text_handler)
        self.register("hotkey", self._hotkey_handler)
        self.register("take_screenshot", self._take_screenshot_handler)
        self.register("wait", self._wait_handler)

        # 7. Security & Credentials (Zero-Retention Protocol)
        self.credential_callback: Optional[Callable[..., Any]] = None
        self.register("request_credential", self._request_credential_handler)

        # 8. Self-Evolving Skill Engine
        self.register("create_skill", self._create_skill_handler)
        self.register("list_skills", self._list_skills_handler)

        # 9. Context Compaction, Mission Planning & RAM Management
        self.register("compact_context", self._compact_context_handler)
        self.register("create_plan", self._create_plan_handler)
        self.register("project_plan", self._project_plan_handler)
        self.register("mission_plan", self._project_plan_handler)

        # 10. Local AI Generation Integrations (ComfyUI)
        self.register("comfyui", self._comfyui_handler)
        self.register("comfyui_control", self._comfyui_handler)
        self.register("comfyui_studio_run", self._comfyui_studio_run_handler)
        self.register("comfyui_server_control", self._comfyui_server_control_handler)

        # 11. Outbound WhatsApp Notification & File Delivery Tools
        self.whatsapp_manager: Any = None
        self.register("whatsapp_notify", self._whatsapp_notify_handler)
        self.register("send_whatsapp", self._whatsapp_notify_handler)
        self.register("whatsapp_send", self._whatsapp_notify_handler)
        self.register("send_whatsapp_file", self._whatsapp_notify_handler)

        # 12. Visual Image Inspection (feeds local workspace/output images into multimodal LLM vision)
        self.register("inspect_image", self._inspect_image_handler)
        self.register("view_image", self._inspect_image_handler)

        # 13. On-Demand BrainDB Knowledge & Error Recovery Retrieval
        self.register("search_brain", self._search_brain_handler)

        # 14. Self-Knowledge & Live Self-Configuration Control
        self.register("taligent_self_control", self._taligent_self_control_handler)

        # 15. Live MCP Client Runtime & Voice Studio TTS / Cloning
        self.register("mcp_call", self._mcp_call_handler)
        self.register("tts_studio_tool", self._tts_studio_tool_handler)

        # 16. Upgraded Native Media Studio, LTXDesktop Bridge & Creative App Control (Zero-Mouse)
        self.register("ffmpeg_studio_tool", self._ffmpeg_studio_tool_handler)
        self.register("ltx_desktop_tool", self._ltx_desktop_tool_handler)
        self.register("creative_app_control", self._creative_app_control_handler)
        self.register("comfyui_architect", self._comfyui_architect_handler)

    def register(self, name: str, func: Callable):
        self.tools[name] = func
        logger.info(f"Registered tool: {name}")

    async def execute(self, tool_call: Any) -> Dict[str, Any]:
        name = tool_call.name
        args = tool_call.args if isinstance(tool_call.args, dict) else {}

        # Dispatch dynamically loaded MCP tools (prefixed mcp__<server>__<tool> or unambiguous bare MCP tool names)
        if name not in self.tools:
            try:
                from core.mcp_client import mcp_client_manager
                if mcp_client_manager.has_tool(name):
                    if name in getattr(self, "disabled_tools", set()):
                        return {"ok": False, "error": f"الأداة '{name}' معطلة حالياً من قبل المستخدم في إعدادات الأدوات.", "duration_ms": 0.0}
                    if self.freeze.is_frozen:
                        return {"ok": False, "error": "Agent is frozen by user", "duration_ms": 0.0}
                    mcp_res = await asyncio.to_thread(mcp_client_manager.call_prefixed_tool, name, args)
                    if isinstance(mcp_res, dict):
                        return {"ok": True, **mcp_res, "duration_ms": 0.0}
            except Exception as exc:
                logger.error(f"MCP tool execution error for {name}: {exc}")
                return {"ok": False, "error": str(exc), "duration_ms": 0.0}

        if name not in self.tools:
            import difflib as _difflib
            close = _difflib.get_close_matches(name, list(self.tools.keys()), n=1, cutoff=0.72)
            if close:
                logger.info(f"ToolRegistry: Auto-corrected misspelled tool '{name}' -> '{close[0]}'")
                name = close[0]
            else:
                return {"ok": False, "error": f"Tool '{name}' not registered", "duration_ms": 0.0}
        if name in getattr(self, "disabled_tools", set()):
            return {"ok": False, "error": f"الأداة '{name}' معطلة حالياً من قبل المستخدم في إعدادات الأدوات.", "duration_ms": 0.0}
        if self.freeze.is_frozen:
            return {"ok": False, "error": "Agent is frozen by user", "duration_ms": 0.0}
        
        try:
            if name in ("inspect_workspace_summary", "verify_project_health"):
                from core.capabilities import capabilities as _caps
                ws_root = getattr(_caps, "workspace_root", None)
                if ws_root:
                    args = dict(args)
                    raw_p = str(args.get("path") or "").strip()
                    if not raw_p or raw_p in (".", "./", ".\\"):
                        args["path"] = ws_root
                    elif not os.path.isabs(raw_p):
                        args["path"] = os.path.normpath(os.path.join(ws_root, raw_p))
            func = self.tools[name]
            if inspect.iscoroutinefunction(func):
                res = await func(**args)
            else:
                res = await asyncio.to_thread(func, **args)
                if asyncio.iscoroutine(res):
                    res = await res
            if isinstance(res, dict):
                merged = {"ok": True, **res, "duration_ms": 0.0}
                if merged.get("ok") and not merged.get("output"):
                    import json as _json
                    extra = {k: v for k, v in merged.items() if k not in ("ok", "duration_ms", "exit_code", "error")}
                    if extra:
                        merged["output"] = _json.dumps(extra, ensure_ascii=False)
                return merged
            return {"ok": True, "output": res, "duration_ms": 0.0}
        except Exception as e:
            logger.error(f"Error executing {name}: {e}")
            return {"ok": False, "error": str(e), "duration_ms": 0.0}

    # -------------------------------------------------------------
    # Tool Handlers
    # -------------------------------------------------------------
    async def _control_pc_handler(self, action: str = "", **kwargs) -> Dict[str, Any]:
        """Unified Master PC Control Interface."""
        from core.capabilities import capabilities
        # Handle cases where LLM puts action parameters at top-level or inside kwargs
        act = str(action or kwargs.get("sub_action") or kwargs.get("name") or "").strip().lower()
        if act in ("screenshot", "take_screenshot", "capture_screen") and not capabilities.vision_enabled:
            return {
                "ok": False,
                "error": "التقاط الشاشة معطل حالياً (/vision-disable). لا تقم بالتقاط لقطات شاشة."
            }
        if act in ("click", "double_click", "right_click", "move_cursor", "move_mouse", "drag", "scroll") and not capabilities.mouse_enabled:
            if not (kwargs.get("element_id") or kwargs.get("id")):
                return {
                    "ok": False,
                    "error": "التحكم بالماوس معطل حالياً (/mouse-disable). استخدم الأوامر البرمجية (run_command) أو أدوات الملفات بدلاً من ذلك."
                }
        return await self.pc_controller.execute_action(act, **kwargs)

    async def _invoke_element_handler(self, element_id: Any = None, **kwargs) -> Dict[str, Any]:
        """Programmatically invoke a button, link, or menu item without mouse movement (off event loop)."""
        ident = element_id or kwargs.get("id") or kwargs.get("name") or kwargs.get("target")
        if not ident:
            return {"ok": False, "error": "Missing 'element_id' parameter."}
        return await asyncio.to_thread(ui_automation_manager.invoke_element, ident)

    async def _read_page_source_handler(self, max_elements: int = 50, title: str = "", search: str = "", **kwargs) -> Dict[str, Any]:
        """Read and inspect the active window's UI accessibility tree and controls (off event loop)."""
        win_filter = title or kwargs.get("window") or kwargs.get("target") or None
        srch = str(search or kwargs.get("filter") or "").strip()
        summary = await asyncio.to_thread(
            ui_automation_manager.format_ui_summary,
            int(max_elements or 50),
            str(win_filter).strip() if win_filter else None,
            srch,
        )
        return {"ok": True, "output": summary}

    async def _set_element_value_handler(self, element_id: Any = None, value: str = "", **kwargs) -> Dict[str, Any]:
        """Programmatically set text value into an input field without typing (off event loop)."""
        ident = element_id or kwargs.get("id") or kwargs.get("name") or kwargs.get("target")
        val = value or kwargs.get("text") or ""
        if not ident:
            return {"ok": False, "error": "Missing 'element_id' parameter."}
        return await asyncio.to_thread(ui_automation_manager.set_element_value, ident, str(val))

    async def _calibrate_screen_handler(self, **kwargs) -> Dict[str, Any]:
        """Launch the interactive screen and mouse calibration wizard."""
        cb = getattr(calibration_manager, "calibration_callback", None)
        if cb:
            res = cb()
            return {"ok": True, "output": "Calibration wizard launched on screen.", "result": res}
        return {
            "ok": True,
            "output": f"Screen metrics: {calibration_manager.screen_width}x{calibration_manager.screen_height}, DPI: {calibration_manager.dpi_scale:.2f}, Calibrated: {calibration_manager.is_calibrated}"
        }

    async def _manage_window_handler(self, title: str = "", command: str = "focus", **kwargs) -> Dict[str, Any]:
        """Manage application windows (focus, maximize, minimize, restore, close, list) off event loop."""
        tgt = title or kwargs.get("window") or kwargs.get("hwnd")
        cmd = command or kwargs.get("action") or "focus"
        if str(cmd).lower() in ("list", "list_windows"):
            wins = await asyncio.to_thread(WindowManager.list_open_windows)
            win_summaries = [
                f"- [HWND: {w['hwnd']}] \"{w['title']}\" (mon={w.get('monitor', 1)}, bounds={w.get('bbox')})"
                for w in wins[:20]
            ]
            return {"ok": True, "output": "Open Windows:\n" + "\n".join(win_summaries)}
        return await asyncio.to_thread(WindowManager.manage_window, tgt, str(cmd))

    async def _manage_clipboard_handler(self, action: str = "read", text: str = "", **kwargs) -> Dict[str, Any]:
        """Read or write text to the Windows system clipboard."""
        act = str(action or "read").lower()
        if act in ("read", "get"):
            t = ClipboardManager.get_text()
            return {"ok": True, "output": f"Clipboard content: \"{t}\"", "text": t}
        else:
            txt = text or kwargs.get("value") or ""
            ok = ClipboardManager.set_text(str(txt))
            return {"ok": ok, "output": "Clipboard updated successfully." if ok else "Failed to update clipboard."}

    async def _move_mouse_handler(self, x: Any = None, y: Any = None, duration: float = 0.25, **kwargs):
        from core.capabilities import capabilities
        if not capabilities.mouse_enabled:
            return {"ok": False, "error": "التحكم بالماوس معطل حالياً (/mouse-disable)."}
        if x is None or y is None:
            for coord_key in ("coordinates", "point", "pos", "position", "coords", "coord", "xy"):
                if coord_key in kwargs:
                    val = kwargs[coord_key]
                    if isinstance(val, (list, tuple)) and len(val) >= 2:
                        x, y = int(val[0]), int(val[1])
                        break
                    elif isinstance(val, dict) and "x" in val and "y" in val:
                        x, y = int(val["x"]), int(val["y"])
                        break
        if x is None or y is None:
            return {"output": "Skipped: missing coordinates"}
        await self.mouse.move_to(int(x), int(y), float(duration))
        return {"output": f"Moved mouse to ({x}, {y})"}

    async def _click_handler(self, x: Any = None, y: Any = None, button: str = "left", element_id: Any = None, target: str = "", window_title: str = "", physical: bool = False, **kwargs):
        # 0. Parse alternative coordinate parameters from kwargs
        if x is None or y is None:
            for coord_key in ("coordinates", "point", "pos", "position", "coords", "coord", "xy"):
                if coord_key in kwargs:
                    val = kwargs[coord_key]
                    if isinstance(val, (list, tuple)) and len(val) >= 2:
                        x, y = int(val[0]), int(val[1])
                        break
                    elif isinstance(val, dict) and "x" in val and "y" in val:
                        x, y = int(val["x"]), int(val["y"])
                        break

        btn_low = str(button or "left").lower().strip()
        need_physical = bool(physical) or btn_low in ("double", "2", "right", "secondary", "middle", "center")

        # 1. One-shot click by label/name (e.g. target="File", window_title="FilmCraft")
        elem = element_id or kwargs.get("id")
        tgt_label = str(target or kwargs.get("label") or kwargs.get("name") or "").strip()
        if not elem and tgt_label:
            found_el = await asyncio.to_thread(
                ui_automation_manager.find_element_by_name,
                tgt_label,
                str(window_title or "").strip(),
            )
            if found_el:
                elem = found_el.get("id")
                x, y = int(found_el["center"][0]), int(found_el["center"][1])
            else:
                return {"ok": False, "error": f"No UI control matching '{tgt_label}' found (try take_screenshot(window_title=..., annotate=True))."}

        # 2. If element_id is provided: NEVER downgrade double/right/middle click to single InvokePattern!
        if elem:
            if not need_physical:
                res = await asyncio.to_thread(ui_automation_manager.invoke_element, elem)
                if res.get("ok"):
                    return res
                if "fallback_center" in res:
                    x, y = res["fallback_center"]
            else:
                center_info = await asyncio.to_thread(ui_automation_manager.get_element_center, elem)
                if not center_info:
                    return {"ok": False, "error": f"Element '{elem}' not found for physical {btn_low} click."}
                x, y, _el_name = center_info

        from core.capabilities import capabilities
        if not capabilities.mouse_enabled:
            return {"ok": False, "error": "التحكم بالماوس معطل حالياً (/mouse-disable)."}

        if x is None or y is None:
            pos = self.mouse.position
            x, y = pos[0], pos[1]
        await self.mouse.click(int(x), int(y), btn_low)
        return {"ok": True, "output": f"Clicked {btn_low} at ({x}, {y})"}

    async def _drag_and_drop_handler(
        self,
        from_element: Any = None,
        to_element: Any = None,
        x1: Any = None,
        y1: Any = None,
        x2: Any = None,
        y2: Any = None,
        duration: float = 0.18,
        **kwargs,
    ) -> Dict[str, Any]:
        """Drag smoothly between elements or multi-monitor coordinates via Win32 SendInput."""
        from core.capabilities import capabilities
        if not capabilities.mouse_enabled:
            return {"ok": False, "error": "التحكم بالماوس معطل حالياً (/mouse-disable)."}
        if from_element and (x1 is None or y1 is None):
            c1 = await asyncio.to_thread(ui_automation_manager.get_element_center, from_element)
            if not c1:
                return {"ok": False, "error": f"Source element '{from_element}' not found for drag_and_drop."}
            x1, y1, _ = c1
        if to_element and (x2 is None or y2 is None):
            c2 = await asyncio.to_thread(ui_automation_manager.get_element_center, to_element)
            if not c2:
                return {"ok": False, "error": f"Target element '{to_element}' not found for drag_and_drop."}
            x2, y2, _ = c2
        if any(v is None for v in (x1, y1, x2, y2)):
            return {"ok": False, "error": "Provide (from_element/x1,y1) and (to_element/x2,y2) for drag_and_drop."}
        await self.mouse.drag(int(x1), int(y1), int(x2), int(y2), duration=float(duration or 0.18))
        return {"ok": True, "output": f"Dragged from ({x1}, {y1}) to ({x2}, {y2})."}

    async def _scroll_handler(
        self,
        dy: int = 0,
        x: Any = None,
        y: Any = None,
        element_id: Any = None,
        **kwargs,
    ) -> Dict[str, Any]:
        """Scroll mouse wheel (optionally hovering over element_id or coordinates first)."""
        from core.capabilities import capabilities
        if not capabilities.mouse_enabled:
            return {"ok": False, "error": "التحكم بالماوس معطل حالياً (/mouse-disable)."}
        if element_id and (x is None or y is None):
            c = await asyncio.to_thread(ui_automation_manager.get_element_center, element_id)
            if c:
                x, y, _ = c
        if x is not None and y is not None:
            await self.mouse.move_to(int(x), int(y), duration=0.03)
        delta = int(dy or kwargs.get("clicks") or kwargs.get("delta") or 0)
        await self.mouse.scroll(delta)
        return {"ok": True, "output": f"Scrolled by {delta}" + (f" at ({x}, {y})" if (x is not None and y is not None) else "")}

    async def _select_file_in_dialog_handler(
        self,
        file_path: str = "",
        dialog_title: str = "Open",
        timeout_sec: float = 4.0,
        **kwargs,
    ) -> Dict[str, Any]:
        """Enter a normalized Windows file path into an Open/Save dialog and confirm it reliably."""
        fp = str(file_path or kwargs.get("path") or "").strip()
        if not fp:
            return {"ok": False, "error": "Missing 'file_path' for select_file_in_dialog."}
        return await asyncio.to_thread(
            ui_automation_manager.select_file_in_dialog,
            fp,
            str(dialog_title or "Open"),
            float(timeout_sec or 4.0),
        )

    async def _gui_batch_handler(
        self,
        steps: Optional[List[Dict[str, Any]]] = None,
        window_title: str = "",
        read_ui_after: bool = False,
        **kwargs,
    ) -> Dict[str, Any]:
        """Execute multiple fast UI steps in ONE tool turn, checking cancel/steering before EVERY step."""
        import core.bus as _cb_gb
        if not isinstance(steps, list) or not steps:
            return {"ok": False, "error": "Provide a non-empty 'steps' list for gui_batch."}
        logs: List[str] = []
        if window_title:
            await self._manage_window_handler(title=window_title, command="focus")
            logs.append(f"focus('{window_title}') -> OK")

        for idx, st in enumerate(steps[:20], 1):
            if getattr(_cb_gb, "comfy_cancel_requested", False):
                return {"ok": False, "cancelled": True, "output": "\n".join(logs) + f"\n[Step {idx}: cancelled by user]"}
            if getattr(_cb_gb, "comfy_steer_requested", False):
                s_txt = str(getattr(_cb_gb, "comfy_steer_message", "") or "").strip()
                _cb_gb.comfy_steer_requested = False
                return {
                    "ok": False,
                    "steered": True,
                    "output": "\n".join(logs) + f"\n[LIVE USER STEERING INTERRUPT at batch step {idx}: \"{s_txt}\"]",
                    "error": f"Interrupted by live user steering: {s_txt}",
                }
            if not isinstance(st, dict):
                continue
            act = str(st.get("action") or "").strip().lower()
            try:
                if act == "focus":
                    res = await self._manage_window_handler(title=str(st.get("title") or ""), command="focus")
                elif act == "click":
                    res = await self._click_handler(
                        x=st.get("x"), y=st.get("y"),
                        button=str(st.get("button") or "left"),
                        element_id=st.get("element_id"),
                        physical=bool(st.get("physical", False)),
                    )
                elif act in ("double_click", "right_click"):
                    btn = "double" if act == "double_click" else "right"
                    res = await self._click_handler(
                        x=st.get("x"), y=st.get("y"),
                        button=btn, element_id=st.get("element_id"), physical=True,
                    )
                elif act in ("drag", "drag_and_drop"):
                    res = await self._drag_and_drop_handler(
                        from_element=st.get("from_element"), to_element=st.get("to_element"),
                        x1=st.get("x1"), y1=st.get("y1"), x2=st.get("x2"), y2=st.get("y2"),
                        duration=float(st.get("duration") or 0.18),
                    )
                elif act == "scroll":
                    res = await self._scroll_handler(
                        dy=int(st.get("dy") or 0), x=st.get("x"), y=st.get("y"), element_id=st.get("element_id"),
                    )
                elif act == "set_value":
                    res = await self._set_element_value_handler(element_id=st.get("element_id"), value=str(st.get("value") or ""))
                elif act == "select_file":
                    res = await self._select_file_in_dialog_handler(
                        file_path=str(st.get("file_path") or st.get("path") or ""),
                        dialog_title=str(st.get("dialog_title") or "Open"),
                    )
                elif act == "paste":
                    txt = str(st.get("text") or st.get("value") or "")
                    await asyncio.to_thread(ClipboardManager.set_text, txt)
                    await self.keyboard.press_hotkey(["ctrl", "v"])
                    res = {"ok": True, "output": f"Pasted {len(txt)} chars"}
                elif act == "type":
                    res = await self._type_text_handler(text=str(st.get("text") or ""))
                elif act == "hotkey":
                    res = await self._hotkey_handler(keys=st.get("keys"))
                elif act == "wait":
                    res = await self._wait_handler(seconds=float(st.get("seconds") or 0.3))
                    if res.get("steered") or res.get("cancelled"):
                        return res
                elif act == "read_ui":
                    res = await self._read_page_source_handler(
                        max_elements=int(st.get("max_elements") or 40),
                        title=str(st.get("title") or window_title or ""),
                        search=str(st.get("search") or ""),
                    )
                else:
                    res = {"ok": False, "error": f"Unknown gui_batch action '{act}'"}
            except Exception as exc:
                res = {"ok": False, "error": str(exc)}

            ok_s = bool(res.get("ok", True))
            msg_s = str(res.get("output") or res.get("error") or ("OK" if ok_s else "FAILED"))[:300]
            logs.append(f"[{idx}] {act}: {'OK' if ok_s else 'FAIL'} — {msg_s}")
            if not ok_s and not st.get("continue_on_error"):
                return {"ok": False, "output": "\n".join(logs), "error": msg_s}

        if read_ui_after:
            ui_res = await self._read_page_source_handler(max_elements=45, title=window_title or "")
            logs.append("\n" + str(ui_res.get("output") or ""))
        return {"ok": True, "output": "\n".join(logs)}

    async def _type_text_handler(self, text: str = "", **kwargs):
        if not text:
            return {"output": "Skipped: empty text"}
        await self.keyboard.type_text(str(text))
        return {"output": f"Typed: {text}"}

    async def _hotkey_handler(self, keys: Any = None, **kwargs):
        if not keys:
            return {"output": "Skipped: no keys"}
        if isinstance(keys, str):
            keys = [k.strip() for k in keys.split("+") if k.strip()]
        await self.keyboard.press_hotkey(list(keys))
        return {"output": f"Pressed hotkey: {'+'.join(keys)}"}

    async def _take_screenshot_handler(self, window_title: str = "", monitor: int = 0, annotate: bool = True, **kwargs) -> Dict[str, Any]:
        """Capture an exact window (Monitor 1 or Monitor 2) or monitor on demand with optional #id annotations."""
        from core.capabilities import capabilities
        if not capabilities.vision_enabled:
            return {
                "ok": False,
                "error": "التقاط الشاشة معطل (/vision-disable). ركز على العمل البرمجي وقراءة الملفات مباشرة."
            }
        import core.vision as _cv_mod
        vp = getattr(_cv_mod, "vision_provider", None)
        if vp is None or not hasattr(vp, "capture_on_demand"):
            from core.vision import VisionProvider
            vp = VisionProvider(self.config)
        res = await asyncio.to_thread(
            vp.capture_on_demand,
            str(window_title or kwargs.get("title") or "").strip(),
            int(monitor or 0),
            bool(annotate),
        )
        if not res.get("ok"):
            return res
        b64 = res.pop("image_base64", None)
        legend = res.get("elements_legend") or []
        legend_block = ("\nELEMENTS LEGEND:\n" + "\n".join(legend)) if legend else ""
        return {
            "ok": True,
            "_image_base64": b64,
            "origin_x": res.get("origin_x"),
            "origin_y": res.get("origin_y"),
            "width": res.get("width"),
            "height": res.get("height"),
            "monitors": res.get("monitors"),
            "output": (
                f"Captured '{res.get('target')}' ({res.get('width')}x{res.get('height')} at global origin "
                f"({res.get('origin_x')}, {res.get('origin_y')}), {res.get('annotated_elements')} annotated UI elements). "
                f"Monitors: {res.get('monitors')}.\n"
                f"READ EXACT PHYSICAL PIXELS DIRECTLY from the yellow X ruler (top) and cyan Y ruler (left) printed on the image — "
                f"pass those EXACT numbers directly to click(x, y) or click(element_id='#id') with ZERO scaling math!"
                + legend_block
            ),
        }

    async def _read_file_handler(self, path: str = "", max_lines: int = 400, start_line: int = 1, end_line: Optional[int] = None, **kwargs) -> Dict[str, Any]:
        """Read text from a local code/project file safely with line-range pagination."""
        from core.capabilities import capabilities
        filepath = (
            path
            or kwargs.get("path_list")
            or kwargs.get("paths")
            or kwargs.get("files")
            or kwargs.get("file_list")
            or kwargs.get("path_")
            or kwargs.get("path_filter")
            or kwargs.get("file_path")
            or kwargs.get("filepath")
            or kwargs.get("file")
            or kwargs.get("filename")
            or kwargs.get("target")
            or kwargs.get("name")
            or kwargs.get("uri")
            or ""
        )
        if isinstance(filepath, (list, tuple)) and filepath:
            filepath = str(filepath[0])
        elif not isinstance(filepath, str):
            filepath = str(filepath) if filepath else ""
        filepath = filepath.strip()

        # Resilient fallback: If model used custom key (e.g. smali_file, source), detect any string that looks like a path
        if not filepath:
            for k, v in kwargs.items():
                if isinstance(v, str) and ('.' in v or '/' in v or '\\' in v) and k not in ("encoding", "errors"):
                    filepath = v.strip()
                    break

        if not filepath:
            return {"ok": False, "error": "Missing file 'path' parameter."}

        # If relative path and workspace_root is active, resolve relative to workspace_root
        if capabilities.workspace_root and not os.path.isabs(filepath):
            filepath = os.path.join(capabilities.workspace_root, filepath)

        allowed, reason = capabilities.is_path_allowed(filepath, "read")
        if not allowed:
            return {"ok": False, "error": f"Access denied: {reason}"}

        if not os.path.exists(filepath):
            return {"ok": False, "error": f"File does not exist: {filepath}"}

        if os.path.isdir(filepath):
            return {"ok": False, "error": f"Target is a directory, not a file: {filepath}. Use list_dir instead."}

        ext = os.path.splitext(filepath)[1].lower()
        if ext in (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"):
            return await self._inspect_image_handler(path=filepath)

        try:
            if ext in (".docx", ".xlsx", ".pdf", ".zip"):
                lines = await asyncio.to_thread(self._extract_structured_file_lines, filepath, ext)
            else:
                with open(filepath, "r", encoding="utf-8", errors="replace") as f:
                    lines = f.readlines()
            total_lines = len(lines)
            if total_lines == 0:
                return {
                    "ok": True,
                    "output": f"=== File: {filepath} ===\n[تنبيه: هذا الملف فارغ تماماً (0 بايت) ولا يحتوي على أي كود برمجي — File is completely empty (0 bytes). Do NOT call read_file on this file again.]"
                }

            s_line = max(1, int(start_line or kwargs.get("StartLine") or kwargs.get("offset") or 1))
            if s_line > total_lines:
                return {
                    "ok": True,
                    "output": f"=== File: {filepath} ===\n[Requested start_line={s_line} is beyond end of file ({total_lines} lines total).]"
                }
            if end_line is not None or kwargs.get("EndLine") is not None:
                e_line = max(s_line, int(end_line or kwargs.get("EndLine")))
            else:
                e_line = min(total_lines, s_line + max(1, int(max_lines or 400)) - 1)

            s_idx = min(s_line - 1, total_lines)
            e_idx = min(e_line, total_lines)
            selected_lines = lines[s_idx:e_idx]

            # Respect generous character budget (~14000 chars) while reporting exact line range read
            acc_lines = []
            acc_chars = 0
            for ln in selected_lines:
                if acc_lines and acc_chars + len(ln) > 14000:
                    break
                acc_lines.append(ln)
                acc_chars += len(ln)

            actual_end = s_idx + len(acc_lines)
            content = "".join(acc_lines)
            if not content.strip() and total_lines > 0 and s_idx == 0:
                return {
                    "ok": True,
                    "output": f"=== File: {filepath} ===\n[تنبيه: هذا الملف فارغ تماماً — File is empty. Do NOT call read_file on this file again.]"
                }
            note = (
                f"\n[Showing lines {s_idx + 1}-{actual_end} of {total_lines}. Use start_line={actual_end + 1} to read further.]"
                if actual_end < total_lines
                else f"\n[End of file: lines {s_idx + 1}-{actual_end} of {total_lines}]"
            )
            return {"ok": True, "output": f"=== File: {filepath} (lines {s_idx + 1}-{actual_end} of {total_lines}) ===\n{content}{note}"}
        except ValueError as ve:
            return {"ok": False, "error": str(ve)}
        except Exception as e:
            return {"ok": False, "error": f"Failed to read file: {e}"}

    @staticmethod
    def _extract_structured_file_lines(filepath: str, ext: str) -> List[str]:
        """Extract readable text lines from .docx, .xlsx, .pdf, or .zip archives."""
        import zipfile
        import xml.etree.ElementTree as ET

        def _local(tag: str) -> str:
            return tag.split("}", 1)[-1] if "}" in tag else tag

        if ext == ".docx":
            with zipfile.ZipFile(filepath, "r") as zf:
                if "word/document.xml" not in zf.namelist():
                    raise ValueError(f"Invalid .docx file (missing word/document.xml): {filepath}")
                root = ET.fromstring(zf.read("word/document.xml"))

            def _para_text(p_elem: ET.Element) -> str:
                parts: List[str] = []
                for el in p_elem.iter():
                    ln = _local(el.tag)
                    if ln == "t" and el.text:
                        parts.append(el.text)
                    elif ln == "tab":
                        parts.append("\t")
                    elif ln == "br":
                        parts.append(" ")
                return "".join(parts).strip()

            out_lines: List[str] = []
            body = next((el for el in root.iter() if _local(el.tag) == "body"), None)
            if body is not None:
                for child in body:
                    ln = _local(child.tag)
                    if ln == "p":
                        txt = _para_text(child)
                        if txt:
                            out_lines.append(txt + "\n")
                    elif ln == "tbl":
                        for tr in child:
                            if _local(tr.tag) != "tr":
                                continue
                            cells: List[str] = []
                            for tc in tr:
                                if _local(tc.tag) != "tc":
                                    continue
                                c_txt = " ".join(t for p in tc if _local(p.tag) == "p" for t in [_para_text(p)] if t)
                                cells.append(c_txt)
                            row_line = " | ".join(cells).strip(" |")
                            if row_line:
                                out_lines.append(row_line + "\n")
            if not out_lines:
                for el in root.iter():
                    if _local(el.tag) == "p":
                        txt = _para_text(el)
                        if txt:
                            out_lines.append(txt + "\n")
            return out_lines if out_lines else ["[Document contains no extractable text]\n"]

        if ext == ".xlsx":
            with zipfile.ZipFile(filepath, "r") as zf:
                names = zf.namelist()
                shared_strings: List[str] = []
                if "xl/sharedStrings.xml" in names:
                    ss_root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
                    for si in ss_root:
                        if _local(si.tag) == "si":
                            s_val = "".join(el.text or "" for el in si.iter() if _local(el.tag) == "t")
                            shared_strings.append(s_val)
                sheets = sorted(n for n in names if n.startswith("xl/worksheets/sheet") and n.endswith(".xml"))
                if not sheets:
                    raise ValueError(f"Invalid .xlsx file (no worksheets found): {filepath}")
                out_lines = []
                for sname in sheets:
                    out_lines.append(f"=== {os.path.basename(sname)} ===\n")
                    s_root = ET.fromstring(zf.read(sname))
                    for row in s_root.iter():
                        if _local(row.tag) != "row":
                            continue
                        vals: List[str] = []
                        for c in row:
                            if _local(c.tag) != "c":
                                continue
                            ctype = c.attrib.get("t", "")
                            v_elem = next((ch for ch in c if _local(ch.tag) == "v"), None)
                            is_elem = next((ch for ch in c if _local(ch.tag) == "is"), None)
                            val = ""
                            if ctype == "s" and v_elem is not None and v_elem.text and v_elem.text.isdigit():
                                idx = int(v_elem.text)
                                val = shared_strings[idx] if 0 <= idx < len(shared_strings) else v_elem.text
                            elif is_elem is not None:
                                val = "".join(t.text or "" for t in is_elem.iter() if _local(t.tag) == "t")
                            elif v_elem is not None and v_elem.text is not None:
                                val = v_elem.text
                            vals.append(val)
                        line = " | ".join(vals).strip()
                        if line:
                            out_lines.append(line + "\n")
                return out_lines if out_lines else ["[Workbook contains no extractable cells]\n"]

        if ext == ".zip":
            with zipfile.ZipFile(filepath, "r") as zf:
                infos = zf.infolist()
                lines = [f"[ZIP Archive: {len(infos)} entries]\n"]
                for info in infos[:200]:
                    kind = "[DIR]" if info.is_dir() else f"{info.file_size} bytes"
                    lines.append(f"  {info.filename} ({kind})\n")
                if len(infos) > 200:
                    lines.append(f"  ... (+{len(infos) - 200} more entries)\n")
                return lines

        if ext == ".pdf":
            pages_lines: List[str] = []
            extracted_any = False
            try:
                import pypdf
                reader = pypdf.PdfReader(filepath)
                extracted_any = True
                for i, page in enumerate(reader.pages, 1):
                    txt = (page.extract_text() or "").strip()
                    if txt:
                        pages_lines.append(f"--- Page {i} ---\n")
                        pages_lines.extend(ln + "\n" for ln in txt.splitlines())
            except ImportError:
                try:
                    import PyPDF2
                    reader = PyPDF2.PdfReader(filepath)
                    extracted_any = True
                    for i, page in enumerate(reader.pages, 1):
                        txt = (page.extract_text() or "").strip()
                        if txt:
                            pages_lines.append(f"--- Page {i} ---\n")
                            pages_lines.extend(ln + "\n" for ln in txt.splitlines())
                except ImportError:
                    try:
                        import fitz
                        doc = fitz.open(filepath)
                        extracted_any = True
                        for i, page in enumerate(doc, 1):
                            txt = (page.get_text() or "").strip()
                            if txt:
                                pages_lines.append(f"--- Page {i} ---\n")
                                pages_lines.extend(ln + "\n" for ln in txt.splitlines())
                    except ImportError:
                        try:
                            import pdfplumber
                            with pdfplumber.open(filepath) as pdf:
                                extracted_any = True
                                for i, page in enumerate(pdf.pages, 1):
                                    txt = (page.extract_text() or "").strip()
                                    if txt:
                                        pages_lines.append(f"--- Page {i} ---\n")
                                        pages_lines.extend(ln + "\n" for ln in txt.splitlines())
                        except ImportError:
                            raise ValueError(
                                "ملف PDF يتطلب مكتبة استخراج نصوص PDF (مثل pypdf أو pymupdf). "
                                "قم بتثبيتها عبر run_command باستخدام: python -m pip install pypdf"
                            )
            if extracted_any and not pages_lines:
                return ["[PDF contains no selectable text — likely a scanned/image-only PDF]\n"]
            return pages_lines

        return []

    async def _inspect_image_handler(self, path: str = "", **kwargs) -> Dict[str, Any]:
        """Load a local workspace/output image into multimodal vision so the assistant can inspect its real appearance."""
        import base64 as _b64
        import io as _io
        from core.capabilities import capabilities

        filepath = str(
            path
            or kwargs.get("image_path")
            or kwargs.get("file_path")
            or kwargs.get("file")
            or kwargs.get("filepath")
            or ""
        ).strip()
        if not filepath:
            return {"ok": False, "error": "Missing image 'path' parameter for inspect_image."}

        if capabilities.workspace_root and not os.path.isabs(filepath):
            cand1 = os.path.join(capabilities.workspace_root, filepath)
            cand2 = os.path.join(capabilities.workspace_root, "outputs", os.path.basename(filepath))
            filepath = cand1 if os.path.exists(cand1) else (cand2 if os.path.exists(cand2) else cand1)

        allowed, reason = capabilities.is_path_allowed(filepath, "read")
        if not allowed:
            return {"ok": False, "error": f"Access denied: {reason}"}

        if not os.path.isfile(filepath):
            return {"ok": False, "error": f"Image file does not exist: {filepath}"}

        dims_str = "unknown size"
        b64_str = ""
        try:
            from PIL import Image
            with Image.open(filepath) as im:
                orig_w, orig_h = im.size
                dims_str = f"{orig_w}x{orig_h}"
                rgb = im.convert("RGB")
                rgb.thumbnail((1536, 1536))
                buf = _io.BytesIO()
                rgb.save(buf, format="JPEG", quality=92)
                b64_str = _b64.b64encode(buf.getvalue()).decode("ascii")
        except Exception:
            try:
                with open(filepath, "rb") as f:
                    b64_str = _b64.b64encode(f.read()).decode("ascii")
            except Exception as e:
                return {"ok": False, "error": f"Failed to load image '{filepath}': {e}"}

        return {
            "ok": True,
            "output": (
                f"Image '{os.path.basename(filepath)}' ({dims_str}) has been loaded into your visual input for the next step. "
                f"Inspect the actual contents of the image carefully (scanned document/text, UI screenshot, diagram, or photo) and respond accurately based on what is truly visible."
            ),
            "_image_base64": b64_str,
        }

    async def _search_files_handler(self, pattern: str = "", path: str = "", file_pattern: str = "", max_results: int = 35, **kwargs) -> Dict[str, Any]:
        """Fast recursive text/regex search across project workspace files."""
        from core.capabilities import capabilities
        query = str(pattern or kwargs.get("query") or kwargs.get("text") or kwargs.get("string") or kwargs.get("search") or "").strip()
        if not query:
            return {"ok": False, "error": "Missing search 'pattern' parameter."}

        raw_p = (
            path
            or kwargs.get("path_prefix")
            or kwargs.get("prefix")
            or kwargs.get("directory")
            or kwargs.get("dir_path")
            or kwargs.get("path_list")
            or kwargs.get("paths")
            or kwargs.get("dir")
            or kwargs.get("folder")
            or kwargs.get("path_")
            or ""
        )
        if isinstance(raw_p, (list, tuple)) and raw_p:
            raw_p = raw_p[0]
        target_dir = str(raw_p or "").strip()

        file_pat = (
            file_pattern
            or kwargs.get("extensions")
            or kwargs.get("extension")
            or kwargs.get("filter")
            or kwargs.get("path_filter")
            or kwargs.get("file_filter")
            or ""
        )
        if isinstance(file_pat, (list, tuple)) and file_pat:
            file_pat = file_pat[0]
        file_pattern = str(file_pat or "").strip()
        if file_pattern:
            file_pattern = file_pattern.lstrip("*").strip()

        if not target_dir and capabilities.workspace_root:
            target_dir = capabilities.workspace_root
        elif not target_dir:
            target_dir = os.getcwd()

        if capabilities.workspace_root and not os.path.isabs(target_dir):
            target_dir = os.path.join(capabilities.workspace_root, target_dir)

        if not os.path.exists(target_dir):
            parent_dir = os.path.dirname(target_dir)
            if parent_dir and os.path.exists(parent_dir):
                target_dir = parent_dir
            else:
                return {"ok": False, "error": f"Search directory does not exist: {target_dir}"}

        # Run file search in a worker thread to ensure the asyncio loop and UI NEVER freeze
        import asyncio
        return await asyncio.to_thread(self._sync_search_files, query, target_dir, file_pattern, max_results)

    def _sync_search_files(self, query: str, target_dir: str, file_pattern: str, max_results: Any) -> Dict[str, Any]:
        """Synchronous worker for file searching with regex sanitation and 15s deadline."""
        import re
        import time

        # Sanitize query: collapse catastrophic repeating wildcards (e.g. .*.*.*)
        clean_query = re.sub(r'(\.\*)+', '.*', query)
        try:
            regex = re.compile(clean_query, re.IGNORECASE)
        except Exception:
            regex = re.compile(re.escape(query), re.IGNORECASE)

        ignore_dirs = {
            ".git", ".taligent", "__pycache__", ".venv", "venv", "node_modules",
            ".idea", ".vscode", "build", "dist", ".gradle", "bin", "obj", "$extractDir",
            ".pytest_cache", "site-packages"
        }
        max_matches = max(1, min(int(max_results or 35), 100))
        results = []
        deadline = time.time() + 15.0  # Max 15 seconds search budget
        timed_out = False

        if os.path.isfile(target_dir):
            fname = os.path.basename(target_dir)
            try:
                with open(target_dir, "r", encoding="utf-8", errors="ignore") as f:
                    for l_num, line in enumerate(f, start=1):
                        if regex.search(line):
                            clean_l = line.strip()[:200]
                            results.append(f"{fname}:{l_num}: {clean_l}")
                            if len(results) >= max_matches:
                                break
            except Exception as e:
                return {"ok": False, "error": f"Search failed: {e}"}
            if not results:
                return {"ok": True, "output": f"No matches found for '{query}' in {target_dir}."}
            return {"ok": True, "output": f"Found {len(results)} matches for '{query}':\n" + "\n".join(results)}

        try:
            for root, dirs, files in os.walk(target_dir):
                dirs[:] = [d for d in dirs if d not in ignore_dirs]
                for fname in files:
                    if time.time() > deadline:
                        timed_out = True
                        break

                    if file_pattern:
                        clean_ext = file_pattern.lstrip("*").lower()
                        if not clean_ext.startswith("."):
                            clean_ext = "." + clean_ext
                        if not fname.lower().endswith(clean_ext):
                            continue

                    if fname.endswith((".png", ".jpg", ".jpeg", ".ico", ".exe", ".dll", ".so", ".apk", ".zip", ".tar", ".gz", ".pyc", ".bin", ".whl")):
                        continue

                    fpath = os.path.join(root, fname)
                    rel_path = os.path.relpath(fpath, target_dir)
                    try:
                        with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                            for l_num, line in enumerate(f, start=1):
                                if regex.search(line):
                                    clean_l = line.strip()[:200]
                                    results.append(f"{rel_path}:{l_num}: {clean_l}")
                                    if len(results) >= max_matches:
                                        break
                    except Exception:
                        continue
                    if len(results) >= max_matches:
                        break
                if timed_out or len(results) >= max_matches:
                    break

            if not results:
                suffix = " (search time budget reached)" if timed_out else ""
                return {"ok": True, "output": f"No matches found for '{query}' in {target_dir}{suffix}."}

            out_text = f"Found {len(results)} matches for '{query}':\n" + "\n".join(results)
            if timed_out:
                out_text += f"\n\n[Note: Search truncated at 15s to maintain responsiveness. Narrow the directory scope if you need deeper results.]"

            return {
                "ok": True,
                "output": out_text
            }
        except Exception as e:
            return {"ok": False, "error": f"Search failed: {e}"}

    async def _list_dir_handler(self, path: str = "", max_depth: int = 2, **kwargs) -> Dict[str, Any]:
        """List files and folders in a project directory, omitting noise (.git, __pycache__, node_modules)."""
        from core.capabilities import capabilities
        dirpath = (
            path
            or kwargs.get("path_")
            or kwargs.get("dir")
            or kwargs.get("directory")
            or kwargs.get("dir_path")
            or kwargs.get("folder")
            or kwargs.get("folder_path")
            or kwargs.get("target")
            or kwargs.get("name")
            or ""
        )
        if isinstance(dirpath, (list, tuple)) and dirpath:
            dirpath = str(dirpath[0])
        elif not isinstance(dirpath, str):
            dirpath = str(dirpath) if dirpath else ""
        dirpath = dirpath.strip()

        if not dirpath and capabilities.workspace_root:
            dirpath = capabilities.workspace_root
        elif not dirpath:
            dirpath = os.getcwd()

        if capabilities.workspace_root and not os.path.isabs(dirpath):
            dirpath = os.path.join(capabilities.workspace_root, dirpath)

        allowed, reason = capabilities.is_path_allowed(dirpath, "read")
        if not allowed:
            return {"ok": False, "error": f"Access denied: {reason}"}

        if not os.path.exists(dirpath):
            return {"ok": False, "error": f"Directory does not exist: {dirpath}"}

        ignore_dirs = {".git", ".taligent", "__pycache__", ".venv", "venv", "node_modules", ".pytest_cache", ".idea", ".vscode"}
        lines = [f"Directory listing of: {dirpath}"]
        try:
            base_dir = os.path.abspath(dirpath)
            # Level-by-level (BFS) or top-level priority listing:
            # First, list all direct children of base_dir (Level 0) so the top-level structure is 100% visible:
            root_entries = sorted(os.listdir(base_dir))
            root_dirs = [d for d in root_entries if os.path.isdir(os.path.join(base_dir, d)) and d not in ignore_dirs]
            root_files = [f for f in root_entries if os.path.isfile(os.path.join(base_dir, f)) and not f.endswith((".pyc", ".pyo"))]

            lines.append("📁 ./ (Root folders & files):")
            for d in root_dirs:
                lines.append(f"  📁 {d}/")
            for f in root_files:
                lines.append(f"  📄 {f}")

            # Now, if max_depth >= 1, inspect subfolders, capping each subfolder
            # so deep or asset-heavy folders never crowd out other directories:
            if int(max_depth) >= 1:
                for sub in root_dirs:
                    sub_path = os.path.join(base_dir, sub)
                    try:
                        sub_entries = sorted(os.listdir(sub_path))
                        sub_dirs = [d for d in sub_entries if os.path.isdir(os.path.join(sub_path, d)) and d not in ignore_dirs]
                        sub_files = [f for f in sub_entries if os.path.isfile(os.path.join(sub_path, f)) and not f.endswith((".pyc", ".pyo"))]

                        lines.append(f"\n  📁 {sub}/ ({len(sub_dirs)} subfolders, {len(sub_files)} files):")
                        for sd in sub_dirs[:15]:
                            lines.append(f"    📁 {sd}/")
                        if len(sub_dirs) > 15:
                            lines.append(f"    ... and {len(sub_dirs) - 15} more subfolders")

                        for sf in sub_files[:15]:
                            lines.append(f"    📄 {sf}")
                        if len(sub_files) > 15:
                            lines.append(f"    ... and {len(sub_files) - 15} more files")
                    except Exception:
                        continue
                    if len(lines) > 250:
                        lines.append("... (listing truncated for brevity)")
                        break

            return {"ok": True, "output": "\n".join(lines)}
        except Exception as e:
            return {"ok": False, "error": f"Failed to list directory: {e}"}

    @staticmethod
    def _check_reserved_port_warning(filepath: str, content_text: str) -> str:
        """Warn if a generated server file binds to ports 3000 or 8765 reserved by TaliGent itself."""
        ext_low = os.path.splitext(filepath)[1].lower()
        if ext_low not in (".js", ".mjs", ".cjs", ".ts", ".py", ".env"):
            return ""
        taligent_root = os.path.normcase(os.path.abspath(str(Path(__file__).resolve().parent.parent)))
        target_norm = os.path.normcase(os.path.abspath(filepath))
        if target_norm.startswith(taligent_root + os.sep):
            return ""
        import re as _re_port
        if _re_port.search(r'(?:PORT\s*=\s*(?:process\.env\.PORT\s*\|\|\s*)?|\.listen\s*\(\s*|port\s*:\s*)(3000|8765)\b', content_text or ""):
            return (
                "\n⚠️ PORT CONFLICT WARNING: Ports 3000 and 8765 are reserved by TaliGent itself! "
                "Change your server port (e.g. to 4301 or the port in .taligent/project_spec.md) before launching so it will not fail with EADDRINUSE."
            )
        return ""

    async def _write_file_handler(self, path: str = "", content: str = "", **kwargs) -> Dict[str, Any]:
        """Write or create a text file safely in the project workspace."""
        from core.capabilities import capabilities
        filepath = (
            path
            or kwargs.get("path_")
            or kwargs.get("path_filter")
            or kwargs.get("file_path")
            or kwargs.get("filepath")
            or kwargs.get("file")
            or kwargs.get("filename")
            or kwargs.get("target")
            or kwargs.get("name")
            or kwargs.get("uri")
            or ""
        )
        if isinstance(filepath, (list, tuple)) and filepath:
            filepath = str(filepath[0])
        elif not isinstance(filepath, str):
            filepath = str(filepath) if filepath else ""
        filepath = filepath.strip()

        # Resilient fallback: If model used custom key (e.g. target_file), detect any string that looks like a path
        if not filepath:
            for k, v in kwargs.items():
                if k not in ("content", "text", "code", "body", "data", "encoding") and isinstance(v, str) and ('.' in v or '/' in v or '\\' in v):
                    filepath = v.strip()
                    break

        text_content = (
            content
            or kwargs.get("content_")
            or kwargs.get("text")
            or kwargs.get("code")
            or kwargs.get("body")
            or kwargs.get("data")
            or ""
        )
        if not filepath:
            return {"ok": False, "error": "Missing file 'path' parameter."}

        if capabilities.workspace_root and not os.path.isabs(filepath):
            filepath = os.path.join(capabilities.workspace_root, filepath)

        action_type = "edit" if (filepath and os.path.exists(filepath)) else "write"
        allowed, reason = capabilities.is_path_allowed(filepath, action_type)
        if not allowed:
            return {"ok": False, "error": f"Access denied: {reason}"}

        # Protect valid existing ComfyUI workflow JSONs from accidental {"prompt": "..."} stub overwrites
        if filepath.lower().endswith(".json") and os.path.exists(filepath):
            try:
                from core.background_watcher import is_comfy_api_workflow, is_comfy_ui_workflow
                existing_raw = Path(filepath).read_text(encoding="utf-8-sig", errors="ignore")
                existing_obj = json.loads(existing_raw) if existing_raw.strip() else None
                if existing_obj is not None and (is_comfy_api_workflow(existing_obj) or is_comfy_ui_workflow(existing_obj)):
                    new_obj = None
                    try:
                        new_obj = json.loads(text_content.lstrip("\ufeff")) if str(text_content).strip() else None
                    except Exception:
                        new_obj = None
                    if new_obj is None or not (is_comfy_api_workflow(new_obj) or is_comfy_ui_workflow(new_obj)):
                        return {
                            "ok": False,
                            "error": (
                                "🚫 تم منع استبدال ملف ComfyUI Workflow بنص غير صالح حتى لا يُتلف المخطط الأصلي! "
                                "استخدم `comfyui(action='inspect_workflow', workflow_path=...)` لمعرفة العقد، "
                                "ثم `comfyui_studio_run(workflow_path=..., prompt=..., image_path=..., overrides=...)` لتشغيله دون تخريب الملف."
                            ),
                        }
            except Exception as guard_err:
                logger.debug(f"Workflow overwrite guard check skipped: {guard_err}")

        try:
            os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(text_content)
            msg = f"Successfully wrote {len(text_content)} characters to {filepath}"
            syntax_res = self._check_code_syntax(filepath, text_content, action_word="written")
            if syntax_res:
                return syntax_res
            port_warn = self._check_reserved_port_warning(filepath, text_content)
            if port_warn:
                msg += port_warn
            return {"ok": True, "output": msg}
        except Exception as e:
            return {"ok": False, "error": f"Failed to write file: {e}"}

    @staticmethod
    def _check_code_syntax(filepath: str, text_content: str, action_word: str = "written") -> Optional[Dict[str, Any]]:
        """Run lightweight syntax checks on written or patched code/JSON files."""
        ext_low = os.path.splitext(filepath)[1].lower()
        syntax_err = ""
        if ext_low == ".json":
            try:
                json.loads(text_content.lstrip("\ufeff"))
            except Exception as je:
                syntax_err = f"Invalid JSON: {je}"
        elif ext_low == ".py":
            try:
                import ast as _ast
                _ast.parse(text_content)
            except SyntaxError as se:
                syntax_err = f"Python SyntaxError line {se.lineno}: {se.msg}"
        elif ext_low in (".js", ".mjs", ".cjs"):
            import shutil as _shutil
            node_bin = _shutil.which("node")
            if node_bin:
                try:
                    chk = subprocess.run(
                        [node_bin, "--check", filepath],
                        capture_output=True,
                        text=True,
                        timeout=5,
                    )
                    if chk.returncode != 0:
                        syntax_err = (chk.stderr or chk.stdout or "node --check failed").strip()[:400]
                except Exception:
                    pass
        if not syntax_err:
            return None
        import re as _re_ln
        ctx_block = ""
        m_ln = _re_ln.search(r":(\d+)\b|line\s+(\d+)", syntax_err)
        if m_ln:
            ln = int(m_ln.group(1) or m_ln.group(2))
            src_lines = text_content.splitlines()
            lo = max(1, ln - 3)
            hi = min(len(src_lines), ln + 3)
            if 1 <= lo <= hi:
                snippet = "\n".join(f"{i:4d} | {src_lines[i - 1]}" for i in range(lo, hi + 1))
                ctx_block = f"\nCode around line {ln}:\n{snippet}"
        return {
            "ok": False,
            "error": f"SYNTAX ERROR in {filepath} (file was {action_word}; fix immediately):\n{syntax_err}{ctx_block}",
        }

    async def _replace_file_content_handler(self, path: str = "", target: str = "", replacement: str = "", **kwargs) -> Dict[str, Any]:
        """Surgically replace a specific block of text, code, or instruction in a file without overwriting the rest."""
        from core.capabilities import capabilities
        filepath = (
            path
            or kwargs.get("path_")
            or kwargs.get("TargetFile")
            or kwargs.get("file_path")
            or kwargs.get("filepath")
            or kwargs.get("file")
            or kwargs.get("filename")
            or kwargs.get("target_file")
            or ""
        )
        if isinstance(filepath, (list, tuple)) and filepath:
            filepath = str(filepath[0])
        elif not isinstance(filepath, str):
            filepath = str(filepath) if filepath else ""
        filepath = filepath.strip()

        target_content = (
            target
            or kwargs.get("TargetContent")
            or kwargs.get("old")
            or kwargs.get("find")
            or kwargs.get("search")
            or kwargs.get("old_string")
            or kwargs.get("target_content")
            or kwargs.get("from")
            or ""
        )

        replacement_content = (
            replacement
            or kwargs.get("ReplacementContent")
            or kwargs.get("new")
            or kwargs.get("replace")
            or kwargs.get("new_string")
            or kwargs.get("replacement_content")
            or kwargs.get("to")
            or ""
        )

        if not filepath:
            return {"ok": False, "error": "Missing file 'path' parameter."}
        if not target_content:
            return {"ok": False, "error": "Missing 'target' (the exact text to find and replace) parameter."}

        if capabilities.workspace_root and not os.path.isabs(filepath):
            filepath = os.path.join(capabilities.workspace_root, filepath)

        if not os.path.exists(filepath):
            return {"ok": False, "error": f"File does not exist: {filepath}"}

        allowed, reason = capabilities.is_path_allowed(filepath, "edit")
        if not allowed:
            return {"ok": False, "error": f"Access denied: {reason}"}

        try:
            with open(filepath, "r", encoding="utf-8", errors="replace") as f:
                content = f.read()

            if target_content not in content:
                # Try normalized line endings or stripped matching
                normalized_content = content.replace("\r\n", "\n")
                normalized_target = target_content.replace("\r\n", "\n")
                if normalized_target in normalized_content:
                    content = normalized_content
                    target_content = normalized_target
                else:
                    return {
                        "ok": False,
                        "error": f"Target content not found in {filepath}. Check indentation and exact code lines using read_file first."
                    }

            new_content = content.replace(target_content, replacement_content, 1 if not kwargs.get("allow_multiple", True) else -1)
            if filepath.lower().endswith(".json"):
                try:
                    new_obj = json.loads(new_content.lstrip("\ufeff"))
                except Exception as je:
                    return {"ok": False, "error": f"Replacement would produce invalid JSON in {filepath}: {je}"}
                try:
                    from core.background_watcher import is_comfy_api_workflow
                    old_obj = json.loads(content.lstrip("\ufeff"))
                    if is_comfy_api_workflow(old_obj) and isinstance(new_obj, dict):
                        _loader_keys = {"unet_name", "ckpt_name", "clip_name", "clip_name1", "clip_name2", "vae_name", "lora_name"}
                        _model_exts = (".safetensors", ".ckpt", ".pt", ".pth", ".gguf", ".bin", ".sft", ".onnx")
                        for _nid, _node in new_obj.items():
                            _ins = _node.get("inputs") if isinstance(_node, dict) else None
                            if not isinstance(_ins, dict):
                                continue
                            for _k in _loader_keys:
                                if _k in _ins and isinstance(_ins[_k], str):
                                    _old_ins = (old_obj.get(_nid) or {}).get("inputs") if isinstance(old_obj.get(_nid), dict) else {}
                                    _old_val = _old_ins.get(_k) if isinstance(_old_ins, dict) else None
                                    if _ins[_k] != _old_val and not _ins[_k].strip().lower().endswith(_model_exts):
                                        return {
                                            "ok": False,
                                            "error": (
                                                f"Blocked corrupting ComfyUI workflow model loader '{_k}' to '{_ins[_k]}' "
                                                "(missing model extension). Workflow names belong in "
                                                "comfyui_studio_run(workflow_path=...) or project_plan rules, NOT inside loader fields."
                                            ),
                                        }
                except Exception:
                    pass
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(new_content)

            if not filepath.lower().endswith(".json"):
                syntax_res = self._check_code_syntax(filepath, new_content, action_word="patched")
                if syntax_res:
                    return syntax_res

            out_msg = f"Successfully patched {os.path.basename(filepath)}: replaced target code snippet."
            port_warn = self._check_reserved_port_warning(filepath, new_content)
            if port_warn:
                out_msg += port_warn
            return {
                "ok": True,
                "output": out_msg,
            }
        except Exception as e:
            return {"ok": False, "error": f"Failed to patch file: {e}"}

    async def _wait_handler(self, seconds: float = 1.0, **kwargs):
        import core.bus as _cb_wt
        total = max(0.0, min(float(seconds), 30.0))
        deadline = time.monotonic() + total
        while time.monotonic() < deadline:
            if getattr(_cb_wt, "comfy_cancel_requested", False):
                return {"ok": False, "cancelled": True, "output": "Wait cancelled by user."}
            if getattr(_cb_wt, "comfy_steer_requested", False):
                s_txt = str(getattr(_cb_wt, "comfy_steer_message", "") or "").strip()
                _cb_wt.comfy_steer_requested = False
                return {
                    "ok": False,
                    "steered": True,
                    "output": f"[LIVE USER STEERING INTERRUPT]: Wait interrupted for user directive: \"{s_txt}\".",
                    "error": f"Interrupted by live user steering: {s_txt}",
                }
            await asyncio.sleep(min(0.15, max(0.02, deadline - time.monotonic())))
        return {"ok": True, "output": f"Waited {seconds}s"}

    async def _run_command_handler(self, command: str = "", **kwargs) -> Dict[str, Any]:
        """Execute a PowerShell command asynchronously and capture output."""
        cmd = str(command or kwargs.get("cmd", "") or kwargs.get("script", "") or "").strip()
        if not cmd:
            return {"output": "Skipped: empty command"}

        from core.capabilities import capabilities
        cwd = capabilities.workspace_root if (capabilities.workspace_root and os.path.isdir(capabilities.workspace_root)) else None

        # Intercept CLI web_search commands and run native search handler directly
        cmd_strip = cmd.strip()
        cmd_lower = cmd_strip.lower()
        if cmd_lower.startswith("web_search") or cmd_lower.startswith("websearch"):
            import re
            extracted_q = re.sub(r'^(web_search|websearch)\s*', '', cmd_strip, flags=re.IGNORECASE).strip().strip('"\'')
            # Strip trailing flags like --limit or -n
            extracted_q = re.sub(r'--(limit|max|results)\s+\d+', '', extracted_q, flags=re.IGNORECASE).strip().strip('"\'')
            if extracted_q:
                logger.info(f"Intercepted 'web_search' CLI invocation inside run_command: query='{extracted_q}'")
                search_res = await self._web_search_handler(query=extracted_q)
                return {"output": search_res.get("output", ""), "exit_code": 0}

        if cmd_lower.startswith("fetch_web_page"):
            import re
            extracted_u = re.sub(r'^fetch_web_page\s*', '', cmd_strip, flags=re.IGNORECASE).strip().strip('"\'')
            if extracted_u:
                logger.info(f"Intercepted 'fetch_web_page' CLI invocation inside run_command: url='{extracted_u}'")
                fetch_res = await self._fetch_web_page_handler(url=extracted_u)
                return {"output": fetch_res.get("output", ""), "exit_code": 0}

        # Auto-fix PowerShell Select-String on directories: convert to recursive Get-ChildItem pipeline
        if "select-string" in cmd_lower:
            import re
            m = re.search(r'select-string\s+-path\s+["\']?([^"\']+)["\']?\s+-pattern\s+["\']?([^"\']+)["\']?', cmd, re.IGNORECASE)
            if m:
                target_p = m.group(1).strip()
                pat = m.group(2).strip()
                cmd = f'Get-ChildItem -Path "{target_p}" -Recurse -File -ErrorAction SilentlyContinue | Select-String -Pattern "{pat}" | Select-Object -First 35'
                logger.info(f"Auto-fixed Select-String to recursive pipeline: {cmd}")

        # Confine bare root drive searches to project workspace when workspace_root is active
        if capabilities.workspace_root and cwd:
            import re
            bare_root_match = re.search(r'(get-childitem|gci|dir|ls)\s+.*-(?:path\s+)?["\']?([a-zA-Z]:[\\/])(?!\w)["\']?', cmd, re.IGNORECASE)
            if bare_root_match:
                matched_root = bare_root_match.group(2)
                cmd = cmd.replace(matched_root, f"{cwd}\\")
                logger.info(f"Confined bare root drive scan to active workspace: {cmd}")

        # Auto-wrap cmd.exe-style dir flags (e.g. dir /s, dir /b) which cause PowerShell path errors
        import re
        if re.search(r'^\s*dir\s+/[a-zA-Z]', cmd, re.IGNORECASE) or re.search(r'\bdir\s+/[a-zA-Z]', cmd, re.IGNORECASE):
            cmd = f'cmd.exe /c "{cmd}"'
            logger.info(f"Auto-wrapped cmd-style dir in cmd.exe: {cmd}")

        # Fix PowerShell syntax: replace '&&' with ';' since PowerShell 5.1 doesn't support '&&'
        if " && " in cmd:
            cmd = cmd.replace(" && ", " ; ")

        # Block reading binary documents (.docx/.xlsx/.pdf/.zip/.pptx) with PowerShell `type` / `Get-Content`
        if re.search(r'(?:^|[;|&\s])(?:type|get-content|gc|cat)\s+[^;\n]*\.(?:docx|xlsx|pdf|zip|pptx)\b', cmd, re.IGNORECASE):
            return {
                "ok": False,
                "error": (
                    "⚠️ لا تستخدم `type` أو `Get-Content` لقراءة ملفات Word/Excel/PDF/ZIP الثنائية لأنها تخرج بايتات مشفرة تملأ نافذة السياق! "
                    "استخدم أداة `read_file(path=...)` مباشرةً لأنها تستخرج النص النظيف من .docx و.xlsx و.pdf تلقائياً."
                ),
                "exit_code": 1,
            }

        # Block self-invocation of the running TaliGent host application (only when targeting TaliGent itself)
        from pathlib import Path as _Path
        taligent_root = os.path.normcase(os.path.abspath(str(_Path(__file__).resolve().parent.parent)))
        cwd_norm = os.path.normcase(os.path.abspath(cwd or "."))
        always_self_keywords = (
            "droplet_launcher.py",
            "headless_server.py",
            "run_desktop.py",
        )
        targets_self_main = (
            ("python main.py" in cmd_lower or "python.exe main.py" in cmd_lower)
            and "comfyui" not in cmd_lower
            and "comfy" not in cmd_lower
            and not any(tok in cmd_lower for tok in ("set-location", "cd ", "-workingdirectory"))
            and cwd_norm == taligent_root
        )
        if any(kw in cmd_lower for kw in always_self_keywords) or targets_self_main:
            return {
                "ok": False,
                "error": "⚠️ لا يمكنك تشغيل تطبيق TaliGent (main.py / droplet_launcher.py / headless_server.py) من داخل نفسه، لأن التطبيق يعمل بالفعل الآن! بدلاً من ذلك، ركز على فحص وتعديل ملفات الكود أو تنفيذ الأوامر الخاصة بالمشروع الفرعي (مثل web_ui).",
                "exit_code": 1
            }

        # Hard-block attempts to kill processes on TaliGent's own ports (3000 Web UI, 8765 Backend)
        if re.search(r'\b(stop-process|taskkill|kill-port|kill)\b', cmd_lower) and re.search(r'(?<!\d)(3000|8765)(?!\d)', cmd_lower):
            return {
                "ok": False,
                "error": (
                    "🚫 BLOCKED: Ports 3000 (TaliGent Web UI) and 8765 (TaliGent WebSocket Backend) belong to TaliGent itself! "
                    "NEVER kill processes on port 3000 or 8765. Change your app's server port to the port specified in "
                    ".taligent/project_spec.md (e.g. 4301) and start it with background=true."
                ),
                "exit_code": 1,
            }

        # Strip Linux trailing '&' and promote directly to native background execution
        explicit_linux_bg = False
        if re.search(r'(?<!&)\s+&\s*$', cmd):
            cmd = re.sub(r'(?<!&)\s+&\s*$', '', cmd).strip()
            explicit_linux_bg = True
            cmd_lower = cmd.lower()

        cmd_clean_low = cmd.strip().lower()
        is_check_or_chain = (
            ";" in cmd
            or "|" in cmd
            or "start-process" in cmd_clean_low
            or any(fl in cmd_clean_low for fl in ("--check", "--version", " -v", "--help", " -h", " test", "--test", " build", " lint"))
        )
        server_cmd_pat = re.compile(
            r'^\s*(?:node(?:\.exe)?\s+(?:[^\s;|&]*?(?:server|index|app|main)\.(?:js|mjs|cjs)|[^\s;|&]+server[^\s;|&]*)|'
            r'npm\s+(?:start|run\s+dev)|yarn\s+dev|pnpm\s+dev|(?:npx\s+)?vite|npx\s+serve|'
            r'python(?:\.exe)?\s+-m\s+http\.server|uvicorn\s+|flask\s+run)\b',
            re.IGNORECASE,
        )
        auto_server_bg = (not is_check_or_chain) and bool(server_cmd_pat.match(cmd.strip()))

        # Support explicit background=True, stripped Linux '&', long-running servers, or ComfyUI launches
        run_bg = bool(kwargs.get("background")) or explicit_linux_bg or auto_server_bg or (
            ("comfyui" in cmd_lower and "main.py" in cmd_lower)
            and not cmd_lower.startswith("start-process")
        )
        if run_bg:
            from core.paths import get_data_file
            log_path = get_data_file("data/bg_command.log")
            log_path.parent.mkdir(parents=True, exist_ok=True)
            bg_kw: Dict[str, Any] = {"env": build_isolated_subprocess_env(target_python=None, strip_runtime=True)}
            if sys.platform == "win32":
                bg_kw["creationflags"] = (
                    getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
                    | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
                )
            log_fh = open(log_path, "w", encoding="utf-8", errors="replace")
            try:
                bg_proc = subprocess.Popen(
                    ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", cmd],
                    cwd=cwd,
                    stdin=subprocess.DEVNULL,
                    stdout=log_fh,
                    stderr=subprocess.STDOUT,
                    **bg_kw,
                )
            finally:
                try:
                    log_fh.close()
                except Exception:
                    pass
            await asyncio.sleep(2.5)
            rc = bg_proc.poll()
            if rc is not None:
                try:
                    bg_out = log_path.read_text(encoding="utf-8", errors="replace").strip()
                except Exception:
                    bg_out = ""
                if "eaddrinuse" in (bg_out or "").lower() and re.search(r'(?<!\d)(3000|8765)(?!\d)', bg_out or ""):
                    bg_out = (
                        f"{bg_out}\n\n⚠️ PORT 3000/8765 CONFLICT: Port 3000 is TaliGent Web UI and port 8765 is TaliGent Backend! "
                        "NEVER kill port 3000/8765. Change your app port in server.js (e.g. 4301 from .taligent/project_spec.md) and restart."
                    )
                return {
                    "ok": (rc == 0),
                    "output": bg_out or f"Background process exited with code {rc}",
                    "error": bg_out if rc != 0 else None,
                    "exit_code": rc,
                    "timed_out": False,
                }
            startup_tail = ""
            try:
                raw_startup = log_path.read_text(encoding="utf-8", errors="replace").strip()[:1000]
                if raw_startup:
                    startup_tail = f"\nStartup output:\n{raw_startup}"
            except Exception:
                pass
            comfy_hint = (
                "\n(ملاحظة: لإدارة سيرفر ComfyUI بشكل أفضل ومتابعة جاهزيته تلقائياً، استخدم الأداة comfyui_server_control.)"
                if "comfy" in cmd_lower else ""
            )
            return {
                "ok": True,
                "pid": bg_proc.pid,
                "log_path": str(log_path),
                "output": (
                    f"تم تشغيل العملية في الخلفية بنجاح (PID={bg_proc.pid}).\n"
                    f"ملف السجل: {log_path}{startup_tail}{comfy_hint}"
                ),
                "exit_code": 0,
                "timed_out": False,
            }

        # Support dev servers and persistent background services:
        # If the command starts a long-running dev server (npm run dev, npm start, vite, etc.),
        # launch it in a separate persistent PowerShell window so it keeps running without blocking or timing out.
        dev_server_keywords = ("npm run dev", "npm start", "yarn dev", "pnpm dev", "vite", "npx serve")
        if any(kw in cmd_lower for kw in dev_server_keywords) and not cmd_lower.startswith("start-process"):
            target_dir = cwd.replace("'", "''") if cwd else "."
            safe_script = f"Set-Location '{target_dir}'; {cmd}"
            cmd = f'Start-Process powershell.exe -ArgumentList "-NoExit", "-Command", "{safe_script}"'
        # Ensure command chaining works seamlessly on Windows PowerShell (replace && with ;)
        cmd = cmd.replace("&&", ";")
        import re as _re_cmd
        if _re_cmd.search(r"\bInvoke-WebRequest\b", cmd, _re_cmd.IGNORECASE) and "-usebasicparsing" not in cmd.lower():
            cmd = _re_cmd.sub(r"\b(Invoke-WebRequest)\b", r"\1 -UseBasicParsing", cmd, flags=_re_cmd.IGNORECASE)

        # Dynamic and configurable timeout handling:
        # Complex tasks like apktool (building large 70MB+ APKs), gradle builds, npm install, etc.
        # require generous execution time.
        user_timeout = kwargs.get("timeout")
        heavy_keywords = (
            "apktool", "gradle", "assemble", "build", "compile", "cargo", "mvn", "cmake", "make",
            "pip install", "npm install", "yarn add", "pnpm add", "decompil", "baksmali", "d8",
            "dex2jar", "bundletool", "sign", "zipalign", "tar -", "zip -", "unzip", "7z"
        )
        if user_timeout is not None:
            try:
                cmd_timeout = max(10.0, min(float(user_timeout), 1800.0))
            except (ValueError, TypeError):
                cmd_timeout = 300.0 if any(kw in cmd_lower for kw in heavy_keywords) else 180.0
        elif any(kw in cmd_lower for kw in heavy_keywords):
            cmd_timeout = 300.0  # 5 minutes idle threshold for compilation/building
        else:
            cmd_timeout = 180.0  # 3 minutes idle threshold

        logger.info(f"Executing system command (cwd={cwd}, idle_timeout={cmd_timeout:.0f}s): {cmd}")
        proc: Optional[asyncio.subprocess.Process] = None
        try:
            popen_kwargs: Dict[str, Any] = {
                "env": build_isolated_subprocess_env(target_python=None, strip_runtime=True)
            }
            if sys.platform == "win32":
                popen_kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
                si = subprocess.STARTUPINFO()
                si.dwFlags |= getattr(subprocess, "STARTF_USESHOWWINDOW", 1)
                si.wShowWindow = 0
                popen_kwargs["startupinfo"] = si
            proc = await asyncio.create_subprocess_exec(
                "powershell.exe", "-NoProfile", "-NonInteractive", "-Command", cmd,
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=cwd,
                **popen_kwargs
            )

            # Activity-aware line streaming: reset idle timer whenever the process produces output,
            # and emit live Long-Task Watcher heartbeats so active long tasks are NEVER cut prematurely.
            out_lines: List[str] = []
            err_lines: List[str] = []
            start_ts = time.monotonic()
            last_activity_ts = start_ts
            last_line_preview = ""
            last_hb_ts = start_ts

            async def _read_stream(stream: Optional[asyncio.StreamReader], target: List[str]) -> None:
                nonlocal last_activity_ts, last_line_preview
                if not stream:
                    return
                while True:
                    chunk = await stream.readline()
                    if not chunk:
                        break
                    last_activity_ts = time.monotonic()
                    decoded = chunk.decode("utf-8", errors="replace").replace("\x00", "")
                    target.append(decoded)
                    s_clean = decoded.strip()
                    if s_clean:
                        last_line_preview = s_clean[-140:]

            async def _emit_cmd_watcher(active: bool, text: str = "") -> None:
                try:
                    import core.bus as _cb
                    bm = getattr(_cb, "bus_manager", None)
                    if bm and hasattr(bm, "broadcast_raw"):
                        await bm.broadcast_raw({
                            "type": "watcher_status",
                            "active": active,
                            "elapsed_sec": int(max(0, time.monotonic() - start_ts)),
                            "status_text": text,
                            "step_info": "run_command",
                        })
                except Exception:
                    pass

            read_tasks = asyncio.gather(
                _read_stream(proc.stdout, out_lines),
                _read_stream(proc.stderr, err_lines),
            )
            wait_task = asyncio.create_task(proc.wait())
            hb_emitted = False
            try:
                while not wait_task.done():
                    try:
                        import core.bus as _cb_cmd
                        if getattr(_cb_cmd, "comfy_cancel_requested", False):
                            self._terminate_proc_tree(proc)
                            if not wait_task.done():
                                wait_task.cancel()
                            if not read_tasks.done():
                                read_tasks.cancel()
                            if hb_emitted:
                                await _emit_cmd_watcher(False)
                            return {
                                "ok": False,
                                "cancelled": True,
                                "output": "Command cancelled by user.",
                                "error": "Command cancelled by user.",
                                "exit_code": -1,
                                "timed_out": False,
                            }
                        if getattr(_cb_cmd, "comfy_steer_requested", False):
                            steer_txt = str(getattr(_cb_cmd, "comfy_steer_message", "") or "").strip()
                            _cb_cmd.comfy_steer_requested = False
                            self._terminate_proc_tree(proc)
                            if not wait_task.done():
                                wait_task.cancel()
                            if not read_tasks.done():
                                read_tasks.cancel()
                            if hb_emitted:
                                await _emit_cmd_watcher(False)
                            return {
                                "ok": False,
                                "steered": True,
                                "output": (
                                    f"[LIVE USER STEERING INTERRUPT]: The running command was immediately terminated because the user redirected the task: \"{steer_txt}\". "
                                    f"Stop the old task and follow the user's new directive immediately."
                                ),
                                "error": f"Interrupted by live user steering: {steer_txt}",
                                "exit_code": -1,
                                "timed_out": False,
                            }
                    except Exception:
                        pass
                    now_ts = time.monotonic()
                    idle_elapsed = now_ts - last_activity_ts
                    if idle_elapsed >= cmd_timeout:
                        raise asyncio.TimeoutError()
                    if (now_ts - start_ts) >= 8.0 and (now_ts - last_hb_ts) >= 5.0:
                        hb_emitted = True
                        last_hb_ts = now_ts
                        from core.capabilities import capabilities as _caps_cmd
                        from core.strings import t_msg as _t_cmd
                        cmd_lang = getattr(_caps_cmd, "ui_language", "en") or "en"
                        secs_i = int(now_ts - start_ts)
                        el_str = f"{secs_i}ث" if cmd_lang.startswith("ar") else f"{secs_i}s"
                        status_msg = _t_cmd("watcher_cmd_running", cmd_lang, elapsed=el_str) + (f": {last_line_preview}" if last_line_preview else "...")
                        await _emit_cmd_watcher(True, status_msg)
                    await asyncio.sleep(0.35)
                await asyncio.wait_for(read_tasks, timeout=10.0)
            finally:
                if not read_tasks.done():
                    read_tasks.cancel()
                if hb_emitted:
                    await _emit_cmd_watcher(False)

            out = "".join(out_lines).strip()
            err = "".join(err_lines).strip()
            is_success = (proc.returncode == 0)
            if out and err:
                output_msg = f"{out}\nStderr:\n{err}"
            elif out:
                output_msg = out
            elif err:
                output_msg = f"Error (exit code {proc.returncode}):\n{err}"
            else:
                output_msg = "(Command executed successfully with no output)" if is_success else f"Command exited with code {proc.returncode}"

            if not is_success and "eaddrinuse" in output_msg.lower() and _re_cmd.search(r'(?<!\d)(3000|8765)(?!\d)', output_msg):
                port_hint = (
                    "\n⚠️ PORT 3000/8765 CONFLICT: Port 3000 is TaliGent Web UI and port 8765 is TaliGent Backend! "
                    "NEVER kill port 3000/8765. Change your app port (e.g. 4301 from .taligent/project_spec.md) and launch with background=true."
                )
                output_msg += port_hint
                err = (err + port_hint) if err else output_msg

            if len(output_msg) > 16000:
                total_len = len(output_msg)
                output_msg = (
                    output_msg[:12000]
                    + f"\n\n... [تم اختصار المخرجات الطويلة: إجمالي {total_len:,} حرف لتفادي امتلاء نافذة السياق — استخدم read_file لقراءة جزء محدد] ...\n\n"
                    + output_msg[-3500:]
                )

            return {
                "ok": is_success,
                "output": output_msg,
                "error": err if not is_success else None,
                "exit_code": proc.returncode,
                "timed_out": False
            }
        except asyncio.CancelledError:
            self._terminate_proc_tree(proc)
            raise
        except asyncio.TimeoutError:
            self._terminate_proc_tree(proc)
            return {
                "ok": False,
                "error": f"Command timed out after {int(cmd_timeout)} seconds.",
                "output": (
                    f"Command timed out after {int(cmd_timeout)} seconds. "
                    "(If starting a long-running server like 'node server.js' or 'npm run dev', pass background=true in run_command args — NEVER use Linux '&'! For heavy builds, pass timeout=300.)"
                ),
                "exit_code": -1,
                "timed_out": True
            }
        except Exception as e:
            self._terminate_proc_tree(proc)
            return {"ok": False, "error": str(e), "output": f"Execution error: {e}", "exit_code": -1, "timed_out": False}

    @staticmethod
    def _terminate_proc_tree(proc: Optional[asyncio.subprocess.Process]) -> None:
        """Force-terminate an active subprocess and its Windows child process tree."""
        if proc is None:
            return
        if sys.platform == "win32" and getattr(proc, "pid", None):
            try:
                subprocess.run(
                    ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000),
                )
            except Exception:
                pass
        try:
            proc.kill()
        except Exception:
            pass

    async def _launch_app_handler(self, target: str = "", args: str = "") -> Dict[str, Any]:
        """Launch an application or URL natively."""
        tgt = str(target or "").strip()
        if not tgt:
            return {"output": "Skipped: no target specified"}

        # Prevent opening folders in File Explorer when user asks to inspect/explore a project
        if os.path.isdir(tgt):
            return {
                "ok": False,
                "output": f"خطأ: المسار '{tgt}' هو مجلد وليس تطبيقاً أو رابطاً! لا تستخدم launch_app لفتح المجلدات. استخدم أداة 'list_dir' لاستعراض الملفات أو 'read_file' لقراءة الأكواد."
            }

        logger.info(f"Launching application/URL: {tgt}")
        try:
            if sys.platform == "win32":
                os.startfile(tgt)
                return {"output": f"Launched '{tgt}' successfully."}
            else:
                proc = await asyncio.create_subprocess_exec("xdg-open", tgt)
                await proc.wait()
                return {"output": f"Launched '{tgt}' successfully."}
        except Exception:
            return await self._run_command_handler(f"Start-Process '{tgt}'")

    async def _web_search_handler(self, query: str = "", max_results: int = 5, **kwargs) -> Dict[str, Any]:
        """Perform real web search and return summarized titles, snippets, and URLs."""
        import urllib.request
        import urllib.parse
        import re

        clean_q = str(query or kwargs.get("q") or kwargs.get("search") or "").strip()
        # Clean extra CLI flags or surrounding quotes that might have been passed
        clean_q = re.sub(r'--(limit|max|results)\s+\d+', '', clean_q, flags=re.IGNORECASE).strip().strip('"\'')
        if not clean_q:
            return {"ok": False, "error": "Search query cannot be empty."}

        results = []
        # 1. DuckDuckGo Instant Answer / Topics
        try:
            url = f"https://api.duckduckgo.com/?q={urllib.parse.quote(clean_q)}&format=json&no_html=1&skip_disambig=1"
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
            with urllib.request.urlopen(req, timeout=5.0) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                if data.get("AbstractText"):
                    results.append(f"📌 خلاصة رئيسية:\n{data['AbstractText']}\nالمصدر: {data.get('AbstractURL', '')}")
                for topic in data.get("RelatedTopics", [])[:max_results]:
                    if isinstance(topic, dict) and topic.get("Text"):
                        results.append(f"• {topic['Text']}\n  رابط: {topic.get('FirstURL', '')}")
        except Exception as e:
            logger.debug(f"DuckDuckGo API search fallback: {e}")

        # 2. DuckDuckGo Lite HTML Search
        if len(results) < 2:
            try:
                html_url = f"https://html.duckduckgo.com/html/?q={urllib.parse.quote(clean_q)}"
                req = urllib.request.Request(html_url, headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                    "Accept-Language": "en-US,en;q=0.9,ar;q=0.8"
                })
                with urllib.request.urlopen(req, timeout=6.0) as resp:
                    content = resp.read().decode('utf-8', errors='ignore')
                    snippets = re.findall(r'<a class="result__snippet[^>]*>(.*?)</a>', content, re.DOTALL)
                    titles = re.findall(r'<a class="result__url[^>]*>(.*?)</a>', content, re.DOTALL)
                    for i in range(min(len(snippets), max_results)):
                        clean_snip = re.sub(r'<[^>]+>', '', snippets[i]).strip()
                        clean_url = re.sub(r'<[^>]+>', '', titles[i]).strip() if i < len(titles) else ""
                        if clean_snip:
                            results.append(f"نتيجة {i+1}:\n{clean_snip}\nالرابط: {clean_url}")
            except Exception as e:
                logger.debug(f"DuckDuckGo HTML search fallback: {e}")

        # 3. Wikipedia API (Language-aware: Arabic vs English)
        if len(results) < 2:
            try:
                has_arabic = any('\u0600' <= char <= '\u06FF' for char in clean_q)
                lang_code = "ar" if has_arabic else "en"
                wiki_url = f"https://{lang_code}.wikipedia.org/w/api.php?action=opensearch&search={urllib.parse.quote(clean_q)}&limit={max_results}&namespace=0&format=json"
                req = urllib.request.Request(wiki_url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
                with urllib.request.urlopen(req, timeout=5.0) as resp:
                    wdata = json.loads(resp.read().decode('utf-8'))
                    if len(wdata) >= 4:
                        for title, desc, link in zip(wdata[1], wdata[2], wdata[3]):
                            if desc:
                                results.append(f"• {title}:\n  {desc}\n  {link}")
            except Exception:
                pass

        if results:
            output_text = "\n\n".join(results)
            return {"ok": True, "output": output_text}
        
        return {
            "ok": True,
            "output": f"لم يتم العثور على مقتطفات فورية لـ: '{clean_q}'. يمكنك استخراج نص صفحة محددة عبر `fetch_web_page` أو تنفيذ كود عبر `run_command`."
        }

    async def _fetch_web_page_handler(self, url: str = "", **kwargs) -> Dict[str, Any]:
        """Fetch clean text content of any web page directly."""
        import urllib.request
        import re

        clean_url = str(url or kwargs.get("target") or kwargs.get("link") or "").strip()
        if not clean_url:
            return {"ok": False, "error": "URL cannot be empty."}

        if not clean_url.startswith(("http://", "https://")):
            clean_url = "https://" + clean_url

        try:
            req = urllib.request.Request(clean_url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
            with urllib.request.urlopen(req, timeout=8.0) as resp:
                raw = resp.read().decode('utf-8', errors='ignore')
                no_scripts = re.sub(r'<(script|style)[^>]*>.*?</\1>', '', raw, flags=re.DOTALL | re.IGNORECASE)
                text = re.sub(r'<[^>]+>', ' ', no_scripts)
                clean_text = ' '.join(text.split())
                return {"ok": True, "output": clean_text[:4000]}
        except Exception as e:
            return {"ok": False, "error": f"Failed to fetch webpage: {e}"}

    async def _request_credential_handler(
        self,
        title: str = "مطلوب إدخال بيانات الاعتماد",
        fields: Optional[List[str]] = None,
        reason: str = "الموقع أو التطبيق يتطلب تسجيل الدخول للمتابعة",
    ) -> Dict[str, Any]:
        """Request sensitive user credentials via Zero-Retention modal."""
        field_list = fields if (isinstance(fields, list) and fields) else ["username", "password"]
        if self.credential_callback is not None:
            try:
                res = await self.credential_callback(title, field_list, reason)
                if res and isinstance(res, dict):
                    return {
                        "status": "success",
                        "message": "تم استلام بيانات الاعتماد بأمان (Zero-Retention)",
                        "fields_provided": list(res.keys()),
                        "credentials": res,
                    }
                return {"status": "cancelled", "message": "قام المستخدم بإلغاء إدخال بيانات الاعتماد."}
            except Exception as e:
                return {"status": "error", "message": f"حدث خطأ أثناء طلب البيانات: {e}"}
        return {"status": "error", "message": "لا توجد واجهة مستخدم نشطة لإدخال بيانات الاعتماد."}

    async def _create_skill_handler(
        self,
        name: str = "",
        code: str = "",
        description: str = "",
        args_schema: Optional[Dict[str, Any]] = None,
        **kwargs: Any
    ) -> Dict[str, Any]:
        """Dynamically author and register a new tool."""
        skill_name = str(name or kwargs.get("skill_name") or kwargs.get("tool_name") or kwargs.get("id") or "").strip()
        skill_code = str(code or kwargs.get("python_code") or kwargs.get("script") or kwargs.get("body") or kwargs.get("content") or "").strip()
        skill_desc = str(description or kwargs.get("desc") or kwargs.get("summary") or kwargs.get("doc") or "").strip()
        schema = args_schema or kwargs.get("schema") or kwargs.get("args")
        return self.skill_manager.create_skill(skill_name, skill_code, skill_desc, schema)

    async def _list_skills_handler(self, **kwargs: Any) -> Dict[str, Any]:
        """List all custom self-evolved skills."""
        skills = self.skill_manager.list_skills()
        return {"ok": True, "skills": skills, "count": len(skills)}

    async def _compact_context_handler(self, preserve_last_steps: int = 4, **kwargs: Any) -> Dict[str, Any]:
        """Programmatically trigger context compaction to reduce token size and free memory."""
        return {
            "ok": True,
            "status": "compacted",
            "message": f"تم تفعيل ضغط السياق بنجاح. سيتم اختصار الخطوات القديمة مع الاحتفاظ بآخر {preserve_last_steps} خطوات بتفاصيلها الكاملة."
        }

    async def _create_plan_handler(
        self,
        objective: str = "",
        tasks: Optional[List[Any]] = None,
        rules: Optional[List[str]] = None,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """Create and persist a clean staged execution plan in .taligent/plan.json."""
        from core.capabilities import capabilities
        from core.task_store import TaskStore

        ws_root = capabilities.workspace_root
        eng = getattr(self, "engine", None)
        sess_state = getattr(eng, "_session_mission", None) if eng is not None else None
        state = TaskStore.set_plan(
            objective=objective,
            tasks=list(tasks or []),
            rules=rules if isinstance(rules, list) else None,
            workspace_root=ws_root,
            fallback_state=sess_state,
        )
        return {
            "ok": True,
            "state": state,
            "output": TaskStore.render_summary(state) or "Plan created cleanly.",
        }

    async def _project_plan_handler(
        self,
        action: str = "status",
        objective: str = "",
        tasks: Optional[List[Any]] = None,
        step_id: str = "",
        status: str = "",
        notes: str = "",
        rule: str = "",
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """Unified checklist & standing-rules manager backed by TaskStore (.taligent/plan.json)."""
        from core.capabilities import capabilities
        from core.task_store import TaskStore

        ws_root = capabilities.workspace_root
        eng = getattr(self, "engine", None)
        sess_state = getattr(eng, "_session_mission", None) if eng is not None else None
        act = str(action or "status").strip().lower()
        eff_step = str(step_id or kwargs.get("index") or kwargs.get("step") or "").strip()

        if act in ("set_plan", "plan", "create"):
            state = TaskStore.set_plan(objective=objective, tasks=list(tasks or []), workspace_root=ws_root, fallback_state=sess_state)
        elif act in ("update_step", "complete_step", "done"):
            state = TaskStore.update_task(eff_step, status or "done", result=notes, workspace_root=ws_root, fallback_state=sess_state)
        elif act == "add_rule":
            state = TaskStore.add_rule(rule, workspace_root=ws_root, fallback_state=sess_state)
        elif act == "remove_rule":
            state = TaskStore.remove_rule(rule, workspace_root=ws_root, fallback_state=sess_state)
        elif act == "clear":
            state = TaskStore.clear(workspace_root=ws_root, fallback_state=sess_state)
        else:
            state = TaskStore.load(ws_root, fallback_state=sess_state)

        return {
            "ok": True,
            "state": state,
            "output": TaskStore.render_summary(state) or "Plan state is empty.",
        }

    async def _comfyui_handler(
        self,
        action: str = "status",
        workflow: Any = None,
        workflow_path: str = "",
        overrides: Optional[Dict[str, Any]] = None,
        prompt_id: str = "",
        node_type: str = "",
        timeout_sec: Optional[int] = None,
        prompt: str = "",
        negative_prompt: str = "",
        image_path: str = "",
        width: Optional[int] = None,
        height: Optional[int] = None,
        aspect_ratio: str = "",
        duration_sec: Optional[float] = None,
        seed: Optional[int] = None,
        denoise: Optional[float] = None,
        output_dir: str = "",
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """Communicate with local ComfyUI server (http://127.0.0.1:8188), inspect workflows, queue custom workflows, and save outputs."""
        import urllib.parse
        import uuid
        import core.bus as _cb
        from core.capabilities import capabilities
        from core.integrations import integrations_manager
        from core.background_watcher import (
            ComfyUIWatcherSubagent,
            _http_json,
            _resolve_workflow_file,
            discover_comfyui_capabilities,
            inspect_comfy_workflow,
            is_comfy_api_workflow,
            is_comfy_ui_workflow,
            patch_custom_workflow,
            validate_comfy_workflow,
        )

        cfg = integrations_manager.load_config().get("comfyui", {})
        if not cfg.get("enabled", True):
            return {
                "ok": False,
                "error": "التكامل مع ComfyUI معطّل في الإعدادات (الإعدادات -> التكاملات MCP & ComfyUI)."
            }

        base_url = str(cfg.get("base_url") or "http://127.0.0.1:8188").strip().rstrip("/")
        wait_timeout = int(timeout_sec or 0)
        act = str(action or "status").strip().lower()
        ws_dir = Path(capabilities.workspace_root) if capabilities.workspace_root else None

        try:
            if act in ("status", "test", "ping", "health"):
                def _status_sync() -> Dict[str, Any]:
                    ok, msg, _stats = integrations_manager.test_comfyui_connection(base_url, timeout=6.0)
                    if not ok:
                        return {"ok": False, "error": msg}
                    queue_info = _http_json(f"{base_url}/queue", timeout=5.0)
                    running = len(queue_info.get("queue_running", []))
                    pending = len(queue_info.get("queue_pending", []))
                    out_dir = integrations_manager.get_comfyui_output_dir()
                    return {
                        "ok": True,
                        "output": f"{msg}\nQueue: running={running}, pending={pending}\nOutput folder: {out_dir}"
                    }
                return await asyncio.to_thread(_status_sync)

            if act in ("list_models", "models"):
                folder = str(node_type or kwargs.get("folder") or "checkpoints").strip()
                def _models_sync() -> Dict[str, Any]:
                    try:
                        models = _http_json(f"{base_url}/models/{urllib.parse.quote(folder)}", timeout=8.0)
                        return {"ok": True, "output": f"Models in '{folder}':\n" + json.dumps(models, ensure_ascii=False, indent=2)}
                    except Exception:
                        folders = _http_json(f"{base_url}/models", timeout=8.0)
                        return {"ok": True, "output": f"Available model folders:\n" + json.dumps(folders, ensure_ascii=False, indent=2)}
                return await asyncio.to_thread(_models_sync)

            if act == "interrupt":
                await asyncio.to_thread(_http_json, f"{base_url}/interrupt", {}, 6.0)
                return {"ok": True, "output": "تم إرسال أمر إيقاف التوليد الحالي إلى ComfyUI."}

            if act == "history":
                url = f"{base_url}/history/{urllib.parse.quote(prompt_id)}" if prompt_id else f"{base_url}/history?max_items=5"
                hist = await asyncio.to_thread(_http_json, url, None, 8.0)
                return {"ok": True, "output": json.dumps(hist, ensure_ascii=False, indent=2)[:4000]}

            if act in ("capabilities", "discover", "info"):
                caps = await asyncio.to_thread(discover_comfyui_capabilities, base_url, ws_dir)
                lines = [
                    f"ComfyUI Capabilities ({caps['base_url']}, online={caps['comfyui_online']}):"
                ]
                if caps.get("server_error"):
                    lines.append(f"- Server note: {caps['server_error']}")
                if caps.get("installed_models"):
                    lines.append("- Installed Model Samples:")
                    for mdir, mlist in caps["installed_models"].items():
                        lines.append(f"  * {mdir}: {', '.join(mlist)}")
                elif caps.get("model_folders"):
                    lines.append(f"- Model folders: {', '.join(caps['model_folders'])}")
                wfs = caps.get("workspace_workflows") or []
                img_wfs = [w for w in wfs if w.get("output_type") == "image"]
                vid_wfs = [w for w in wfs if w.get("output_type") == "video"]
                other_wfs = [w for w in wfs if w.get("output_type") not in ("image", "video")]
                def _wf_status_suffix(w_item: Dict[str, Any]) -> str:
                    if w_item.get("valid") is False:
                        return f" [BROKEN/INVALID: {w_item.get('validation_error') or 'missing/invalid nodes'} — DO NOT RUN]"
                    return ""
                if img_wfs:
                    lines.append("- IMAGE Workflows in workspace:")
                    for w in img_wfs:
                        lines.append(f"  * `{w['filename']}` -> {w['modality_summary']} | models={', '.join(w.get('models', [])[:4])}{_wf_status_suffix(w)}")
                if vid_wfs:
                    lines.append("- VIDEO Workflows in workspace:")
                    for w in vid_wfs:
                        lines.append(f"  * `{w['filename']}` -> {w['modality_summary']} | models={', '.join(w.get('models', [])[:4])}{_wf_status_suffix(w)}")
                if other_wfs:
                    lines.append("- Other / UI-format JSON Workflows:")
                    for w in other_wfs:
                        lines.append(f"  * `{w['filename']}` -> {w.get('format') or w.get('modality_summary')}{_wf_status_suffix(w)}")
                if any(w.get("valid") is False for w in wfs):
                    lines.append("  -> NOTE: Never pass [BROKEN/INVALID] workflows to comfyui_studio_run. Fix missing nodes/models or pick another valid workflow matching the user's request — NEVER silently fall back to MiniMax.")
                return {"ok": True, "capabilities": caps, "output": "\n".join(lines)}

            if act in ("inspect_workflow", "inspect", "nodes"):
                wf_file_arg = str(workflow_path or kwargs.get("path") or kwargs.get("file") or "").strip()
                if workflow is not None and isinstance(workflow, dict):
                    raw_wf = workflow
                    wf_label = "inline workflow"
                elif wf_file_arg:
                    p_wf = _resolve_workflow_file(wf_file_arg, ws_dir)
                    if not p_wf:
                        return {"ok": False, "error": f"ملف الـ Workflow غير موجود: {wf_file_arg}"}
                    raw_wf = json.loads(p_wf.read_text(encoding="utf-8-sig"))
                    wf_label = p_wf.name
                else:
                    return {"ok": False, "error": "يرجى تمرير `workflow_path` لفحص عقد الـ Workflow."}

                if is_comfy_ui_workflow(raw_wf):
                    return {
                        "ok": False,
                        "error": f"الملف '{wf_label}' بصيغة الواجهة (UI Workflow Format: nodes/links) وليس API Format. صدّره من ComfyUI عبر File -> Export (API Format).",
                    }
                if not is_comfy_api_workflow(raw_wf):
                    return {"ok": False, "error": f"الملف '{wf_label}' لا يحتوي على عقد ComfyUI API صالحة."}

                info = inspect_comfy_workflow(raw_wf)
                val = await asyncio.to_thread(validate_comfy_workflow, raw_wf, base_url)
                audio_line = None
                if info.get("has_native_audio") and not info.get("audio_input_nodes"):
                    audio_line = (
                        "- Audio Mode: NATIVE JOINT VIDEO+AUDIO (built-in Audio VAE, NO external audio input node). "
                        "DO NOT call tts_studio_tool — write ALL spoken dialogue, voice tone, lip-sync & SFX directly inside the prompt passed to comfyui_studio_run."
                    )
                elif info.get("audio_input_nodes"):
                    audio_line = f"- Audio Input Nodes: {json.dumps(info['audio_input_nodes'], ensure_ascii=False)}"

                status_lines = []
                if not val["valid"]:
                    status_lines.append(f"- STATUS: INVALID / BROKEN WORKFLOW — {val['summary']}")
                footer_line = (
                    "\n⚠️ DO NOT pass this broken file to comfyui_studio_run and DO NOT call create_skill to patch it! "
                    "Inspect installed nodes/models via `comfyui(action='capabilities')`, fix model overrides, "
                    "or choose another valid workflow matching the user's request. NEVER silently switch to MiniMax."
                    if not val["valid"]
                    else "\nUse `comfyui_studio_run(workflow_path=..., prompt=..., image_path=..., audio_path=..., aspect_ratio=..., duration_sec=..., overrides={...})` to run this workflow cleanly."
                )

                summary_lines = [
                    f"Workflow Inspection: `{wf_label}` ({info['node_count']} nodes, fps={info['fps']})",
                    *status_lines,
                    f"- Modality / Output Type: {info.get('modality_summary', 'UNKNOWN')} (output_type={info.get('output_type', 'unknown')}, supports_t2v_toggle={info.get('supports_t2v_toggle', False)})",
                    f"- Models: {', '.join(info['detected_model_hints']) or '(none detected)'}",
                    f"- Positive Prompt Nodes: {json.dumps(info['positive_prompt_nodes'], ensure_ascii=False)}",
                    f"- Negative Prompt Nodes: {json.dumps(info['negative_prompt_nodes'], ensure_ascii=False)}",
                    f"- Image Input Nodes: {json.dumps(info['image_nodes'], ensure_ascii=False)}",
                    *([audio_line] if audio_line else []),
                    f"- Dimension Nodes: {json.dumps(info['dimension_nodes'], ensure_ascii=False)}",
                    f"- Duration/Length Nodes: {json.dumps(info['duration_nodes'], ensure_ascii=False)}",
                    f"- Seed Nodes: {json.dumps(info['seed_nodes'], ensure_ascii=False)}",
                    f"- Denoise Nodes: {json.dumps(info['denoise_nodes'], ensure_ascii=False)}",
                    footer_line,
                ]
                return {"ok": True, "inspection": info, "validation": val, "output": "\n".join(summary_lines)}

            if act in ("queue_prompt", "generate", "run", "prompt"):
                wf_data = workflow
                wf_file = str(workflow_path or kwargs.get("path") or kwargs.get("file") or "").strip()
                wf_label = wf_file or "inline_workflow"
                if wf_data is None and wf_file:
                    p_wf = _resolve_workflow_file(wf_file, ws_dir)
                    if not p_wf:
                        return {"ok": False, "error": f"ملف الـ Workflow غير موجود: {wf_file}"}
                    wf_data = json.loads(p_wf.read_text(encoding="utf-8-sig"))
                    wf_label = p_wf.name
                elif isinstance(wf_data, str):
                    p_wf = _resolve_workflow_file(wf_data, ws_dir)
                    if p_wf:
                        wf_data = json.loads(p_wf.read_text(encoding="utf-8-sig"))
                        wf_label = p_wf.name
                    else:
                        wf_data = json.loads(wf_data)

                if not isinstance(wf_data, dict) or len(wf_data) == 0:
                    return {"ok": False, "error": "ملف الـ Workflow فارغ {} أو غير صالح."}

                if is_comfy_ui_workflow(wf_data):
                    return {
                        "ok": False,
                        "error": (
                            "الملف الممرر بصيغة الواجهة (UI Workflow Format) وليس API Format. "
                            "استخدم ملف API Format (الذي يحتوي على class_type و inputs لكل عقدة) أو صدّره من ComfyUI عبر File -> Export (API Format)."
                        )
                    }

                val = await asyncio.to_thread(validate_comfy_workflow, wf_data, base_url)
                if not val["valid"]:
                    return {
                        "ok": False,
                        "fatal_workflow_error": True,
                        "broken_workflow": Path(wf_label).name if wf_label != "inline_workflow" else wf_label,
                        "error": (
                            f"FATAL WORKFLOW ERROR in '{wf_label}': {val['summary']}. "
                            f"DO NOT retry this broken workflow and DO NOT call `create_skill`! "
                            f"Inspect available nodes/models via `comfyui(action='capabilities')` or pick another valid workflow matching the user's request. NEVER silently fall back to MiniMax."
                        ),
                    }

                custom_out = str(output_dir or kwargs.get("save_dir") or "").strip()
                if custom_out:
                    p_out = Path(custom_out)
                    out_dir = p_out if p_out.is_absolute() else ((ws_dir / p_out) if ws_dir else p_out)
                elif ws_dir and ws_dir.exists():
                    out_dir = ws_dir / "outputs"
                else:
                    out_dir = integrations_manager.get_comfyui_output_dir()
                out_dir = out_dir.resolve()
                from core.strings import t_msg
                ui_lang = getattr(capabilities, "ui_language", "en") or "en"
                allowed, reason = capabilities.is_path_allowed(str(out_dir), "write")
                if not allowed:
                    return {"ok": False, "error": t_msg("save_path_denied", ui_lang, path=out_dir, reason=reason)}
                if ws_dir and custom_out and not capabilities.is_path_in_workspace(str(out_dir)):
                    return {"ok": False, "error": t_msg("save_path_outside_workspace", ui_lang, path=out_dir, workspace=ws_dir)}
                out_dir.mkdir(parents=True, exist_ok=True)

                eff_img = str(image_path or kwargs.get("image") or kwargs.get("ref_image") or "").strip()
                imgs = [eff_img] if eff_img else []
                eff_dur = duration_sec if duration_sec is not None else (
                    float(kwargs["duration"]) if kwargs.get("duration") else None
                )
                patched_wf, used_prompt = await patch_custom_workflow(
                    wf_data,
                    base_url=base_url,
                    ws_dir=ws_dir,
                    out_dir=out_dir,
                    mode=str(kwargs.get("mode") or ""),
                    prompt=str(prompt or kwargs.get("text") or ""),
                    negative_prompt=str(negative_prompt or kwargs.get("negative") or ""),
                    image_paths=imgs,
                    width=width,
                    height=height,
                    aspect_ratio=str(aspect_ratio or ""),
                    duration_sec=eff_dur,
                    seed=seed,
                    denoise=denoise,
                    overrides=overrides if isinstance(overrides, dict) else None,
                )
                from core.background_watcher import auto_heal_workflow_model_inputs
                await asyncio.to_thread(auto_heal_workflow_model_inputs, patched_wf, base_url)

                client_id = f"taligent_{uuid.uuid4().hex[:8]}"
                resp = await asyncio.to_thread(
                    _http_json, f"{base_url}/prompt", {"prompt": patched_wf, "client_id": client_id}, 15.0
                )
                pid = resp.get("prompt_id")
                if not pid:
                    return {"ok": False, "error": f"لم يُرجع ComfyUI معرف prompt_id: {resp}"}

                watcher = ComfyUIWatcherSubagent(
                    base_url=base_url,
                    prompt_id=pid,
                    client_id=client_id,
                    mode=f"custom:{wf_label}",
                    out_dir=out_dir,
                    used_prompt=used_prompt,
                    seed=int(seed) if seed is not None else 0,
                    bus_manager=getattr(_cb, "bus_manager", None),
                )
                return await watcher.watch(timeout_sec=wait_timeout)

            return {"ok": False, "error": f"إجراء ComfyUI غير معروف: {act}. الإجراءات المتاحة: status, list_models, inspect_workflow, queue_prompt, history, interrupt."}
        except Exception as e:
            return {"ok": False, "error": f"خطأ أثناء التواصل مع ComfyUI ({base_url}): {e}"}

    async def _comfyui_studio_run_handler(self, **kwargs: Any) -> Dict[str, Any]:
        """Execute ComfyUI generation natively through the dedicated async ComfyUIWatcherSubagent."""
        from core.background_watcher import run_comfyui_studio_watched
        return await run_comfyui_studio_watched(**kwargs)

    async def _comfyui_server_control_handler(self, action: str = "status", comfyui_dir: str = "", **kwargs: Any) -> Dict[str, Any]:
        """Check status, start headlessly in background, or stop the local ComfyUI server."""
        from core.background_watcher import control_comfyui_server
        return await control_comfyui_server(action=action, comfyui_dir=comfyui_dir, **kwargs)

    async def _whatsapp_notify_handler(
        self,
        phone: str = "",
        message: str = "",
        file_path: str = "",
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """Send an outbound WhatsApp notification message and/or local file to a phone number or JID."""
        import difflib
        import re
        from core.capabilities import capabilities
        from core.integrations import integrations_manager

        wm = getattr(self, "whatsapp_manager", None)
        if not wm or not getattr(wm, "connector", None):
            return {
                "ok": False,
                "error": "موصل واتساب غير مهيأ في هذه الجلسة. شغّل الخادم الرئيسي وتأكد من تفعيل واتساب في الإعدادات."
            }

        if not wm.connector.is_connected:
            try:
                await wm.start()
                for _ in range(8):
                    if wm.connector.is_connected:
                        break
                    await asyncio.sleep(0.5)
            except Exception:
                pass
        if not wm.connector.is_connected:
            return {
                "ok": False,
                "error": "واتساب غير متصل حالياً (Disconnected). افتح الإعدادات > واتساب وامسح رمز QR لتفعيل الاتصال."
            }

        raw_phone = str(
            phone or kwargs.get("to") or kwargs.get("recipient") or kwargs.get("number") or kwargs.get("chat_id") or ""
        ).strip()
        msg_text = str(
            message or kwargs.get("text") or kwargs.get("content") or kwargs.get("caption") or ""
        ).strip()
        raw_file = str(
            file_path or kwargs.get("file") or kwargs.get("image_path") or kwargs.get("path") or kwargs.get("media") or ""
        ).strip()

        # Normalize Arabic-Indic digits (٠-٩ / ۰-۹) to ASCII digits
        ar_digits = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
        raw_phone = raw_phone.translate(ar_digits)

        jid = ""
        if "@" in raw_phone:
            jid = raw_phone
        else:
            digits = re.sub(r"\D+", "", raw_phone)
            if len(digits) > 10 and digits.startswith("00"):
                digits = digits[2:]
            if digits:
                jid = f"{digits}@s.whatsapp.net"

        if not jid:
            return {
                "ok": False,
                "error": "لم يتم تحديد رقم واتساب للمستلم (phone). اسأل المستخدم أولاً عن رقم الواتساب الذي يريد الإرسال إليه بصيغة دولية مثل '+963...' أو '+49...' ولا تخمن أو ترسل لأي رقم افتراضي."
            }

        # Resolve optional local file attachment
        resolved_file: Optional[Path] = None
        if raw_file:
            clean_f = raw_file.replace("file:///", "").replace("file://", "")
            cand = Path(clean_f)
            if cand.exists() and cand.is_file():
                resolved_file = cand
            else:
                ws_dir = Path(capabilities.workspace_root) if capabilities.workspace_root else None
                search_dirs = [
                    d for d in (ws_dir, (ws_dir / "outputs") if ws_dir else None, integrations_manager.get_comfyui_output_dir())
                    if d and d.exists()
                ]
                for sd in search_dirs:
                    for try_p in (sd / clean_f, sd / cand.name):
                        if try_p.exists() and try_p.is_file():
                            resolved_file = try_p
                            break
                    if resolved_file:
                        break
                if not resolved_file:
                    pool = {f.name: f for sd in search_dirs for f in sd.iterdir() if f.is_file()}
                    if pool:
                        m = difflib.get_close_matches(cand.name, list(pool.keys()), n=1, cutoff=0.68)
                        if m:
                            resolved_file = pool[m[0]]

        try:
            if resolved_file and resolved_file.exists():
                res = await wm._send_file_to_whatsapp(
                    target_chat=jid,
                    file_path=str(resolved_file),
                    caption=msg_text or f"✅ TaliGent: {resolved_file.name}",
                )
                if not res.get("ok"):
                    return res
                return {
                    "ok": True,
                    "recipient": jid,
                    "file": str(resolved_file),
                    "output": f"تم إرسال الملف '{resolved_file.name}' والرسالة بنجاح إلى واتساب ({jid}).",
                }

            final_msg = msg_text or "✅ إشعار من TaliGent: اكتملت المهمة بنجاح."
            sent = await wm.connector.send_message(recipient=jid, content=final_msg)
            if not sent:
                return {"ok": False, "error": f"فشل إرسال رسالة واتساب إلى {jid} (تحقق من حالة الاتصال)."}
            return {
                "ok": True,
                "recipient": jid,
                "output": f"تم إرسال إشعار واتساب بنجاح إلى {jid}.",
            }
        except Exception as e:
            return {"ok": False, "error": f"خطأ أثناء الإرسال عبر واتساب إلى {jid}: {e}"}

    async def _search_brain_handler(
        self,
        query: str = "",
        error_text: str = "",
        limit: int = 3,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """Retrieve curated playbooks, tool recipes, or error recovery fixes from BrainDB on demand."""
        from core.brain_db import brain_db

        parts: List[str] = []
        q_clean = str(query or "").strip()
        e_clean = str(error_text or "").strip()
        lim = max(1, min(int(limit or 3), 6))
        if e_clean:
            err_fix = brain_db.find_error_fix(e_clean, limit=lim)
            if err_fix:
                parts.append(f"ERROR SOLUTIONS:\n{err_fix}")
        if q_clean:
            guide = brain_db.query_for_goal(q_clean, limit=lim)
            if guide:
                parts.append(guide)
        if not parts:
            return {"ok": True, "output": "No matching specialized playbook or error solution found in BrainDB."}
        return {"ok": True, "output": "\n\n".join(parts)}

    async def _taligent_self_control_handler(
        self,
        action: str = "describe_self",
        language: str = "",
        panel: str = "",
        name: str = "",
        command: str = "",
        args: Optional[List[str]] = None,
        url: str = "",
        enabled: Optional[bool] = None,
        base_url: str = "",
        output_dir: str = "",
        allow_read: Optional[bool] = None,
        allow_write: Optional[bool] = None,
        allow_edit: Optional[bool] = None,
        allow_delete: Optional[bool] = None,
        allow_system_read: Optional[bool] = None,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """Inspect TaliGent's own full capabilities/UI/settings or apply live self-configuration changes."""
        import core.bus as _cb
        from core.capabilities import capabilities
        from core.integrations import integrations_manager
        from core.strings import TALIGENT_SELF_MANUAL

        act = str(action or "describe_self").strip().lower()
        bm = getattr(_cb, "bus_manager", None)

        async def _bcast(payload: Dict[str, Any]) -> None:
            if bm and hasattr(bm, "broadcast_raw"):
                try:
                    await bm.broadcast_raw(payload)
                except Exception:
                    pass

        if act in ("describe_self", "help", "status", "info"):
            cfg = integrations_manager.load_config()
            live_state = {
                "workspace_root": capabilities.workspace_root,
                "ui_language": getattr(capabilities, "ui_language", "en") or "en",
                "capabilities": {
                    "mouse_enabled": bool(capabilities.mouse_enabled),
                    "vision_enabled": bool(capabilities.vision_enabled),
                },
                "security_scopes": {
                    "allow_read": bool(capabilities.allow_read),
                    "allow_write": bool(capabilities.allow_write),
                    "allow_edit": bool(capabilities.allow_edit),
                    "allow_delete": bool(capabilities.allow_delete),
                    "allow_system_read": bool(capabilities.allow_system_read),
                    "full_yolo": bool(capabilities.full_yolo),
                },
                "comfyui": cfg.get("comfyui", {}),
                "mcp": cfg.get("mcp", {}),
            }
            return {
                "ok": True,
                "output": f"{TALIGENT_SELF_MANUAL}\n\n=== LIVE CURRENT STATE ===\n{json.dumps(live_state, ensure_ascii=False, indent=2)}",
            }

        if act == "set_language":
            lang_code = str(language or kwargs.get("lang") or "").strip().lower()[:2]
            if lang_code not in ("ar", "en", "de"):
                return {"ok": False, "error": "Supported languages are 'ar', 'en', or 'de'."}
            setattr(capabilities, "ui_language", lang_code)
            await _bcast({"type": "ui_command", "command": "set_language", "language": lang_code})
            return {"ok": True, "output": f"Language switched live to '{lang_code}'."}

        if act == "open_panel":
            p_name = str(panel or kwargs.get("target") or "settings").strip().lower()
            if p_name not in ("settings", "history", "studio"):
                return {"ok": False, "error": "Supported panels are 'settings', 'history', or 'studio'."}
            await _bcast({"type": "ui_command", "command": "open_panel", "panel": p_name})
            return {"ok": True, "output": f"Opened UI panel '{p_name}'."}

        if act == "list_mcp_servers":
            from core.mcp_client import mcp_client_manager
            cfg = integrations_manager.load_config()
            payload = dict(cfg.get("mcp", {}))
            payload["active_loaded_tools"] = await asyncio.to_thread(mcp_client_manager.get_loaded_summary)
            return {"ok": True, "output": json.dumps(payload, ensure_ascii=False, indent=2)}

        if act == "add_mcp_server":
            from core.mcp_client import mcp_client_manager
            srv_name = str(name or "").strip()
            if not srv_name:
                return {"ok": False, "error": "Missing required MCP server 'name'."}
            cfg = integrations_manager.load_config()
            mcp_cfg = cfg.setdefault("mcp", {"enabled": True, "servers": []})
            servers = [s for s in (mcp_cfg.get("servers") or []) if isinstance(s, dict) and s.get("name") != srv_name]
            entry: Dict[str, Any] = {"name": srv_name, "enabled": True if enabled is None else bool(enabled)}
            if command:
                entry["transport"] = "stdio"
                entry["command"] = str(command).strip()
                entry["args"] = [str(a) for a in (args or [])]
            elif url:
                entry["transport"] = "http"
                entry["url"] = str(url).strip()
            else:
                return {"ok": False, "error": "Provide either 'command' (stdio) or 'url' (http/sse) for the MCP server."}
            servers.append(entry)
            mcp_cfg["enabled"] = True
            mcp_cfg["servers"] = servers
            saved = integrations_manager.save_config(cfg)
            await asyncio.to_thread(mcp_client_manager.refresh_servers, True)
            loaded_summary = await asyncio.to_thread(mcp_client_manager.get_loaded_summary)
            await _bcast({
                "type": "integrations_config_saved",
                "status": "ok",
                "config": saved,
                "comfyui_output_dir_resolved": str(integrations_manager.get_comfyui_output_dir()),
            })
            return {
                "ok": True,
                "output": (
                    f"MCP server '{srv_name}' saved and enabled:\n{json.dumps(entry, ensure_ascii=False, indent=2)}\n\n"
                    f"Live MCP tools now active in this session (no restart needed):\n{json.dumps(loaded_summary, ensure_ascii=False, indent=2)}"
                ),
            }

        if act == "remove_mcp_server":
            from core.mcp_client import mcp_client_manager
            srv_name = str(name or "").strip()
            if not srv_name:
                return {"ok": False, "error": "Missing MCP server 'name' to remove."}
            cfg = integrations_manager.load_config()
            mcp_cfg = cfg.setdefault("mcp", {"enabled": False, "servers": []})
            before = len(mcp_cfg.get("servers") or [])
            mcp_cfg["servers"] = [s for s in (mcp_cfg.get("servers") or []) if not (isinstance(s, dict) and s.get("name") == srv_name)]
            if len(mcp_cfg["servers"]) == before:
                return {"ok": False, "error": f"MCP server '{srv_name}' not found."}
            saved = integrations_manager.save_config(cfg)
            await asyncio.to_thread(mcp_client_manager.refresh_servers, True)
            await _bcast({
                "type": "integrations_config_saved",
                "status": "ok",
                "config": saved,
                "comfyui_output_dir_resolved": str(integrations_manager.get_comfyui_output_dir()),
            })
            return {"ok": True, "output": f"Removed MCP server '{srv_name}' and refreshed live MCP tools."}

        if act == "configure_comfyui":
            cfg = integrations_manager.load_config()
            c_cfg = cfg.setdefault("comfyui", {})
            if enabled is not None:
                c_cfg["enabled"] = bool(enabled)
            if base_url:
                c_cfg["base_url"] = str(base_url).strip().rstrip("/")
            if output_dir:
                c_cfg["output_dir"] = str(output_dir).strip()
            saved = integrations_manager.save_config(cfg)
            await _bcast({
                "type": "integrations_config_saved",
                "status": "ok",
                "config": saved,
                "comfyui_output_dir_resolved": str(integrations_manager.get_comfyui_output_dir()),
            })
            return {"ok": True, "output": f"ComfyUI config updated:\n{json.dumps(saved.get('comfyui'), ensure_ascii=False, indent=2)}"}

        if act == "set_security_scope":
            capabilities.set_security_scopes(
                allow_read=capabilities.allow_read if allow_read is None else bool(allow_read),
                allow_write=capabilities.allow_write if allow_write is None else bool(allow_write),
                allow_edit=capabilities.allow_edit if allow_edit is None else bool(allow_edit),
                allow_delete=capabilities.allow_delete if allow_delete is None else bool(allow_delete),
                allow_system_read=capabilities.allow_system_read if allow_system_read is None else bool(allow_system_read),
            )
            scopes_out = {
                "allow_read": capabilities.allow_read,
                "allow_write": capabilities.allow_write,
                "allow_edit": capabilities.allow_edit,
                "allow_delete": capabilities.allow_delete,
                "allow_system_read": capabilities.allow_system_read,
                "full_yolo": capabilities.full_yolo,
            }
            await _bcast({"type": "security_updated", "scopes": scopes_out})
            return {"ok": True, "output": f"Security scopes updated:\n{json.dumps(scopes_out, ensure_ascii=False, indent=2)}"}

        return {"ok": False, "error": f"Unknown taligent_self_control action: '{act}'."}

    async def _mcp_call_handler(
        self,
        action: str = "list_tools",
        server: str = "",
        tool: str = "",
        arguments: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """Connect to active MCP servers (including built-in Voice Studio), refresh tool lists, or call any MCP tool."""
        from core.mcp_client import mcp_client_manager
        act = str(action or "list_tools").strip().lower()
        if act == "refresh":
            srv_map = await asyncio.to_thread(mcp_client_manager.refresh_servers, True)
            summary = {k: [t.get("name") for t in v] for k, v in srv_map.items()}
            return {"ok": True, "output": json.dumps({"refreshed_servers": summary}, ensure_ascii=False, indent=2)}
        if act in ("list", "list_tools"):
            summary = await asyncio.to_thread(mcp_client_manager.get_loaded_summary)
            schemas = await asyncio.to_thread(mcp_client_manager.get_openai_tool_schemas, getattr(self, "disabled_tools", set()))
            return {
                "ok": True,
                "output": json.dumps({
                    "servers": summary,
                    "schemas": [sch.get("function", {}) for sch in schemas],
                }, ensure_ascii=False, indent=2),
            }
        if act in ("call", "call_tool"):
            srv = str(server or "").strip()
            tname = str(tool or "").strip()
            call_args = arguments if isinstance(arguments, dict) else (kwargs.get("args") if isinstance(kwargs.get("args"), dict) else {})
            if tname and not srv:
                res = await asyncio.to_thread(mcp_client_manager.call_prefixed_tool, tname, call_args)
                if res is not None:
                    return res
            if not srv or not tname:
                return {"ok": False, "error": "Provide both 'server' and 'tool' (or prefixed 'mcp__server__tool') for action='call_tool'."}
            return await asyncio.to_thread(mcp_client_manager.call_tool, srv, tname, call_args)
        return {"ok": False, "error": f"Unsupported mcp_call action '{act}'. Use list_tools, refresh, or call_tool."}

    async def _ffmpeg_studio_tool_handler(self, action: str = "probe", **kwargs: Any) -> Dict[str, Any]:
        """Native Windows-safe FFmpeg + Pillow media production studio."""
        from tools.media_studio import run_media_studio
        return await run_media_studio(action=action, **kwargs)

    async def _ltx_desktop_tool_handler(self, action: str = "status", **kwargs: Any) -> Dict[str, Any]:
        """Dedicated LTXDesktop discovery, launch, local API request, and LTX workflow scanner."""
        from tools.media_studio import run_ltx_desktop
        return await run_ltx_desktop(action=action, **kwargs)

    async def _creative_app_control_handler(self, app: str = "", action: str = "status", **kwargs: Any) -> Dict[str, Any]:
        """Zero-mouse programmatic control for Adobe Photoshop, Adobe Premiere Pro, and Blender."""
        from tools.creative_apps import run_creative_app_control
        return await run_creative_app_control(app=app, action=action, **kwargs)

    async def _comfyui_architect_handler(self, action: str = "inventory", **kwargs: Any) -> Dict[str, Any]:
        """Autonomous ComfyUI inventory, schema inspector & dynamic workflow architect (image, video, lipsync, voice_clone/TTS)."""
        from tools.comfy_architect import run_comfyui_architect
        return await run_comfyui_architect(action=action, **kwargs)

    async def _tts_studio_tool_handler(
        self,
        text: str = "",
        mode: str = "edge",
        voice: str = "",
        lang: str = "ar",
        output_path: str = "",
        speed: Optional[float] = None,
        temperature: Optional[float] = None,
        device: str = "auto",
        segments: Optional[List[Any]] = None,
        action: str = "synthesize",
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """Voice Studio bridge: action='synthesize'|'list_voices'|'health' (Edge TTS, ElevenLabs, Local XTTS v2)."""
        act = str(action or "synthesize").strip().lower()
        from core.mcp_client import mcp_client_manager

        if act in ("health", "status"):
            res = await asyncio.to_thread(mcp_client_manager.call_tool, "voice_studio", "voice_studio_health", {}, 30.0)
            if res.get("ok"):
                return res
            try:
                def _direct_health() -> Dict[str, Any]:
                    import voice_studio.server as vs
                    vs.ensure_dirs()
                    has_xtts = False
                    try:
                        from core.features import feature_manager
                        has_xtts = bool(feature_manager.is_enabled("voice_cloning_xtts"))
                    except Exception:
                        pass
                    return {
                        "ok": True,
                        "edge_tts": True,
                        "voice_cloning_xtts": has_xtts,
                        "elevenlabs_configured": bool(os.environ.get("ELEVENLABS_API_KEY")),
                    }
                h = await asyncio.to_thread(_direct_health)
                return {"ok": True, "output": json.dumps(h, ensure_ascii=False, indent=2), **h}
            except Exception as exc:
                return {"ok": False, "error": res.get("error") or f"Voice Studio health failed: {exc}"}

        if act in ("list_voices", "voices"):
            res = await asyncio.to_thread(mcp_client_manager.call_tool, "voice_studio", "list_voices", {}, 30.0)
            if res.get("ok"):
                return res
            try:
                def _direct_voices() -> Dict[str, Any]:
                    import voice_studio.server as vs
                    vs.ensure_dirs()
                    if hasattr(vs, "list_all_voices"):
                        data = vs.list_all_voices()
                    else:
                        data = {"edge_voices": getattr(vs, "EDGE_VOICES", []), "samples": []}
                    return {"ok": True, "voices": data}
                v = await asyncio.to_thread(_direct_voices)
                return {"ok": True, "output": json.dumps(v, ensure_ascii=False, indent=2), **v}
            except Exception as exc:
                return {"ok": False, "error": res.get("error") or f"Voice Studio list_voices failed: {exc}"}

        clean_text = str(text or "").strip()
        seg_list = segments if isinstance(segments, list) and segments else None
        if not clean_text and not seg_list:
            return {"ok": False, "error": "Provide either 'text' or 'segments' for TTS."}
        raw_mode = str(mode or kwargs.get("engine") or "edge").strip().lower()
        if raw_mode in ("clone", "xtts", "xtts_v2", "voice_clone", "local_clone"):
            engine = "clone"
        elif raw_mode in ("eleven", "elevenlabs"):
            engine = "elevenlabs"
        else:
            engine = "edge"

        out_p = str(output_path or "").strip()
        if out_p and not os.path.isabs(out_p):
            from core.capabilities import capabilities as _caps
            if _caps.workspace_root:
                out_p = os.path.normpath(os.path.join(_caps.workspace_root, out_p))

        payload: Dict[str, Any] = {
            "text": clean_text,
            "engine": engine,
            "lang": str(lang or "ar").strip() or "ar",
            "device": str(device or "auto").strip() or "auto",
        }
        if seg_list:
            payload["segments"] = seg_list
        if voice:
            payload["voice"] = str(voice).strip()
        if out_p:
            payload["output_path"] = out_p
        if speed is not None:
            payload["speed"] = float(speed)
        if temperature is not None:
            payload["temperature"] = float(temperature)

        res = await asyncio.to_thread(mcp_client_manager.call_tool, "voice_studio", "synthesize_speech", payload, 1800.0)
        if res.get("ok"):
            return res

        # Direct in-process fallback via voice_studio.server if MCP stdio failed
        try:
            def _direct_run() -> Dict[str, Any]:
                from voice_studio.server import ensure_dirs, run_synthesis
                ensure_dirs()
                item = run_synthesis(payload)
                out_d: Dict[str, Any] = {
                    "ok": True,
                    "audio_path": item.get("output_path") or item.get("audio_path"),
                    "engine": item.get("engine"),
                    "voice": item.get("voice_id"),
                    "size_bytes": item.get("size_bytes"),
                    "duration_ms": item.get("duration_ms"),
                }
                if item.get("segment_timings") is not None:
                    out_d["segment_timings"] = item.get("segment_timings")
                return out_d
            direct_item = await asyncio.to_thread(_direct_run)
            return {"ok": True, "output": json.dumps(direct_item, ensure_ascii=False, indent=2), **direct_item}
        except Exception as exc:
            return {"ok": False, "error": res.get("error") or f"Voice Studio TTS failed: {exc}"}

    @staticmethod
    def _schema(name: str, description: str, properties: Dict[str, Any], required: Optional[List[str]] = None) -> Dict[str, Any]:
        params: Dict[str, Any] = {"type": "object", "properties": properties}
        if required:
            params["required"] = list(required)
        return {
            "type": "function",
            "function": {
                "name": name,
                "description": description,
                "parameters": params,
            },
        }

    def get_openai_tool_schemas(
        self,
        domain: str = "general",
        include_gui: bool = False,
        include_vision: bool = False,
        allow_ffmpeg: bool = False,
        include_whatsapp: bool = False,
        mode: str = "worker",
        include_desktop: bool = False,
        include_web: bool = False,
        allow_tts: bool = False,
        include_skill_creator: bool = False,
    ) -> List[Dict[str, Any]]:
        """Build clean, deduplicated OpenAI function schemas filtered by mode ('planner'|'worker'|'direct'), domain, and permissions."""
        disabled = getattr(self, "disabled_tools", set())
        is_coding = (domain == "coding_app")
        need_desktop = bool(include_gui or include_desktop)
        need_web = bool(include_web or domain == "general")
        need_skills = bool(include_skill_creator)
        s = self._schema

        schemas: List[Dict[str, Any]] = []

        def _add(sch: Dict[str, Any]) -> None:
            tname = sch["function"]["name"]
            if tname not in disabled and (tname in self.tools or tname == "request_permission"):
                schemas.append(sch)

        # Read-only planning mode: workspace inspection + create_plan ONLY
        if mode == "planner":
            _add(s("list_dir", "List files and subdirectories in a folder.", {
                "path": {"type": "string", "description": "Directory path (relative or absolute)."},
                "max_depth": {"type": "integer", "description": "Max depth (default 2)."},
            }))
            _add(s("read_file", "Read a file from disk with line pagination.", {
                "path": {"type": "string", "description": "File path to read."},
                "start_line": {"type": "integer", "description": "1-based start line."},
                "end_line": {"type": "integer", "description": "Inclusive 1-based end line."},
            }, ["path"]))
            _add(s("search_files", "Search files by text or regex pattern (supports directory or single file).", {
                "pattern": {"type": "string"},
                "path": {"type": "string", "description": "Directory or single file path to search."},
                "file_pattern": {"type": "string"},
            }, ["pattern"]))
            _add(s("inspect_workspace_summary", "Summarize workspace stack, scripts, and files.", {
                "path": {"type": "string"},
            }))
            _add(s("create_plan", "Break a complex goal into 3-8 small, ordered, verifiable execution stages saved to .taligent/plan.json.", {
                "objective": {"type": "string", "description": "Concise overall project objective."},
                "rules": {"type": "array", "items": {"type": "string"}, "description": "Key technical constraints (stack, ports, commands)."},
                "tasks": {
                    "type": "array",
                    "description": "Ordered list of small verifiable stages.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "id": {"type": "string"},
                            "title": {"type": "string"},
                            "details": {"type": "string"},
                            "files": {"type": "array", "items": {"type": "string"}},
                            "verify": {"type": "string", "description": "Exact check command to prove stage completion."},
                        },
                        "required": ["id", "title", "details", "verify"],
                    },
                },
            }, ["objective", "tasks"]))
            return schemas

        # Core engineering & workspace tools (canonical names only — no duplicate aliases)
        _add(s("list_dir", "List files and folders in workspace.", {
            "path": {"type": "string"},
            "max_depth": {"type": "integer"},
        }))
        _add(s("read_file", "Read file lines (or .docx/.xlsx/.pdf/.zip/image).", {
            "path": {"type": "string"},
            "start_line": {"type": "integer"},
            "end_line": {"type": "integer"},
            "max_lines": {"type": "integer"},
        }, ["path"]))
        _add(s("write_file", "Create/overwrite file (checks .json/.py/.js syntax).", {
            "path": {"type": "string"},
            "content": {"type": "string"},
        }, ["path", "content"]))
        _add(s("replace_file_content", "Replace an exact text block in a file.", {
            "path": {"type": "string"},
            "target": {"type": "string"},
            "replacement": {"type": "string"},
        }, ["path", "target", "replacement"]))
        _add(s("search_files", "Regex/text search across workspace files or a single file.", {
            "pattern": {"type": "string"},
            "path": {"type": "string", "description": "Directory or single file path to search."},
            "file_pattern": {"type": "string"},
            "max_results": {"type": "integer"},
        }, ["pattern"]))
        _add(s("run_command", "Run Windows PowerShell command (use ';' not '&&').", {
            "command": {"type": "string"},
            "background": {"type": "boolean"},
            "timeout": {"type": "number"},
        }, ["command"]))
        _add(s("launch_app", "Open URL in browser or launch desktop app.", {
            "target": {"type": "string"},
            "args": {"type": "string"},
        }, ["target"]))
        if need_skills:
            _add(s("inspect_workspace_summary", "Summarize workspace stack, scripts, and files.", {
                "path": {"type": "string"},
            }))
        if is_coding:
            _add(s("verify_project_health", "Run build/syntax checks for project stack.", {
                "path": {"type": "string"},
            }))

        plan_props: Dict[str, Any] = {
            "action": {"type": "string", "enum": ["status", "set_plan", "update_step", "complete_step", "add_rule", "remove_rule", "clear"]},
            "objective": {"type": "string"},
            "tasks": {"type": "array", "items": {"type": "string"}},
            "step_id": {"type": "string"},
            "status": {"type": "string", "enum": ["pending", "in_progress", "done", "blocked"]},
            "notes": {"type": "string"},
            "rule": {"type": "string"},
        }
        if mode not in ("worker", "direct"):
            _add(s("project_plan", "Inspect/update .taligent/plan.json checklist & rules.", plan_props, ["action"]))

        if need_skills:
            _add(s("search_brain", "Query BrainDB playbooks or error fixes on demand.", {
                "query": {"type": "string"},
                "error_text": {"type": "string"},
                "limit": {"type": "integer"},
            }))
            _add(s("create_skill", "Write and hot-register a reusable custom Python tool when built-in tools lack specialized automation.", {
                "name": {"type": "string", "description": "Valid Python snake_case identifier."},
                "code": {"type": "string", "description": "Complete Python module defining def run(...) or def <name>(...)."},
                "description": {"type": "string", "description": "Short tool description."},
            }, ["name", "code"]))
        if need_web:
            _add(s("web_search", "Search the live web for documentation, APIs, news, or troubleshooting info.", {
                "query": {"type": "string"},
                "max_results": {"type": "integer"},
            }, ["query"]))
            _add(s("fetch_web_page", "Fetch clean text content of a web page by URL.", {
                "url": {"type": "string"},
            }, ["url"]))
        _add(s("inspect_image", "Load a local image (.png/.jpg/.webp) into vision for visual verification.", {
            "path": {"type": "string"},
        }, ["path"]))
        _add(s("taligent_self_control", "Inspect TaliGent's own full features/UI/settings or directly configure language, UI panels, MCP servers, ComfyUI, and security scopes.", {
            "action": {"type": "string", "enum": ["describe_self", "set_language", "open_panel", "list_mcp_servers", "add_mcp_server", "remove_mcp_server", "configure_comfyui", "set_security_scope"]},
            "language": {"type": "string", "enum": ["ar", "en", "de"]},
            "panel": {"type": "string", "enum": ["settings", "history", "studio"]},
            "name": {"type": "string"},
            "command": {"type": "string"},
            "args": {"type": "array", "items": {"type": "string"}},
            "url": {"type": "string"},
            "enabled": {"type": "boolean"},
            "base_url": {"type": "string"},
            "output_dir": {"type": "string"},
            "allow_read": {"type": "boolean"},
            "allow_write": {"type": "boolean"},
            "allow_edit": {"type": "boolean"},
            "allow_delete": {"type": "boolean"},
            "allow_system_read": {"type": "boolean"},
        }, ["action"]))
        if include_gui:
            _add(s("manage_window", "List (with monitor index), focus, maximize, minimize, restore, or close desktop windows.", {
                "title": {"type": "string"},
                "command": {"type": "string", "enum": ["focus", "maximize", "minimize", "restore", "close", "list"]},
            }))
            _add(s("read_page_source", "Inspect the active window or browser tab accessibility tree and control element_ids (supports optional search filter).", {
                "max_elements": {"type": "integer"},
                "title": {"type": "string"},
                "search": {"type": "string", "description": "Optional case-insensitive filter matching element name/type/automation_id."},
            }))
            _add(s("gui_batch", "PREFERRED FAST UI TOOL: Chain multiple desktop actions in 1 turn (focus, click, double_click, right_click, drag, paste, type, hotkey, set_value, select_file, scroll, wait, read_ui). Immediately interruptible by user steering.", {
                "window_title": {"type": "string"},
                "read_ui_after": {"type": "boolean"},
                "steps": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "action": {"type": "string", "enum": ["focus", "click", "double_click", "right_click", "drag", "paste", "type", "hotkey", "set_value", "select_file", "scroll", "wait", "read_ui"]},
                            "title": {"type": "string"},
                            "element_id": {"type": "string"},
                            "from_element": {"type": "string"},
                            "to_element": {"type": "string"},
                            "x": {"type": "integer"},
                            "y": {"type": "integer"},
                            "x1": {"type": "integer"},
                            "y1": {"type": "integer"},
                            "x2": {"type": "integer"},
                            "y2": {"type": "integer"},
                            "dy": {"type": "integer"},
                            "button": {"type": "string"},
                            "physical": {"type": "boolean"},
                            "text": {"type": "string"},
                            "value": {"type": "string"},
                            "file_path": {"type": "string"},
                            "dialog_title": {"type": "string"},
                            "keys": {"type": "array", "items": {"type": "string"}},
                            "seconds": {"type": "number"},
                            "search": {"type": "string"},
                        },
                        "required": ["action"],
                    },
                },
            }, ["steps"]))
            _add(s("select_file_in_dialog", "Enter a normalized Windows file path into an Open/Save dialog (#32770) and confirm it reliably.", {
                "file_path": {"type": "string"},
                "dialog_title": {"type": "string"},
                "timeout_sec": {"type": "number"},
            }, ["file_path"]))
            _add(s("invoke_element", "Programmatically click/activate a UI control or browser tab by element_id.", {
                "element_id": {"type": "string"},
            }, ["element_id"]))
            _add(s("set_element_value", "Programmatically enter text into a UI input field by element_id.", {
                "element_id": {"type": "string"},
                "value": {"type": "string"},
            }, ["element_id", "value"]))
            _add(s("manage_clipboard", "Read from or write to the Windows clipboard.", {
                "action": {"type": "string", "enum": ["read", "write"]},
                "text": {"type": "string"},
            }))
            _add(s("wait", "Pause execution briefly while a server or UI settles (immediately interruptible).", {
                "seconds": {"type": "number"},
            }))
            _add(s("click", "Click desktop coordinates, element_id, OR visible label text via target+window_title in 1 step (supports real physical double/right click).", {
                "x": {"type": "integer"},
                "y": {"type": "integer"},
                "button": {"type": "string", "enum": ["left", "right", "double", "middle"]},
                "element_id": {"type": "string"},
                "target": {"type": "string", "description": "Button/menu/tab label text to find and click in 1 shot (e.g. 'File', 'Import', 'Export')."},
                "window_title": {"type": "string", "description": "Optional window title substring when using 'target'."},
                "physical": {"type": "boolean"},
            }))
            _add(s("drag_and_drop", "Smooth multi-monitor Win32 SendInput drag between elements or coordinates (ideal for timelines).", {
                "from_element": {"type": "string"},
                "to_element": {"type": "string"},
                "x1": {"type": "integer"},
                "y1": {"type": "integer"},
                "x2": {"type": "integer"},
                "y2": {"type": "integer"},
                "duration": {"type": "number"},
            }))
            _add(s("scroll", "Scroll mouse wheel (optionally hovering over element_id or coordinates).", {
                "dy": {"type": "integer"},
                "x": {"type": "integer"},
                "y": {"type": "integer"},
                "element_id": {"type": "string"},
            }, ["dy"]))
            _add(s("move_mouse", "Move mouse cursor to screen coordinates.", {
                "x": {"type": "integer"},
                "y": {"type": "integer"},
            }, ["x", "y"]))
            _add(s("type_text", "Type text via keyboard into the focused control.", {
                "text": {"type": "string"},
            }, ["text"]))
            _add(s("hotkey", "Press keyboard shortcut keys (e.g. ['ctrl', 'l'] or ['enter']).", {
                "keys": {"type": "array", "items": {"type": "string"}},
            }, ["keys"]))
        if include_gui and not include_vision:
            _add(s("request_permission", "Request user permission for disabled hardware/screen capability (never needed for local file reads/inspect_image).", {
                "capability": {"type": "string", "enum": ["mouse", "vision", "read", "write", "edit", "delete"]},
                "reason": {"type": "string"},
            }, ["capability", "reason"]))
        if include_vision:
            _add(s("take_screenshot", "Capture an exact window (Monitor 1 or Monitor 2) or specific monitor with optional Set-of-Mark #id badges.", {
                "window_title": {"type": "string", "description": "Optional window title substring to crop cleanly across ANY monitor."},
                "monitor": {"type": "integer", "description": "0=auto/active window, 1=primary monitor, 2=second monitor."},
                "annotate": {"type": "boolean", "description": "Overlay numbered #id badges and global origin coordinates (default true)."},
            }))

        if not is_coding:
            _add(s("comfyui_architect", "AUTONOMOUS COMFYUI BRAIN: Discover ALL installed models & custom nodes (image, video, lipsync, voice_clone/TTS, music), inspect exact live /object_info node schemas, and dynamically BUILD + VALIDATE + RUN ComfyUI API workflows for LTX, Wan, Flux, Chatterbox/F5-TTS/CosyVoice voice cloning, and LatentSync/MuseTalk/Sonic lip-sync — without relying on external apps or MiniMax fallback.", {
                "action": {"type": "string", "enum": ["inventory", "inspect_node", "build_workflow", "build_and_run"]},
                "task": {"type": "string", "enum": ["t2i", "i2i", "t2v", "i2v", "lipsync", "voice_clone", "tts", "music"]},
                "engine": {"type": "string", "description": "Optional preferred family (ltx, wan, hunyuan, flux, chatterbox, f5_tts, latentsync, musetalk, sonic, etc.)."},
                "preferred_model": {"type": "string", "description": "Optional exact/partial model filename or node name."},
                "node_type": {"type": "string", "description": "Exact node class or search keyword for action='inspect_node'."},
                "prompt": {"type": "string"},
                "negative_prompt": {"type": "string"},
                "text": {"type": "string", "description": "Spoken script/dialogue text for voice_clone or tts."},
                "image_path": {"type": "string"},
                "video_path": {"type": "string"},
                "audio_path": {"type": "string", "description": "Reference voice sample (voice_clone) or speech audio (lipsync)."},
                "lang": {"type": "string"},
                "aspect_ratio": {"type": "string"},
                "width": {"type": "integer"},
                "height": {"type": "integer"},
                "duration_sec": {"type": "number"},
                "fps": {"type": "integer"},
                "steps": {"type": "integer"},
                "cfg": {"type": "number"},
                "seed": {"type": "integer"},
                "save_path": {"type": "string"},
                "output_dir": {"type": "string"},
                "comfyui_dir": {"type": "string"},
                "base_url": {"type": "string"},
                "overrides": {"type": "object"},
            }, ["action"]))
            _add(s("comfyui_studio_run", "Generate or animate images/videos via local ComfyUI with live watcher. ALWAYS pass workflow_path or engine when requesting LTX/Wan/custom workflow (never silently defaults to MiniMax).", {
                "mode": {"type": "string", "enum": ["t2i", "i2i", "character_sheet", "expression_sheet", "location_sheet", "t2v", "i2v"], "description": "t2i=new still image, i2i=edit image, i2v=animate image_path into VIDEO, t2v=text to VIDEO, character_sheet/expression_sheet/location_sheet=reference sheets."},
                "engine": {"type": "string", "enum": ["ltx", "wan", "hunyuan", "minimax", "flux", "sdxl", "custom"], "description": "Explicit engine/family to prevent wrong-model fallback."},
                "prompt": {"type": "string", "description": "Detailed visual/motion prompt strictly matching the project specification."},
                "image_path": {"type": "string", "description": "Path to reference image (.png/.jpg/.webp) required for i2v/i2i."},
                "audio_path": {"type": "string", "description": "Optional audio file path for lip-sync or audio-driven video workflows."},
                "workflow_path": {"type": "string", "description": "Path to workspace custom ComfyUI API JSON (e.g. comfy/video_ltx2_5_i2v.json)."},
                "output_dir": {"type": "string", "description": "Relative subfolder inside active workspace (e.g. outputs/day1)."},
                "aspect_ratio": {"type": "string", "description": "Aspect ratio such as '9:16' (vertical) or '16:9' (landscape) matching project specs."},
                "duration_sec": {"type": "number", "description": "Video length in seconds (for i2v/t2v)."},
                "width": {"type": "integer", "description": "Optional explicit pixel width."},
                "height": {"type": "integer", "description": "Optional explicit pixel height."},
                "overrides": {"type": "object"},
            }))
            _add(s("ltx_desktop_tool", "Dedicated bridge for LTXDesktop: status, launch, api_request, or list_workflows (never falls back to MiniMax).", {
                "action": {"type": "string", "enum": ["status", "launch", "api_request", "list_workflows"]},
                "base_url": {"type": "string"},
                "endpoint": {"type": "string"},
                "method": {"type": "string", "enum": ["GET", "POST", "PUT", "DELETE"]},
                "payload": {"type": "object"},
                "executable_path": {"type": "string"},
                "args": {"type": "array", "items": {"type": "string"}},
            }, ["action"]))
            _add(s("comfyui", "Query local ComfyUI API (status, capabilities, inspect_workflow, list_models, queue_prompt, history, interrupt).", {
                "action": {"type": "string", "enum": ["status", "list_models", "capabilities", "inspect_workflow", "queue_prompt", "history", "interrupt"]},
                "workflow_path": {"type": "string"},
                "prompt": {"type": "string"},
                "image_path": {"type": "string"},
                "output_dir": {"type": "string"},
                "overrides": {"type": "object"},
            }, ["action"]))
            _add(s("comfyui_server_control", "Check status, start headlessly in background, or stop local ComfyUI server.", {
                "action": {"type": "string", "enum": ["status", "start", "stop"]},
                "comfyui_dir": {"type": "string"},
            }, ["action"]))

        if allow_tts:
            _add(s("tts_studio_tool", "Voice Studio TTS & cloning bridge (action='synthesize'|'list_voices'|'health'; mode='clone'|'edge'|'elevenlabs').", {
                "action": {"type": "string", "enum": ["synthesize", "list_voices", "health"]},
                "text": {"type": "string"},
                "segments": {"type": "array", "items": {"type": "object"}, "description": "Optional multi-scene segments [{id, text, lang}] returning exact per-segment timestamps."},
                "output_path": {"type": "string"},
                "mode": {"type": "string", "enum": ["edge", "elevenlabs", "clone"]},
                "voice": {"type": "string", "description": "Voice ID or clone sample filename (e.g. 'default_arabic.wav')."},
                "lang": {"type": "string", "description": "Language code (ar, en, de, ...)."},
                "speed": {"type": "number"},
                "temperature": {"type": "number"},
                "device": {"type": "string", "enum": ["auto", "cuda", "cpu"]},
            }))

        if mode != "planner":
            _add(s("mcp_call", "List, refresh, or call any active MCP server tool (including built-in voice_studio MCP).", {
                "action": {"type": "string", "enum": ["list_tools", "call_tool", "refresh"]},
                "server": {"type": "string"},
                "tool": {"type": "string"},
                "arguments": {"type": "object"},
            }, ["action"]))
            _add(s("creative_app_control", "Zero-mouse programmatic control for Adobe Photoshop (COM/JSX), Adobe Premiere Pro (FCP7 XML timeline/.prproj/SRT/JSX), and Blender (headless bpy & live TCP bridge).", {
                "app": {"type": "string", "enum": ["photoshop", "premiere", "blender"]},
                "action": {"type": "string", "description": "Photoshop: status, launch, inspect_doc, create_doc, open_file, add_text_layer, place_image, modify_layer, export, run_jsx. Premiere: status, launch, inspect_project, build_timeline_xml, export_srt, generate_jsx. Blender: status, launch, inspect_scene, create_scene, render, export, run_bpy, install_live_bridge."},
                "file_path": {"type": "string"},
                "project_path": {"type": "string"},
                "blend_path": {"type": "string"},
                "image_path": {"type": "string"},
                "output_path": {"type": "string"},
                "sequence_name": {"type": "string"},
                "video_clips": {"type": "array", "items": {"type": "string"}},
                "audio_clips": {"type": "array", "items": {"type": "string"}},
                "captions": {"type": "array", "items": {"type": "object"}},
                "markers": {"type": "array", "items": {"type": "object"}},
                "text": {"type": "string"},
                "layer_name": {"type": "string"},
                "visible": {"type": "boolean"},
                "opacity": {"type": "number"},
                "color": {"type": "string"},
                "font_size": {"type": "integer"},
                "x": {"type": "integer"},
                "y": {"type": "integer"},
                "width": {"type": "integer"},
                "height": {"type": "integer"},
                "resolution": {"type": "integer"},
                "fps": {"type": "integer"},
                "object_type": {"type": "string"},
                "engine": {"type": "string"},
                "script": {"type": "string"},
                "script_path": {"type": "string"},
                "blender_path": {"type": "string"},
            }, ["app", "action"]))

        if allow_ffmpeg:
            _add(s("ffmpeg_studio_tool", "Native Windows-safe FFmpeg + Pillow media studio: analyze_video_style (5-layer pacing/motion/color/audio/filmstrip blueprint), apply_video_style (transfer blueprint to images/video), inspect_video (storyboard QA), detect_silence/remove_silence (frame-synced), animate_images (10 varied non-repeating camera motions), burn_subtitles/text_overlay (Arabic-RTL safe), stitch/transitions, mix_audio, lipsync_align, trim, reframe_vertical, extract_frame, probe.", {
                "action": {"type": "string", "enum": ["probe", "analyze_video_style", "apply_video_style", "inspect_video", "detect_silence", "remove_silence", "animate_images", "zoompan_broll", "burn_subtitles", "text_overlay", "kinetic_title", "stitch", "transitions", "mix_audio", "lipsync_align", "trim", "reframe_vertical", "extract_frame", "contact_sheet"]},
                "style_blueprint_path": {"type": "string", "description": "Path to *_style_blueprint.json produced by analyze_video_style."},
                "scene_threshold": {"type": "number", "description": "Scene cut sensitivity (0.08-0.85, default 0.28)."},
                "max_scenes": {"type": "integer"},
                "transcribe_audio": {"type": "boolean"},
                "inputs": {"type": "array", "items": {"type": "string"}},
                "video_path": {"type": "string"},
                "image_path": {"type": "string"},
                "audio_path": {"type": "string"},
                "bgm_path": {"type": "string"},
                "subtitles_path": {"type": "string"},
                "captions": {"type": "array", "items": {"type": "object"}},
                "text": {"type": "string"},
                "output_path": {"type": "string"},
                "output_dir": {"type": "string"},
                "motion": {"type": "string", "description": "'auto' (non-repeating variety) or push_in_center, pull_out_reveal, pan_left_to_right, pan_right_to_left, tilt_up_hero, tilt_down_establish, diagonal_push_tr, diagonal_pull_bl, gentle_drift_orbit, punch_in_focus."},
                "motions": {"type": "array", "items": {"type": "string"}},
                "transition": {"type": "string", "description": "'auto', 'none', 'fade', 'smoothleft', 'dissolve', 'smoothright', 'wipeleft', 'circleopen'."},
                "transition_duration": {"type": "number"},
                "duration_sec": {"type": "number"},
                "width": {"type": "integer"},
                "height": {"type": "integer"},
                "fps": {"type": "integer"},
                "silence_threshold": {"type": "string"},
                "silence_duration": {"type": "number"},
                "pad_sec": {"type": "number"},
                "position": {"type": "string", "enum": ["bottom", "top", "center", "lower_third"]},
                "font_size": {"type": "integer"},
                "start_sec": {"type": "number"},
                "end_sec": {"type": "number"},
                "bgm_volume": {"type": "number"},
                "ducking": {"type": "boolean"},
                "mode": {"type": "string"},
                "timestamp": {"type": "string"},
                "grid_cols": {"type": "integer"},
                "grid_rows": {"type": "integer"},
            }, ["action"]))

        if include_whatsapp:
            _add(s("whatsapp_notify", "Send a message or local file via WhatsApp to an explicit international phone number.", {
                "phone": {"type": "string"},
                "message": {"type": "string"},
                "file_path": {"type": "string"},
            }, ["phone", "message"]))

        # Include any user-created custom skills from skill_manager cleanly
        emitted_names = {item["function"]["name"] for item in schemas}
        blocked_skills = set()
        if is_coding:
            blocked_skills.update({
                "comfyui_studio_run", "prepare_comfyui_workflow", "tts_studio_tool",
                "comfyui", "comfyui_control", "comfyui_server_control",
            })
        if not allow_ffmpeg:
            blocked_skills.add("ffmpeg_studio_tool")
        if not allow_tts:
            blocked_skills.add("tts_studio_tool")
        if hasattr(self, "skill_manager"):
            for sk in self.skill_manager.list_skills():
                sk_name = str(sk.get("name") or "").strip()
                if not sk_name or sk_name in emitted_names or sk_name in disabled or sk_name not in self.tools:
                    continue
                if sk_name in blocked_skills:
                    continue
                emitted_names.add(sk_name)
                sk_desc = str(sk.get("description") or f"Custom skill: {sk_name}")
                sk_schema = sk.get("args_schema")
                props: Dict[str, Any] = {}
                if isinstance(sk_schema, dict) and sk_schema:
                    props = sk_schema.get("properties") if isinstance(sk_schema.get("properties"), dict) else sk_schema
                else:
                    try:
                        sig = inspect.signature(self.tools[sk_name])
                        for pname in sig.parameters:
                            if pname not in ("self", "kwargs", "args"):
                                props[pname] = {"type": "string"}
                    except Exception:
                        pass
                schemas.append(s(sk_name, sk_desc, props))

        # Append live MCP server tool schemas (built-in Voice Studio + user-added MCP servers)
        if mode != "planner":
            try:
                from core.mcp_client import mcp_client_manager
                for m_sch in mcp_client_manager.get_openai_tool_schemas(disabled=disabled):
                    m_name = str((m_sch.get("function") or {}).get("name") or "").strip()
                    if m_name and m_name not in emitted_names:
                        emitted_names.add(m_name)
                        schemas.append(m_sch)
            except Exception as exc:
                logger.debug(f"MCP schema injection skipped cleanly: {exc}")

        return schemas

# Global instance
tool_registry = None

def init_tools(config: AppConfig, freeze_controller: FreezeController):
    global tool_registry
    tool_registry = ToolRegistry(config, freeze_controller)
    return tool_registry
