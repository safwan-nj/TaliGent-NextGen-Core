import os
import sys
import logging
from typing import Optional, List, Tuple, Dict, Any
import cv2
import numpy as np

from core.messages import Element

logger = logging.getLogger("Detector")

# Ensure DPI Awareness on Windows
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

class Detector:
    """
    Hybrid UI element and window geometry detector:
    1. Identifies the active target application window and its exact screen bounds (maximized or non-maximized).
    2. Deeply queries Windows UI Automation (UIA) to discover real controls (buttons, links, edits) with ground-truth coordinates.
    3. Scopes visual fallback contour detection strictly within the target window boundary.
    """
    def __init__(self, weights_path: Optional[str] = None, conf: float = 0.3):
        self.weights_path = weights_path
        self.conf = conf
        self._uia_available = False
        self.latest_window_info: Optional[Dict[str, Any]] = None
        try:
            import uiautomation as auto
            self._auto = auto
            self._uia_available = True
            logger.info("UI Automation (UIA) backend initialized.")
        except Exception as e:
            logger.warning(f"UIA unavailable: {e}")

    def get_target_window(self) -> Any:
        """Find the active/topmost user application window, ignoring our own overlays and shell panes."""
        if not self._uia_available:
            return None
        try:
            root = self._auto.GetRootControl()
            if not root:
                return None
            
            my_pid = os.getpid()
            ignored_names = {"taskbar", "program manager", "agentcursoroverlay", "spotlight", "droplet"}

            for win in root.GetChildren():
                try:
                    # Ignore our own process windows
                    if getattr(win, "ProcessId", None) == my_pid:
                        continue
                    name = (getattr(win, "Name", "") or "").strip().lower()
                    if not name or any(ign in name for ign in ignored_names):
                        continue
                    if "taligent" in name:
                        continue
                    
                    rect = getattr(win, "BoundingRectangle", None)
                    if rect and rect.width() > 120 and rect.height() > 100:
                        # Ensure window is visible on primary display
                        if rect.right > 0 and rect.bottom > 0:
                            return win
                except Exception:
                    continue
        except Exception as e:
            logger.debug(f"Error resolving target window: {e}")
        return None

    def detect_with_window_info(self, frame: Optional[np.ndarray] = None) -> Tuple[List[Element], Optional[Dict[str, Any]]]:
        """Detect interactive UI components along with active target window geometry."""
        elements = []
        win_info = None

        target_win = self.get_target_window()
        if target_win:
            try:
                rect = target_win.BoundingRectangle
                if rect:
                    w = int(rect.width())
                    h = int(rect.height())
                    left = int(rect.left)
                    top = int(rect.top)
                    win_info = {
                        "title": target_win.Name or "Application Window",
                        "bbox": [left, top, w, h],
                        "center": [left + w // 2, top + h // 2],
                        "is_maximized": (w >= 1910 and h >= 1000),
                    }
                    self.latest_window_info = win_info
            except Exception as e:
                logger.debug(f"Failed to read target window rect: {e}")

        # 1. Try Windows UI Automation first (Highest precision)
        if self._uia_available:
            try:
                elements = self._detect_via_uia(target_win)
            except Exception as e:
                logger.debug(f"UIA scan failed: {e}")

        # 2. If UIA returned elements, return them
        if elements:
            return elements[:30], win_info

        # 3. Fallback: Clean Visual Contour Detection strictly scoped to target window
        if frame is not None:
            elements = self._detect_via_contours(frame, win_info)

        return elements[:20], win_info

    def detect(self, frame: Optional[np.ndarray] = None) -> List[Element]:
        """Backward-compatible element detection."""
        elements, _ = self.detect_with_window_info(frame)
        return elements

    def _detect_via_uia(self, target_win: Any = None) -> List[Element]:
        elements = []
        try:
            search_root = target_win
            if not search_root:
                search_root = self._auto.GetForegroundControl()
            if not search_root:
                search_root = self._auto.GetRootControl()
            if not search_root:
                return []

            count = 0
            seen_centers = set()
            interactive_types = {
                "ButtonControl", "EditControl", "HyperlinkControl", 
                "MenuItemControl", "TabItemControl", "ListItemControl",
                "CheckBoxControl", "ComboBoxControl", "CustomControl"
            }

            for c, _ in self._auto.WalkControl(search_root, maxDepth=10):
                if count >= 30:
                    break
                type_name = getattr(c, "ControlTypeName", "")
                if type_name in interactive_types:
                    name = (getattr(c, "Name", "") or "").strip()
                    # Filter out useless nameless custom controls
                    if type_name == "CustomControl" and not name:
                        continue

                    rect = getattr(c, "BoundingRectangle", None)
                    if rect and rect.width() >= 12 and rect.height() >= 12:
                        # Must be within screen bounds
                        if rect.right <= 0 or rect.bottom <= 0 or rect.left >= 1920 or rect.top >= 1080:
                            continue

                        cx = int((rect.left + rect.right) / 2)
                        cy = int((rect.top + rect.bottom) / 2)
                        
                        # Deduplicate overlapping controls
                        grid_pos = (cx // 15, cy // 15)
                        if grid_pos in seen_centers:
                            continue
                        seen_centers.add(grid_pos)

                        clean_type = type_name.replace("Control", "")
                        label = f"{name} ({clean_type})" if name else clean_type
                        count += 1
                        elements.append(
                            Element(
                                id=str(count),
                                label=label,
                                conf=1.0,
                                bbox=[float(rect.left), float(rect.top), float(rect.right), float(rect.bottom)],
                                center_xy=[float(cx), float(cy)]
                            )
                        )
        except Exception as e:
            logger.debug(f"UIA walk exception: {e}")
        return elements

    def _detect_via_contours(self, frame: np.ndarray, win_info: Optional[Dict[str, Any]] = None) -> List[Element]:
        """High-precision filtered contour detection scoped strictly inside the active window."""
        elements = []
        try:
            h_orig, w_orig = frame.shape[:2]
            offset_x, offset_y = 0, 0
            
            # If window is non-maximized, crop analysis to the window area
            if win_info and win_info.get("bbox"):
                wx, wy, ww, wh = win_info["bbox"]
                # Clamp crop coordinates
                x1 = max(0, min(w_orig - 1, wx))
                y1 = max(0, min(h_orig - 1, wy))
                x2 = max(x1 + 10, min(w_orig, wx + ww))
                y2 = max(y1 + 10, min(h_orig, wy + wh))
                crop_frame = frame[y1:y2, x1:x2]
                offset_x, offset_y = x1, y1
            else:
                crop_frame = frame

            h, w = crop_frame.shape[:2]
            if h < 20 or w < 20:
                return []

            gray = cv2.cvtColor(crop_frame, cv2.COLOR_BGR2GRAY)
            edges = cv2.Canny(gray, 50, 150)
            kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
            closed = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel)
            
            contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            idx = 1
            for cnt in contours:
                x, y, bw, bh = cv2.boundingRect(cnt)
                # Filter out tiny noise and gigantic full-window boxes
                if 28 <= bw <= 450 and 18 <= bh <= 120 and (bw * bh) < (w * h * 0.15):
                    cx = float(offset_x + x + bw / 2)
                    cy = float(offset_y + y + bh / 2)
                    elements.append(
                        Element(
                            id=str(idx),
                            label=f"Interactive Control",
                            conf=0.8,
                            bbox=[float(offset_x + x), float(offset_y + y), float(offset_x + x + bw), float(offset_y + y + bh)],
                            center_xy=[cx, cy]
                        )
                    )
                    idx += 1
                    if idx > 20:
                        break
        except Exception as e:
            logger.debug(f"Contour detection failed: {e}")
        return elements
