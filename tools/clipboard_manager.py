import sys
import logging

logger = logging.getLogger("Clipboard")

class ClipboardManager:
    @staticmethod
    def get_text() -> str:
        if sys.platform == "win32":
            try:
                import ctypes
                from ctypes import wintypes
                user32 = ctypes.windll.user32
                kernel32 = ctypes.windll.kernel32

                CF_UNICODETEXT = 13
                if not user32.OpenClipboard(None):
                    return ""
                try:
                    h_clip = user32.GetClipboardData(CF_UNICODETEXT)
                    if not h_clip:
                        return ""
                    p_text = kernel32.GlobalLock(h_clip)
                    if not p_text:
                        return ""
                    try:
                        return ctypes.c_wchar_p(p_text).value or ""
                    finally:
                        kernel32.GlobalUnlock(h_clip)
                finally:
                    user32.CloseClipboard()
            except Exception as e:
                logger.debug(f"Failed to read clipboard: {e}")
        return ""

    @staticmethod
    def set_text(text: str) -> bool:
        if sys.platform == "win32":
            try:
                import ctypes
                user32 = ctypes.windll.user32
                kernel32 = ctypes.windll.kernel32

                CF_UNICODETEXT = 13
                GMEM_MOVEABLE = 0x0002

                unicode_bytes = (text + "\0").encode("utf-16le")
                size = len(unicode_bytes)

                h_mem = kernel32.GlobalAlloc(GMEM_MOVEABLE, size)
                if not h_mem:
                    return False
                p_mem = kernel32.GlobalLock(h_mem)
                if not p_mem:
                    kernel32.GlobalFree(h_mem)
                    return False

                ctypes.memmove(p_mem, unicode_bytes, size)
                kernel32.GlobalUnlock(h_mem)

                if not user32.OpenClipboard(None):
                    kernel32.GlobalFree(h_mem)
                    return False

                try:
                    user32.EmptyClipboard()
                    user32.SetClipboardData(CF_UNICODETEXT, h_mem)
                    return True
                finally:
                    user32.CloseClipboard()
            except Exception as e:
                logger.debug(f"Failed to set clipboard: {e}")
        return False

