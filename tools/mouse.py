import asyncio
import logging
from typing import List, Optional, Tuple, Any
from core.state import FreezeController
from pynput.mouse import Controller as PynputMouseController, Button

import math
import sys

# Ensure Per-Monitor DPI Awareness on Windows so physical pixel coordinates match 1:1
if sys.platform == "win32":
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            import ctypes
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

logger = logging.getLogger("Tool_Mouse")

# Win32 Structures for SendInput
if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    class POINT(ctypes.Structure):
        _fields_ = [('x', wintypes.LONG), ('y', wintypes.LONG)]

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [
            ('dx', wintypes.LONG),
            ('dy', wintypes.LONG),
            ('mouseData', wintypes.DWORD),
            ('dwFlags', wintypes.DWORD),
            ('time', wintypes.DWORD),
            ('dwExtraInfo', ctypes.POINTER(wintypes.ULONG))
        ]

    class INPUT(ctypes.Structure):
        class _INPUT(ctypes.Union):
            _fields_ = [('mi', MOUSEINPUT)]
        _anonymous_ = ('_input',)
        _fields_ = [('type', wintypes.DWORD), ('_input', _INPUT)]

def _ensure_desktop_attached():
    """Ensure the current calling thread is attached to the active input desktop with full hardware control."""
    if sys.platform == "win32":
        try:
            import ctypes
            user32 = ctypes.windll.user32
            h_desk = user32.OpenInputDesktop(0, False, 0x01FF)
            if h_desk:
                user32.SetThreadDesktop(h_desk)
        except Exception:
            pass


class MouseController:
    """
    Production-grade mouse control for Windows and multi-platform.
    Uses Win32 SendInput & SetCursorPos with active desktop permission binding,
    smooth cosine easing interpolation, primary monitor clamping, and pynput fallback.
    """
    def __init__(self, freeze_controller: FreezeController):
        self.freeze = freeze_controller
        self.mouse = PynputMouseController()
        self.last_set_position: Optional[Tuple[int, int]] = None
        self._moving_count = 0

    @property
    def is_moving(self) -> bool:
        return self._moving_count > 0

    @property
    def position(self) -> Tuple[int, int]:
        if sys.platform == "win32":
            try:
                _ensure_desktop_attached()
                import ctypes
                pt = POINT()
                if ctypes.windll.user32.GetCursorPos(ctypes.byref(pt)):
                    return int(pt.x), int(pt.y)
            except Exception:
                pass
        try:
            pos = self.mouse.position
            if pos is not None:
                return int(pos[0]), int(pos[1])
        except Exception:
            pass
        return self.last_set_position or (0, 0)

    def _set_position(self, x: int, y: int):
        from core.calibration import calibration_manager
        min_x, min_y, max_x, max_y = calibration_manager.get_virtual_bounds()
        cx = max(min_x, min(max_x, int(x)))
        cy = max(min_y, min(max_y, int(y)))
        self.last_set_position = (cx, cy)

        if sys.platform == "win32":
            try:
                _ensure_desktop_attached()
                import ctypes
                user32 = ctypes.windll.user32
                user32.SetCursorPos(cx, cy)

                # SendInput absolute move across virtual desktop (multi-monitor aware)
                vx = calibration_manager.virtual_left
                vy = calibration_manager.virtual_top
                vw = max(1, calibration_manager.virtual_width - 1)
                vh = max(1, calibration_manager.virtual_height - 1)
                inp = INPUT()
                inp.type = 0  # INPUT_MOUSE
                inp.mi.dx = int((cx - vx) * 65535 / vw)
                inp.mi.dy = int((cy - vy) * 65535 / vh)
                inp.mi.dwFlags = 0x0001 | 0x8000 | 0x4000  # MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK
                user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))
            except Exception as e:
                logger.debug(f"Win32 mouse set_pos error: {e}")

        try:
            self.mouse.position = (cx, cy)
        except Exception:
            pass

    async def move_to(self, x: int, y: int, duration: float = 0.04):
        if self.freeze.is_frozen:
            raise RuntimeError("Agent is frozen by user")

        from core.calibration import calibration_manager
        target_x, target_y = calibration_manager.map_coordinates(float(x), float(y))

        start_x, start_y = (float(v) for v in self.position)
        dist = math.hypot(target_x - start_x, target_y - start_y)

        if dist < 6 or duration <= 0.02:
            self._set_position(target_x, target_y)
            return

        self._moving_count += 1
        try:
            # Fast snappy cosine easing (max 3 steps — smooth without wasting seconds)
            steps = 3 if dist > 80 else 2
            step_delay = max(0.008, duration / steps)

            for i in range(1, steps + 1):
                if self.freeze.is_frozen:
                    raise RuntimeError("Agent is frozen by user")
                t = i / steps
                eased = 0.5 * (1.0 - math.cos(math.pi * t))
                curr_x = int(round(start_x + (float(target_x) - start_x) * eased))
                curr_y = int(round(start_y + (float(target_y) - start_y) * eased))
                self._set_position(curr_x, curr_y)
                await asyncio.sleep(step_delay)
            self._set_position(target_x, target_y)
            logger.info(f"Hardware moved mouse to ({target_x}, {target_y})")
        finally:
            self._moving_count -= 1

    async def click(self, x: int, y: int, button: str = "left"):
        if self.freeze.is_frozen:
            raise RuntimeError("Agent is frozen by user")

        self._moving_count += 1
        try:
            # Snappy positioning over target
            await self.move_to(x, y, duration=0.03)
            await asyncio.sleep(0.015)

            btn_str = str(button).lower().strip()
            is_right = btn_str in ("right", "secondary")
            is_double = btn_str in ("double", "2")
            is_middle = btn_str in ("middle", "center")

            clicked_ok = False
            if sys.platform == "win32":
                try:
                    _ensure_desktop_attached()
                    import ctypes
                    user32 = ctypes.windll.user32

                    if is_middle:
                        down_flag, up_flag = 0x0020, 0x0040
                    elif is_right:
                        down_flag, up_flag = 0x0008, 0x0010
                    else:
                        down_flag, up_flag = 0x0002, 0x0004

                    inp_down = INPUT()
                    inp_down.type = 0
                    inp_down.mi.dwFlags = down_flag

                    inp_up = INPUT()
                    inp_up.type = 0
                    inp_up.mi.dwFlags = up_flag

                    user32.SendInput(1, ctypes.byref(inp_down), ctypes.sizeof(INPUT))
                    await asyncio.sleep(0.015)
                    user32.SendInput(1, ctypes.byref(inp_up), ctypes.sizeof(INPUT))

                    if is_double:
                        await asyncio.sleep(0.045)
                        user32.SendInput(1, ctypes.byref(inp_down), ctypes.sizeof(INPUT))
                        await asyncio.sleep(0.015)
                        user32.SendInput(1, ctypes.byref(inp_up), ctypes.sizeof(INPUT))

                    clicked_ok = True
                except Exception as e:
                    logger.debug(f"SendInput click error: {e}")

            if not clicked_ok:
                button_obj = Button.middle if is_middle else (Button.right if is_right else Button.left)
                click_count = 2 if is_double else 1
                self.mouse.click(button_obj, click_count)

            logger.info(f"Hardware click '{button}' executed cleanly at ({x}, {y})")
        finally:
            self._moving_count -= 1

    async def drag(self, x1: int, y1: int, x2: int, y2: int, duration: float = 0.18):
        if self.freeze.is_frozen:
            raise RuntimeError("Agent is frozen by user")

        from core.calibration import calibration_manager
        sx, sy = calibration_manager.map_coordinates(float(x1), float(y1))
        ex, ey = calibration_manager.map_coordinates(float(x2), float(y2))

        self._moving_count += 1
        try:
            self._set_position(sx, sy)
            await asyncio.sleep(0.03)

            dragged_ok = False
            if sys.platform == "win32":
                try:
                    _ensure_desktop_attached()
                    import ctypes
                    user32 = ctypes.windll.user32
                    vx = calibration_manager.virtual_left
                    vy = calibration_manager.virtual_top
                    vw = max(1, calibration_manager.virtual_width - 1)
                    vh = max(1, calibration_manager.virtual_height - 1)

                    down = INPUT()
                    down.type = 0
                    down.mi.dwFlags = 0x0002  # MOUSEEVENTF_LEFTDOWN
                    user32.SendInput(1, ctypes.byref(down), ctypes.sizeof(INPUT))
                    await asyncio.sleep(0.04)

                    steps = 8
                    step_delay = max(0.012, float(duration or 0.18) / steps)
                    for i in range(1, steps + 1):
                        if self.freeze.is_frozen:
                            break
                        t = i / steps
                        eased = 0.5 * (1.0 - math.cos(math.pi * t))
                        cx = int(round(sx + (ex - sx) * eased))
                        cy = int(round(sy + (ey - sy) * eased))
                        self.last_set_position = (cx, cy)
                        mv = INPUT()
                        mv.type = 0
                        mv.mi.dx = int((cx - vx) * 65535 / vw)
                        mv.mi.dy = int((cy - vy) * 65535 / vh)
                        mv.mi.dwFlags = 0x0001 | 0x8000 | 0x4000
                        user32.SetCursorPos(cx, cy)
                        user32.SendInput(1, ctypes.byref(mv), ctypes.sizeof(INPUT))
                        await asyncio.sleep(step_delay)

                    await asyncio.sleep(0.03)
                    up = INPUT()
                    up.type = 0
                    up.mi.dwFlags = 0x0004  # MOUSEEVENTF_LEFTUP
                    user32.SendInput(1, ctypes.byref(up), ctypes.sizeof(INPUT))
                    dragged_ok = True
                except Exception as e:
                    logger.debug(f"Win32 SendInput drag error: {e}")

            if not dragged_ok:
                await self.move_to(sx, sy, duration=0.05)
                self.mouse.press(Button.left)
                await asyncio.sleep(0.05)
                await self.move_to(ex, ey, duration=max(0.12, float(duration or 0.18)))
                await asyncio.sleep(0.04)
                self.mouse.release(Button.left)
            logger.info(f"Dragged from ({sx}, {sy}) to ({ex}, {ey})")
        finally:
            self._moving_count -= 1

    async def scroll(self, dy: int):
        if self.freeze.is_frozen:
            raise RuntimeError("Agent is frozen by user")
        self.mouse.scroll(0, int(dy))
        logger.info(f"Scrolled by {dy}")