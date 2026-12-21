import os
import sys
import time
import logging
from typing import List, Dict, Any, Optional, Tuple

logger = logging.getLogger("UIAutomation")

class UIElementNode:
    def __init__(
        self,
        elem_id: str,
        name: str,
        control_type: str,
        automation_id: str,
        patterns: List[str],
        bbox: List[int],
        center: Tuple[int, int],
        value: Optional[str] = None,
        control_ref: Any = None
    ):
        self.id = elem_id
        self.name = name
        self.control_type = control_type
        self.automation_id = automation_id
        self.patterns = patterns
        self.bbox = bbox
        self.center = center
        self.value = value
        self.control_ref = control_ref

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "type": self.control_type,
            "automation_id": self.automation_id,
            "patterns": self.patterns,
            "value": self.value,
            "bbox": self.bbox,
            "center": list(self.center)
        }


class UIAutomationManager:
    """
    Direct, programmatic UI inspection and execution engine via Windows UI Automation (UIA).
    Allows reading page/window trees and invoking buttons, links, and edits programmatically
    WITHOUT moving the physical mouse or taking screenshots.
    """
    _instance = None

    def __init__(self):
        self._uia_available = False
        self._auto = None
        self.cached_elements: Dict[str, UIElementNode] = {}
        self.latest_window_title: str = ""
        self._init_backend()

    @classmethod
    def get_instance(cls) -> "UIAutomationManager":
        if cls._instance is None:
            cls._instance = UIAutomationManager()
        return cls._instance

    def _init_backend(self):
        try:
            import uiautomation as auto
            self._auto = auto
            self._uia_available = True
            logger.info("UIAutomationManager backend loaded.")
        except Exception as e:
            logger.warning(f"UIAutomationManager backend unavailable: {e}")

    def get_target_window(self) -> Any:
        """Find the active target application window, ignoring our own overlays."""
        if not self._uia_available or not self._auto:
            return None
        try:
            fg = self._auto.GetForegroundControl()
            my_pid = os.getpid()
            ignored_names = {"taskbar", "program manager", "agentcursoroverlay", "spotlight", "droplet", "taligent"}

            if fg:
                pid = getattr(fg, "ProcessId", None)
                name = (getattr(fg, "Name", "") or "").strip().lower()
                if pid != my_pid and not any(ign in name for ign in ignored_names):
                    return fg

            root = self._auto.GetRootControl()
            if root:
                for win in root.GetChildren():
                    pid = getattr(win, "ProcessId", None)
                    if pid == my_pid:
                        continue
                    name = (getattr(win, "Name", "") or "").strip().lower()
                    if not name or any(ign in name for ign in ignored_names):
                        continue
                    rect = getattr(win, "BoundingRectangle", None)
                    if rect and rect.width() > 100 and rect.height() > 80:
                        return win
        except Exception as e:
            logger.debug(f"Error finding target window: {e}")
        return None

    def get_target_window_bounds(self, window_query: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Return {'title': str, 'rect': {'x': int, 'y': int, 'width': int, 'height': int}} of the controlled target window."""
        ignored_names = {"taskbar", "program manager", "agentcursoroverlay", "spotlight", "droplet", "taligent", "windows input experience"}
        try:
            if window_query:
                from tools.window_manager import WindowManager
                q_low = str(window_query).lower().strip()
                for w in WindowManager.list_open_windows():
                    t = (w.get("title") or "").strip()
                    if q_low in t.lower() and not any(ign in t.lower() for ign in ignored_names):
                        bbox = w.get("bbox") or [0, 0, 0, 0]
                        if len(bbox) == 4 and bbox[2] > 80 and bbox[3] > 80:
                            return {
                                "title": t,
                                "rect": {"x": int(bbox[0]), "y": int(bbox[1]), "width": int(bbox[2]), "height": int(bbox[3])}
                            }
            win = self.get_target_window()
            if win:
                rect = getattr(win, "BoundingRectangle", None)
                title = (getattr(win, "Name", "") or "").strip()
                if rect and rect.width() > 80 and rect.height() > 80:
                    return {
                        "title": title,
                        "rect": {
                            "x": int(rect.left),
                            "y": int(rect.top),
                            "width": int(rect.width()),
                            "height": int(rect.height())
                        }
                    }
            from tools.window_manager import WindowManager
            for w in WindowManager.list_open_windows():
                t = (w.get("title") or "").strip()
                if t and not any(ign in t.lower() for ign in ignored_names) and not w.get("is_minimized"):
                    bbox = w.get("bbox") or [0, 0, 0, 0]
                    if len(bbox) == 4 and bbox[2] > 80 and bbox[3] > 80:
                        return {
                            "title": t,
                            "rect": {"x": int(bbox[0]), "y": int(bbox[1]), "width": int(bbox[2]), "height": int(bbox[3])}
                        }
        except Exception as e:
            logger.debug(f"get_target_window_bounds error: {e}")
        return None

    def inspect_ui(self, max_elements: int = 50, window_title: Optional[str] = None, search: str = "", time_budget: float = 3.0) -> Dict[str, Any]:
        """
        Inspect the active application / browser window (or a specific window matching `window_title`).
        Includes a strict time budget so heavy Electron/Qt apps never stall, and optional `search` filter.
        """
        self.cached_elements.clear()
        if not self._uia_available or not self._auto:
            return {
                "ok": False,
                "error": "Windows UI Automation backend is not available.",
                "window": "Unknown",
                "elements": []
            }

        if window_title:
            try:
                from tools.window_manager import WindowManager
                WindowManager.focus_window(window_title)
            except Exception as e:
                logger.debug(f"Could not focus requested window '{window_title}': {e}")

        target_win = self.get_target_window()
        if not target_win:
            return {
                "ok": False,
                "error": "No accessible foreground window found.",
                "window": "None",
                "elements": []
            }

        win_title = getattr(target_win, "Name", "") or "Application Window"
        self.latest_window_title = win_title
        win_title_low = win_title.lower()
        is_browser = any(b in win_title_low for b in ("chrome", "edge", "brave", "firefox", "opera", "vivaldi"))
        search_low = str(search or "").strip().lower()
        t_deadline = time.monotonic() + max(0.4, min(8.0, float(time_budget or 3.0)))

        interactive_types = {
            "ButtonControl", "EditControl", "HyperlinkControl",
            "MenuItemControl", "TabItemControl", "ListItemControl",
            "CheckBoxControl", "RadioButtonControl", "ComboBoxControl",
            "DocumentControl", "CustomControl"
        }

        elements_list = []
        count = 0
        seen_keys = set()

        def _extract_node(c: Any, allow_text: bool = False) -> Optional[UIElementNode]:
            nonlocal count
            type_name = getattr(c, "ControlTypeName", "")
            if type_name not in interactive_types and not (allow_text and type_name == "TextControl"):
                return None

            name = (getattr(c, "Name", "") or "").strip()
            auto_id = (getattr(c, "AutomationId", "") or "").strip()

            if type_name == "CustomControl" and not name and not auto_id:
                return None

            rect = getattr(c, "BoundingRectangle", None)
            if not rect or rect.width() < 8 or rect.height() < 8:
                return None

            cx = int((rect.left + rect.right) / 2)
            cy = int((rect.top + rect.bottom) / 2)

            patterns = []
            value = None
            ctrl: Any = c
            try:
                if hasattr(ctrl, "GetInvokePattern") and ctrl.GetInvokePattern():
                    patterns.append("Invoke")
            except Exception:
                pass
            try:
                if hasattr(ctrl, "GetValuePattern") and ctrl.GetValuePattern():
                    patterns.append("Value")
                    value = ctrl.GetValuePattern().Value
            except Exception:
                pass
            try:
                if hasattr(ctrl, "GetTogglePattern") and ctrl.GetTogglePattern():
                    patterns.append("Toggle")
            except Exception:
                pass
            try:
                if hasattr(ctrl, "GetSelectionItemPattern") and ctrl.GetSelectionItemPattern():
                    patterns.append("Selection")
            except Exception:
                pass

            if type_name == "TextControl":
                txt = (name or str(value or "")).strip()
                if len(txt) < 3 or len(txt) > 300:
                    return None

            if search_low:
                hay = f"{name} {auto_id} {type_name} {value or ''}".lower()
                if search_low not in hay:
                    return None

            key = (name[:80], type_name, cx // 12, cy // 12)
            if key in seen_keys:
                return None
            seen_keys.add(key)

            count += 1
            clean_type = type_name.replace("Control", "")
            display_name = (name or str(value or "") or f"Unnamed {clean_type}")[:140]
            elem_node = UIElementNode(
                elem_id=str(count),
                name=display_name,
                control_type=clean_type,
                automation_id=auto_id,
                patterns=patterns,
                bbox=[int(rect.left), int(rect.top), int(rect.right), int(rect.bottom)],
                center=(cx, cy),
                value=str(value)[:200] if value else None,
                control_ref=c
            )
            self.cached_elements[str(count)] = elem_node
            elements_list.append(elem_node.to_dict())
            return elem_node

        try:
            doc_controls = []
            other_controls = []

            for c, depth in self._auto.WalkControl(target_win, maxDepth=9):
                if time.monotonic() > t_deadline:
                    break
                type_name = getattr(c, "ControlTypeName", "")
                if type_name == "DocumentControl":
                    doc_controls.append(c)
                    continue
                if is_browser:
                    # Always capture open Browser Tabs and Address Bar first
                    if type_name == "TabItemControl":
                        if count < max_elements:
                            _extract_node(c)
                        continue
                    if type_name == "EditControl" and count < 15:
                        _extract_node(c)
                        continue
                    other_controls.append(c)
                else:
                    if count < max_elements:
                        _extract_node(c)

            # For browsers, inspect inside the active Webpage DOM (DocumentControl) first!
            if is_browser and doc_controls:
                for doc in doc_controls[:2]:
                    if time.monotonic() > t_deadline:
                        break
                    _extract_node(doc)
                    for sub_c, sub_depth in self._auto.WalkControl(doc, maxDepth=12):
                        if count >= max_elements or time.monotonic() > t_deadline:
                            break
                        _extract_node(sub_c, allow_text=True)

            # Fill remaining slots if needed (skipping bookmark/extension clutter when DOM was already read)
            if is_browser and count < min(20, max_elements):
                for c in other_controls:
                    if count >= max_elements or time.monotonic() > t_deadline:
                        break
                    _extract_node(c)
        except Exception as e:
            logger.warning(f"Error inspecting UI controls: {e}")

        return {
            "ok": True,
            "window": win_title,
            "elements_count": len(elements_list),
            "elements": elements_list
        }

    def format_ui_summary(self, max_elements: int = 50, window_title: Optional[str] = None, search: str = "") -> str:
        """Format inspected elements + open desktop windows (with monitor index) into clean prompt grounding."""
        info = self.inspect_ui(max_elements=max_elements, window_title=window_title, search=search)
        lines = []
        try:
            from tools.window_manager import WindowManager
            open_wins = WindowManager.list_open_windows()
            if open_wins:
                win_strs = [f"\"{w['title']}\" (mon={w.get('monitor', 1)}, at {w['bbox'][0]},{w['bbox'][1]} {w['bbox'][2]}x{w['bbox'][3]})" for w in open_wins[:8]]
                lines.append("OPEN DESKTOP WINDOWS: " + " | ".join(win_strs))
        except Exception:
            pass

        if not info.get("ok"):
            lines.append(f"(Active Window: {info.get('window')}, No UIA controls detected)")
            return "\n".join(lines)

        hdr = f"=== ACTIVE WINDOW: \"{info['window']}\" ==="
        if search:
            hdr += f" (filter='{search}')"
        lines.append(hdr)
        lines.append("INTERACTIVE CONTROLS & PAGE ELEMENTS:")
        for el in info["elements"]:
            pat_str = f" [{','.join(el['patterns'])}]" if el["patterns"] else ""
            val_str = f" Value=\"{el['value']}\"" if el.get("value") and el.get("value") != el.get("name") else ""
            lines.append(f"- #{el['id']} [{el['type']}] \"{el['name']}\"{pat_str}{val_str} -> center: {el['center']}")
        lines.append(
            "\nTips: Use `gui_batch` to chain multiple fast UI actions in 1 turn; `select_file_in_dialog` for Open/Save dialogs; "
            "`click(element_id=..., button='double')` or `drag_and_drop` for ListItems/timelines; "
            "`take_screenshot(window_title='...', annotate=True)` to SEE any window on Monitor 1 or 2 with #id badges."
        )
        return "\n".join(lines)

    def get_element_center(self, identifier: Any) -> Optional[Tuple[int, int, str]]:
        """Resolve an element_id (or label substring) to exact physical (x, y, name) coordinates."""
        if not self.cached_elements:
            self.inspect_ui()
        node = self._resolve_node(identifier)
        if not node:
            self.inspect_ui()
            node = self._resolve_node(identifier)
        if not node:
            return None
        return (int(node.center[0]), int(node.center[1]), str(node.name))

    def find_element_by_name(self, query: str, window_title: str = "", time_budget: float = 1.5) -> Optional[Dict[str, Any]]:
        """Search a window for a control matching `query` (exact > starts-with > substring on interactive types)."""
        q = str(query or "").strip().lower()
        if not q:
            return None
        self.inspect_ui(max_elements=45, window_title=window_title or None, search=q, time_budget=time_budget)
        if not self.cached_elements:
            return None
        pref_types = {"Button", "MenuItem", "TabItem", "Hyperlink", "Edit", "ComboBox", "ListItem", "CheckBox"}
        best_node = None
        best_score = -1
        for node in self.cached_elements.values():
            nm = (node.name or "").strip().lower()
            aid = (node.automation_id or "").strip().lower()
            score = 0
            if nm == q or aid == q:
                score = 100
            elif nm.startswith(q) or aid.startswith(q):
                score = 70
            elif q in nm or q in aid:
                score = 40
            if node.control_type in pref_types:
                score += 15
            if score > best_score:
                best_score = score
                best_node = node
        return best_node.to_dict() if best_node else None

    def select_file_in_dialog(self, file_path: str, dialog_title: str = "Open", timeout_sec: float = 4.0) -> Dict[str, Any]:
        """Reliably enter a Windows file path into an Open/Save dialog (#32770) and confirm it."""
        if not self._uia_available or not self._auto:
            return {"ok": False, "error": "Windows UI Automation backend is not available."}
        win_path = os.path.normpath(str(file_path or "").strip().strip('"').strip("'"))
        if not win_path or not os.path.exists(win_path):
            return {"ok": False, "error": f"Target file does not exist on disk: '{win_path}'"}

        from tools.window_manager import WindowManager
        import ctypes
        user32 = ctypes.windll.user32

        dlg_titles = [dialog_title, "Open", "Save As", "Save", "Select File", "Import", "فتح", "حفظ"]
        dlg_hwnd = None
        for t in dlg_titles:
            if not t:
                continue
            h = WindowManager.find_window(t)
            if h:
                dlg_hwnd = h
                break
        if not dlg_hwnd:
            return {"ok": False, "error": f"No Open/Save file dialog window found (searched: {dlg_titles[:4]})."}

        WindowManager.focus_window(dlg_hwnd)
        time.sleep(0.15)
        dlg_ctrl = self._auto.ControlFromHandle(dlg_hwnd)
        if not dlg_ctrl:
            return {"ok": False, "error": "Could not attach UIAutomation to Open/Save dialog."}

        # Locate 'File name:' Edit control (standard Win32 AutomationId 1148 or Edit inside ComboBox)
        file_edit = None
        open_btn = None
        for c, _d in self._auto.WalkControl(dlg_ctrl, maxDepth=6):
            ct = getattr(c, "ControlTypeName", "")
            aid = (getattr(c, "AutomationId", "") or "").strip()
            nm = (getattr(c, "Name", "") or "").strip().lower()
            if ct == "EditControl" and (aid == "1148" or "file name" in nm or "اسم الملف" in nm):
                file_edit = c
            elif ct == "ButtonControl" and (aid == "1" or nm in ("open", "save", "select", "ok", "فتح", "حفظ")):
                open_btn = c
        if file_edit is None:
            # Fallback: pick last EditControl in dialog (typically File name box)
            edits = [c for c, _d in self._auto.WalkControl(dlg_ctrl, maxDepth=6) if getattr(c, "ControlTypeName", "") == "EditControl"]
            if edits:
                file_edit = edits[-1]
        if file_edit is None:
            return {"ok": False, "error": "Could not locate 'File name:' edit box inside Open/Save dialog."}

        set_ok = False
        try:
            pat = file_edit.GetValuePattern()
            if pat:
                pat.SetValue(win_path)
                set_ok = True
        except Exception:
            pass
        if not set_ok:
            try:
                from tools.clipboard_manager import ClipboardManager
                ClipboardManager.set_text(win_path)
                file_edit.SetFocus()
                time.sleep(0.08)
                self._auto.SendKeys("{Ctrl}a{Ctrl}v")
                set_ok = True
            except Exception as exc:
                return {"ok": False, "error": f"Failed setting file path in dialog: {exc}"}

        time.sleep(0.12)
        if open_btn is not None:
            try:
                inv = open_btn.GetInvokePattern()
                if inv:
                    inv.Invoke()
                else:
                    open_btn.Click(simulateMove=False)
            except Exception:
                self._auto.SendKeys("{Enter}")
        else:
            self._auto.SendKeys("{Enter}")

        # Verify dialog closed cleanly within timeout_sec
        deadline = time.monotonic() + max(1.0, float(timeout_sec or 4.0))
        while time.monotonic() < deadline:
            if not user32.IsWindow(dlg_hwnd) or not user32.IsWindowVisible(dlg_hwnd):
                return {"ok": True, "file_path": win_path, "output": f"Selected file and closed dialog cleanly: '{win_path}'"}
            time.sleep(0.15)
        return {
            "ok": False,
            "error": f"File path '{win_path}' was entered, but the Open/Save dialog stayed open (check if app rejects this extension or shows a modal prompt).",
        }

    def invoke_element(self, identifier: Any) -> Dict[str, Any]:
        """
        Programmatically trigger/invoke a button, link, or toggle without mouse movement.
        `identifier` can be element_id (e.g. '1', '2') or a label substring.
        """
        if not self.cached_elements:
            self.inspect_ui()

        target_node = self._resolve_node(identifier)
        if not target_node:
            # Re-inspect once and retry
            self.inspect_ui()
            target_node = self._resolve_node(identifier)

        if not target_node:
            return {
                "ok": False,
                "error": f"Element '{identifier}' not found in active window controls."
            }

        ctrl = target_node.control_ref
        if not ctrl:
            return {"ok": False, "error": f"Control reference for #{target_node.id} is invalid."}

        # 1. Try InvokePattern
        try:
            if hasattr(ctrl, "GetInvokePattern"):
                pat = ctrl.GetInvokePattern()
                if pat:
                    pat.Invoke()
                    return {
                        "ok": True,
                        "output": f"Successfully invoked #{target_node.id} '{target_node.name}' programmatically via InvokePattern (Zero Mouse)."
                    }
        except Exception as e:
            logger.debug(f"InvokePattern failed on #{target_node.id}: {e}")

        # 2. Try TogglePattern
        try:
            if hasattr(ctrl, "GetTogglePattern"):
                pat = ctrl.GetTogglePattern()
                if pat:
                    pat.Toggle()
                    return {
                        "ok": True,
                        "output": f"Successfully toggled #{target_node.id} '{target_node.name}' programmatically (Zero Mouse)."
                    }
        except Exception as e:
            logger.debug(f"TogglePattern failed on #{target_node.id}: {e}")

        # 3. Try SelectionItemPattern
        try:
            if hasattr(ctrl, "GetSelectionItemPattern"):
                pat = ctrl.GetSelectionItemPattern()
                if pat:
                    pat.Select()
                    return {
                        "ok": True,
                        "output": f"Successfully selected #{target_node.id} '{target_node.name}' programmatically (Zero Mouse)."
                    }
        except Exception as e:
            logger.debug(f"SelectionItemPattern failed on #{target_node.id}: {e}")

        # 4. Try LegacyIAccessiblePattern DoDefaultAction
        try:
            if hasattr(ctrl, "GetLegacyIAccessiblePattern"):
                pat = ctrl.GetLegacyIAccessiblePattern()
                if pat:
                    pat.DoDefaultAction()
                    extra_hint = ""
                    if target_node.control_type in ("ListItem", "TreeItem", "DataItem"):
                        extra_hint = (
                            f" (Note: single-selected {target_node.control_type} at center {target_node.center}. "
                            f"To open/add it to a timeline, use click(element_id='{target_node.id}', button='double') "
                            f"or drag_and_drop(from_element='{target_node.id}', to_x=..., to_y=...) — do NOT keep single-clicking it!)"
                        )
                    return {
                        "ok": True,
                        "output": f"Successfully triggered #{target_node.id} '{target_node.name}' via LegacyIAccessible DoDefaultAction.{extra_hint}"
                    }
        except Exception as e:
            logger.debug(f"LegacyIAccessible failed on #{target_node.id}: {e}")

        # 5. Programmatic Click via UIA Click method
        try:
            if hasattr(ctrl, "Click"):
                ctrl.Click(simulateMove=False)
                return {
                    "ok": True,
                    "output": f"Clicked #{target_node.id} '{target_node.name}' programmatically via UIA Direct Click."
                }
        except Exception as e:
            logger.debug(f"UIA Direct Click failed on #{target_node.id}: {e}")

        return {
            "ok": False,
            "error": f"Element #{target_node.id} '{target_node.name}' exists but does not support programmatic invocation.",
            "fallback_center": target_node.center
        }

    def set_element_value(self, identifier: Any, value: str) -> Dict[str, Any]:
        """
        Programmatically set the text value of an input/edit field without typing key by key.
        """
        if not self.cached_elements:
            self.inspect_ui()

        target_node = self._resolve_node(identifier)
        if not target_node:
            self.inspect_ui()
            target_node = self._resolve_node(identifier)

        if not target_node:
            return {
                "ok": False,
                "error": f"Input element '{identifier}' not found in active window controls."
            }

        ctrl = target_node.control_ref
        if not ctrl:
            return {"ok": False, "error": f"Control reference for #{target_node.id} is invalid."}

        # 1. Try ValuePattern
        try:
            if hasattr(ctrl, "GetValuePattern"):
                pat = ctrl.GetValuePattern()
                if pat:
                    pat.SetValue(str(value))
                    return {
                        "ok": True,
                        "output": f"Successfully set text value of #{target_node.id} '{target_node.name}' to \"{value}\" via ValuePattern."
                    }
        except Exception as e:
            logger.debug(f"ValuePattern failed on #{target_node.id}: {e}")

        # 2. Try LegacyIAccessible Value
        try:
            if hasattr(ctrl, "GetLegacyIAccessiblePattern"):
                pat = ctrl.GetLegacyIAccessiblePattern()
                if pat:
                    pat.SetValue(str(value))
                    return {
                        "ok": True,
                        "output": f"Successfully set text value of #{target_node.id} via LegacyIAccessible."
                    }
        except Exception as e:
            logger.debug(f"LegacyIAccessible SetValue failed: {e}")

        # 3. Focus and send text directly
        try:
            if hasattr(ctrl, "SetFocus"):
                ctrl.SetFocus()
            if hasattr(ctrl, "SendKeys"):
                ctrl.SendKeys(str(value))
                return {
                    "ok": True,
                    "output": f"Set focus and sent text to #{target_node.id} '{target_node.name}' successfully."
                }
        except Exception as e:
            logger.debug(f"SetFocus/SendKeys failed: {e}")

        return {
            "ok": False,
            "error": f"Failed to programmatically set value for #{target_node.id} '{target_node.name}'."
        }

    def _resolve_node(self, identifier: Any) -> Optional[UIElementNode]:
        ident_str = str(identifier).lstrip("#").strip().lower()
        # Direct ID match
        if ident_str in self.cached_elements:
            return self.cached_elements[ident_str]
        
        # Match by name or automationId
        for node in self.cached_elements.values():
            if node.name.lower() == ident_str or node.automation_id.lower() == ident_str:
                return node
            if ident_str in node.name.lower():
                return node
        return None

ui_automation_manager = UIAutomationManager.get_instance()

