import asyncio
import logging
from typing import Dict, Any, Optional

from core.calibration import calibration_manager
from core.ui_automation import ui_automation_manager
from tools.window_manager import WindowManager
from tools.clipboard_manager import ClipboardManager

logger = logging.getLogger("ControlPC")

class PCController:
    """
    Unified Master PC Control Interface for Autonomous Agent.
    Implements standard Computer-Use protocols:
    - Mouse Actions (click, move, drag, scroll, right_click, double_click)
    - Keyboard Actions (type, press_key, hotkey)
    - Programmatic Accessibility / DOM Actions (Zero Mouse: invoke_element, inspect_ui, set_element_value)
    - Window Management (list_windows, focus_window, manage_window)
    - Clipboard Management (read, write)
    - Screen Metrics & Calibration (get_screen_size, calibrate)
    """
    def __init__(self, mouse_controller, keyboard_controller, run_command_handler, launch_app_handler):
        self.mouse = mouse_controller
        self.keyboard = keyboard_controller
        self._run_command = run_command_handler
        self._launch_app = launch_app_handler

    async def execute_action(self, action: str, **kwargs) -> Dict[str, Any]:
        act = str(action or "").lower().strip()
        if not act:
            return {"ok": False, "error": "control_pc called without 'action' parameter."}

        logger.info(f"control_pc executing action: '{act}' with args: {kwargs}")

        # -------------------------------------------------------------
        # 1. Programmatic UI & DOM Actions (Zero Mouse, 100% Reliable)
        # -------------------------------------------------------------
        if act in ("invoke_element", "invoke", "programmatic_click"):
            elem_id = kwargs.get("element_id") or kwargs.get("id") or kwargs.get("name") or kwargs.get("target")
            if not elem_id:
                return {"ok": False, "error": "Missing 'element_id' for invoke_element."}
            return ui_automation_manager.invoke_element(elem_id)

        elif act in ("inspect_ui", "read_page_source", "read_ui_tree", "inspect"):
            max_elem = int(kwargs.get("max_elements", 35))
            summary = ui_automation_manager.format_ui_summary(max_elem)
            return {"ok": True, "output": summary}

        elif act in ("set_element_value", "input_value", "set_value"):
            elem_id = kwargs.get("element_id") or kwargs.get("id") or kwargs.get("name") or kwargs.get("target")
            val = kwargs.get("value") or kwargs.get("text") or ""
            if not elem_id:
                return {"ok": False, "error": "Missing 'element_id' for set_element_value."}
            return ui_automation_manager.set_element_value(elem_id, str(val))

        # -------------------------------------------------------------
        # 2. Hardware Mouse Actions (Calibrated Coordinate Control)
        # -------------------------------------------------------------
        elif act in ("click", "left_click"):
            # Check if element_id is specified: try programmatic invoke first!
            elem_id = kwargs.get("element_id") or kwargs.get("id")
            if elem_id:
                res = ui_automation_manager.invoke_element(elem_id)
                if res.get("ok"):
                    return res
                # If programmatic invoke not supported, fall back to center coords
                if "fallback_center" in res:
                    x, y = res["fallback_center"]
                    return await self._click(x, y, button=kwargs.get("button", "left"))

            x = kwargs.get("x")
            y = kwargs.get("y")
            button = str(kwargs.get("button", "left"))
            return await self._click(x, y, button=button)

        elif act in ("move_cursor", "move_mouse", "mouse_move"):
            x = kwargs.get("x")
            y = kwargs.get("y")
            duration = float(kwargs.get("duration", 0.2))
            if x is None or y is None:
                return {"ok": False, "error": "Missing x, y coordinates."}
            await self.mouse.move_to(int(x), int(y), duration=duration)
            return {"ok": True, "output": f"Moved cursor to ({x}, {y})"}

        elif act in ("right_click",):
            x = kwargs.get("x")
            y = kwargs.get("y")
            return await self._click(x, y, button="right")

        elif act in ("double_click",):
            x = kwargs.get("x")
            y = kwargs.get("y")
            return await self._click(x, y, button="double")

        elif act in ("drag", "drag_and_drop"):
            x1 = kwargs.get("x1")
            y1 = kwargs.get("y1")
            x2 = kwargs.get("x2")
            y2 = kwargs.get("y2")
            if x1 is None or y1 is None or x2 is None or y2 is None:
                return {"ok": False, "error": "Missing coordinates (x1, y1, x2, y2) for drag."}
            await self.mouse.drag(int(x1), int(y1), int(x2), int(y2))
            return {"ok": True, "output": f"Dragged from ({x1}, {y1}) to ({x2}, {y2})"}

        elif act in ("scroll", "mouse_scroll"):
            dy = kwargs.get("dy") or kwargs.get("clicks") or kwargs.get("delta") or 0
            await self.mouse.scroll(int(dy))
            return {"ok": True, "output": f"Scrolled mouse by {dy}"}

        # -------------------------------------------------------------
        # 3. Keyboard Actions
        # -------------------------------------------------------------
        elif act in ("type", "type_text", "write"):
            text = kwargs.get("text") or kwargs.get("value") or ""
            if not text:
                return {"ok": False, "error": "No text provided for typing."}
            await self.keyboard.type_text(str(text))
            return {"ok": True, "output": f"Typed text: {text}"}

        elif act in ("press_key", "key_press"):
            key = kwargs.get("key") or ""
            if not key:
                return {"ok": False, "error": "No key provided."}
            await self.keyboard.press_key(str(key))
            return {"ok": True, "output": f"Pressed key: {key}"}

        elif act in ("hotkey", "press_hotkey", "key_combination"):
            keys = kwargs.get("keys") or kwargs.get("key")
            if not keys:
                return {"ok": False, "error": "No keys provided for hotkey."}
            if isinstance(keys, str):
                keys = [k.strip() for k in keys.split("+") if k.strip()]
            await self.keyboard.press_hotkey(list(keys))
            return {"ok": True, "output": f"Pressed hotkey: {'+'.join(keys)}"}

        # -------------------------------------------------------------
        # 4. Window & Process Management
        # -------------------------------------------------------------
        elif act in ("list_windows", "windows"):
            wins = WindowManager.list_open_windows()
            win_summaries = [f"- [HWND: {w['hwnd']}] \"{w['title']}\" (Bounds: {w['bbox']})" for w in wins[:20]]
            out_str = "Open Windows:\n" + ("\n".join(win_summaries) if win_summaries else "None detected.")
            return {"ok": True, "output": out_str, "windows": wins}

        elif act in ("focus_window", "activate_window"):
            target = kwargs.get("title") or kwargs.get("window") or kwargs.get("hwnd")
            if not target:
                return {"ok": False, "error": "Missing window title or hwnd to focus."}
            ok = WindowManager.focus_window(target)
            return {"ok": ok, "output": f"Focused window '{target}'" if ok else f"Window '{target}' not found."}

        elif act in ("manage_window", "window_command"):
            target = kwargs.get("title") or kwargs.get("window") or kwargs.get("hwnd")
            cmd = kwargs.get("command") or kwargs.get("cmd") or "focus"
            return WindowManager.manage_window(target, str(cmd))

        # -------------------------------------------------------------
        # 5. Clipboard & Screen Info
        # -------------------------------------------------------------
        elif act in ("clipboard_read", "get_clipboard"):
            clip_text = ClipboardManager.get_text()
            return {"ok": True, "output": f"Clipboard content: \"{clip_text}\"", "clipboard": clip_text}

        elif act in ("clipboard_write", "set_clipboard"):
            text = kwargs.get("text") or kwargs.get("value") or ""
            ok = ClipboardManager.set_text(str(text))
            return {"ok": ok, "output": f"Clipboard updated ({len(text)} chars)." if ok else "Failed to update clipboard."}

        elif act in ("get_screen_size", "screen_metrics"):
            return {
                "ok": True,
                "output": f"Screen: {calibration_manager.screen_width}x{calibration_manager.screen_height}, Calibrated: {calibration_manager.is_calibrated}, DPI scale: {calibration_manager.dpi_scale:.2f}",
                "width": calibration_manager.screen_width,
                "height": calibration_manager.screen_height,
                "is_calibrated": calibration_manager.is_calibrated
            }

        elif act in ("get_cursor_position", "cursor_position"):
            pos = self.mouse.position
            return {"ok": True, "output": f"Current cursor position: {pos}", "x": pos[0], "y": pos[1]}

        elif act in ("wait", "sleep"):
            sec = float(kwargs.get("seconds", kwargs.get("duration", 1.0)))
            await asyncio.sleep(max(0.0, min(sec, 30.0)))
            return {"ok": True, "output": f"Waited {sec}s"}

        elif act in ("run_command", "powershell"):
            cmd = kwargs.get("command") or ""
            return await self._run_command(cmd)

        elif act in ("launch_app", "open_url"):
            tgt = kwargs.get("target") or kwargs.get("url") or ""
            return await self._launch_app(tgt)

        elif act in ("calibrate", "calibrate_screen"):
            cb = getattr(calibration_manager, "calibration_callback", None)
            if cb:
                res = cb()
                return {"ok": True, "output": "Calibration wizard launched on screen.", "result": res}
            return {"ok": True, "output": "Calibration triggered."}

        else:
            return {"ok": False, "error": f"Unknown action '{act}' in control_pc."}

    async def _click(self, x: Any, y: Any, button: str = "left") -> Dict[str, Any]:
        if x is None or y is None:
            # Click at current position
            pos = self.mouse.position
            x, y = pos[0], pos[1]
        await self.mouse.click(int(x), int(y), button=button)
        return {"ok": True, "output": f"Clicked {button} at ({x}, {y})"}

