import sys
import logging
from typing import List, Dict, Any, Optional

logger = logging.getLogger("WindowManager")

class WindowManager:
    """
    Native Windows management utility (EnumWindows, SetForegroundWindow, ShowWindow, Close).
    """
    @staticmethod
    def list_open_windows() -> List[Dict[str, Any]]:
        windows = []
        if sys.platform != "win32":
            return windows

        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32

        def enum_windows_callback(hwnd, lparam):
            if user32.IsWindowVisible(hwnd):
                length = user32.GetWindowTextLengthW(hwnd)
                if length > 0:
                    buff = ctypes.create_unicode_buffer(length + 1)
                    user32.GetWindowTextW(hwnd, buff, length + 1)
                    title = buff.value.strip()
                    # Filter out system desktop and our own overlays
                    ignored = {
                        "program manager", "windows input experience", "task switching",
                        "agentcursoroverlay", "taligent", "spotlight", "droplet", "screenglow"
                    }
                    if title and not any(ign in title.lower() for ign in ignored):
                        rect = wintypes.RECT()
                        user32.GetWindowRect(hwnd, ctypes.byref(rect))
                        w = rect.right - rect.left
                        h = rect.bottom - rect.top
                        if w > 80 and h > 80:
                            windows.append({
                                "hwnd": int(hwnd),
                                "title": title,
                                "bbox": [int(rect.left), int(rect.top), int(w), int(h)],
                                "is_minimized": bool(user32.IsIconic(hwnd))
                            })
            return True

        WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
        user32.EnumWindows(WNDENUMPROC(enum_windows_callback), 0)
        return windows

    @staticmethod
    def find_window(query: str) -> Optional[int]:
        query_lower = query.lower().strip()
        for win in WindowManager.list_open_windows():
            if query_lower in win["title"].lower():
                return win["hwnd"]
        return None

    @staticmethod
    def focus_window(query_or_hwnd: Any) -> bool:
        if sys.platform != "win32":
            return False
        import ctypes
        user32 = ctypes.windll.user32

        hwnd = query_or_hwnd if isinstance(query_or_hwnd, int) else WindowManager.find_window(str(query_or_hwnd))
        if not hwnd:
            return False

        # If minimized, restore first
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        else:
            user32.ShowWindow(hwnd, 5)  # SW_SHOW

        user32.SetForegroundWindow(hwnd)
        return True

    @staticmethod
    def manage_window(query_or_hwnd: Any, command: str = "focus") -> Dict[str, Any]:
        if sys.platform != "win32":
            return {"ok": False, "error": "Window management only supported on Windows"}
        import ctypes
        user32 = ctypes.windll.user32

        hwnd = query_or_hwnd if isinstance(query_or_hwnd, int) else WindowManager.find_window(str(query_or_hwnd))
        if not hwnd:
            return {"ok": False, "error": f"Window matching '{query_or_hwnd}' not found."}

        cmd = command.lower().strip()
        # SW_HIDE = 0, SW_SHOWNORMAL = 1, SW_SHOWMINIMIZED = 2, SW_MAXIMIZE = 3, SW_SHOW = 5, SW_MINIMIZE = 6, SW_RESTORE = 9
        if cmd == "maximize":
            user32.ShowWindow(hwnd, 3)
            user32.SetForegroundWindow(hwnd)
            return {"ok": True, "output": f"Window maximized."}
        elif cmd in ("minimize", "iconic"):
            user32.ShowWindow(hwnd, 6)
            return {"ok": True, "output": f"Window minimized."}
        elif cmd in ("restore", "normal"):
            user32.ShowWindow(hwnd, 9)
            user32.SetForegroundWindow(hwnd)
            return {"ok": True, "output": f"Window restored."}
        elif cmd in ("focus", "activate", "front"):
            WindowManager.focus_window(hwnd)
            return {"ok": True, "output": f"Window brought to foreground."}
        elif cmd in ("close", "exit"):
            # WM_CLOSE = 0x0010
            user32.PostMessageW(hwnd, 0x0010, 0, 0)
            return {"ok": True, "output": f"Sent close message to window."}
        else:
            return {"ok": False, "error": f"Unknown window command '{command}'"}

