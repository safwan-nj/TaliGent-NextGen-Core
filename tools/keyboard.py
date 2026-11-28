import sys
import asyncio
import logging
from typing import List, Union
from core.state import FreezeController
from pynput.keyboard import Controller as _Controller, Key

logger = logging.getLogger("Tool_Keyboard")

# Map human/LLM key names to pynput special keys. pynput only accepts
# single characters as plain strings – 'ctrl', 'enter', 'win' must be Key.*.
_KEY_ALIASES = {
    "ctrl": Key.ctrl, "control": Key.ctrl, "lctrl": Key.ctrl_l, "rctrl": Key.ctrl_r,
    "alt": Key.alt, "lalt": Key.alt_l, "ralt": Key.alt_r, "altgr": Key.alt_gr,
    "shift": Key.shift, "lshift": Key.shift_l, "rshift": Key.shift_r,
    "win": Key.cmd, "windows": Key.cmd, "super": Key.cmd, "cmd": Key.cmd, "meta": Key.cmd,
    "enter": Key.enter, "return": Key.enter,
    "esc": Key.esc, "escape": Key.esc,
    "tab": Key.tab, "space": Key.space, "backspace": Key.backspace,
    "delete": Key.delete, "del": Key.delete, "insert": Key.insert,
    "home": Key.home, "end": Key.end, "pageup": Key.page_up, "pagedown": Key.page_down,
    "up": Key.up, "down": Key.down, "left": Key.left, "right": Key.right,
    "capslock": Key.caps_lock, "printscreen": Key.print_screen,
    **{f"f{i}": getattr(Key, f"f{i}") for i in range(1, 13)},
}


def resolve_key(name: str) -> Union[Key, str]:
    key = str(name).strip()
    lowered = key.lower()
    if lowered in _KEY_ALIASES:
        return _KEY_ALIASES[lowered]
    if len(key) == 1:
        return lowered
    raise ValueError(f"Unknown key name: '{name}'")


class KeyboardController:
    """
    Production-ready keyboard control using pynput for cross-platform compatibility.
    """
    def __init__(self, freeze_controller: FreezeController):
        self.freeze = freeze_controller
        self.keyboard: _Controller = _Controller()

    async def type_text(self, text: str, interval: float = 0.005):
        if not text:
            return
        if self.freeze.is_frozen:
            raise RuntimeError("Agent is frozen by user")

        # Fast Instant Paste for strings > 3 chars (perfect for Arabic and long URLs)
        if len(text) > 3 and sys.platform == "win32":
            try:
                from tools.clipboard_manager import ClipboardManager
                ClipboardManager.set_text(text)
                await self.press_hotkey(["ctrl", "v"])
                logger.info(f"Instantly pasted text via clipboard: {text[:60]}")
                return
            except Exception as e:
                logger.debug(f"Clipboard paste fallback to typing: {e}")

        for char in text:
            if self.freeze.is_frozen:
                raise RuntimeError("Agent is frozen by user")
            self.keyboard.type(char)
            if interval > 0:
                await asyncio.sleep(interval)
        logger.info(f"Typed text: {text}")

    async def press_key(self, key: str):
        if self.freeze.is_frozen:
            raise RuntimeError("Agent is frozen by user")
        
        logger.info(f"Pressing key: {key}")
        k = resolve_key(key)
        self.keyboard.press(k)
        await asyncio.sleep(0.05)
        self.keyboard.release(k)

    async def press_hotkey(self, keys: List[str]):
        if self.freeze.is_frozen:
            raise RuntimeError("Agent is frozen by user")
        
        resolved = [resolve_key(k) for k in keys]  # validate before pressing anything
        logger.info(f"Pressing hotkey: {'+'.join(keys)}")
        pressed = []
        try:
            for k in resolved:
                self.keyboard.press(k)
                pressed.append(k)
                await asyncio.sleep(0.03)
            await asyncio.sleep(0.1)
        finally:
            # Always release, even on error, so no key stays stuck down.
            for k in reversed(pressed):
                self.keyboard.release(k)

    async def release_all(self):
        logger.info("Releasing all keys.")
        for mod in (Key.ctrl, Key.alt, Key.shift, Key.cmd):
            try:
                self.keyboard.release(mod)
            except Exception:
                pass