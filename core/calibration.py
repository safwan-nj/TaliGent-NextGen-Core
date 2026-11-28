import os
import sys
import json
import logging
from typing import Tuple, Dict, Any, Optional, Callable, List

logger = logging.getLogger("Calibration")

CALIBRATION_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "calibration.json")

class CalibrationManager:
    """
    Manages display resolution, DPI scaling, and screen-to-mouse coordinate calibration.
    Guarantees that coordinates targeted by the agent translate 1:1 to physical screen pixels.
    """
    _instance = None

    def __init__(self):
        self.is_calibrated: bool = False
        self.screen_width: int = 1920
        self.screen_height: int = 1080
        self.virtual_left: int = 0
        self.virtual_top: int = 0
        self.virtual_width: int = 1920
        self.virtual_height: int = 1080
        self.scale_x: float = 1.0
        self.scale_y: float = 1.0
        self.offset_x: float = 0.0
        self.offset_y: float = 0.0
        self.dpi_scale: float = 1.0
        self.calibration_callback: Optional[Callable[[], Any]] = None
        
        self.detect_screen_metrics()
        self.load()

    @classmethod
    def get_instance(cls) -> "CalibrationManager":
        if cls._instance is None:
            cls._instance = CalibrationManager()
        return cls._instance

    def detect_screen_metrics(self):
        """Detect physical screen dimensions and DPI using Windows APIs."""
        try:
            if sys.platform == "win32":
                import ctypes
                try:
                    ctypes.windll.shcore.SetProcessDpiAwareness(2)
                except Exception:
                    try:
                        ctypes.windll.user32.SetProcessDPIAware()
                    except Exception:
                        pass
                
                user32 = ctypes.windll.user32
                w = user32.GetSystemMetrics(0) # SM_CXSCREEN
                h = user32.GetSystemMetrics(1) # SM_CYSCREEN
                if w > 0 and h > 0:
                    self.screen_width = w
                    self.screen_height = h

                vx = user32.GetSystemMetrics(76) # SM_XVIRTUALSCREEN
                vy = user32.GetSystemMetrics(77) # SM_YVIRTUALSCREEN
                vw = user32.GetSystemMetrics(78) # SM_CXVIRTUALSCREEN
                vh = user32.GetSystemMetrics(79) # SM_CYVIRTUALSCREEN
                if vw > 0 and vh > 0:
                    self.virtual_left = int(vx)
                    self.virtual_top = int(vy)
                    self.virtual_width = int(vw)
                    self.virtual_height = int(vh)
                else:
                    self.virtual_left = 0
                    self.virtual_top = 0
                    self.virtual_width = self.screen_width
                    self.virtual_height = self.screen_height

                if hasattr(user32, "GetDpiForSystem"):
                    dpi = user32.GetDpiForSystem()
                    if dpi > 0:
                        self.dpi_scale = float(dpi) / 96.0
                logger.info(f"Screen metrics detected: {self.screen_width}x{self.screen_height}, DPI scale: {self.dpi_scale:.2f}")
        except Exception as e:
            logger.warning(f"Error detecting screen metrics: {e}")

    def load(self):
        """Load persistent calibration state if it exists."""
        if os.path.exists(CALIBRATION_FILE):
            try:
                with open(CALIBRATION_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.is_calibrated = bool(data.get("is_calibrated", False))
                    self.screen_width = int(data.get("screen_width", self.screen_width))
                    self.screen_height = int(data.get("screen_height", self.screen_height))
                    self.scale_x = float(data.get("scale_x", 1.0))
                    self.scale_y = float(data.get("scale_y", 1.0))
                    self.offset_x = float(data.get("offset_x", 0.0))
                    self.offset_y = float(data.get("offset_y", 0.0))
                    self.dpi_scale = float(data.get("dpi_scale", self.dpi_scale))
                    logger.info(f"Loaded calibration profile: {self.screen_width}x{self.screen_height}, scale=({self.scale_x:.3f}, {self.scale_y:.3f})")
            except Exception as e:
                logger.warning(f"Could not load calibration file: {e}")

    def save(self):
        """Save current calibration profile."""
        try:
            os.makedirs(os.path.dirname(CALIBRATION_FILE), exist_ok=True)
            data = {
                "is_calibrated": self.is_calibrated,
                "screen_width": self.screen_width,
                "screen_height": self.screen_height,
                "scale_x": self.scale_x,
                "scale_y": self.scale_y,
                "offset_x": self.offset_x,
                "offset_y": self.offset_y,
                "dpi_scale": self.dpi_scale,
            }
            with open(CALIBRATION_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            logger.info("Saved screen calibration profile successfully.")
        except Exception as e:
            logger.error(f"Failed to save calibration profile: {e}")

    def update_from_clicks(
        self,
        targets: List[Tuple[int, int, str]],
        clicks: List[Tuple[int, int]],
        screen_size: Tuple[int, int]
    ) -> Dict[str, Any]:
        """Compute coordinate scaling and offset from user clicks on targets."""
        sw, sh = screen_size
        self.screen_width = sw
        self.screen_height = sh

        if len(targets) >= 3 and len(clicks) >= len(targets):
            # Calculate average X and Y ratio
            x_ratios = []
            y_ratios = []
            x_diffs = []
            y_diffs = []

            for (tx, ty, _), (cx, cy) in zip(targets, clicks):
                if tx > 0 and cx > 0:
                    x_ratios.append(cx / tx)
                if ty > 0 and cy > 0:
                    y_ratios.append(cy / ty)
                x_diffs.append(cx - tx)
                y_diffs.append(cy - ty)

            if x_ratios and y_ratios:
                avg_scale_x = sum(x_ratios) / len(x_ratios)
                avg_scale_y = sum(y_ratios) / len(y_ratios)
                # If scale is close to 1:1 (within 15% due to human clicking jitter), snap to exact 1.0
                if 0.85 <= avg_scale_x <= 1.15:
                    self.scale_x = 1.0
                elif 0.5 <= avg_scale_x <= 2.5:
                    # Snap to nearest standard Windows DPI scale (1.0, 1.25, 1.5, 1.75, 2.0)
                    standard_scales = [1.0, 1.25, 1.5, 1.75, 2.0]
                    self.scale_x = min(standard_scales, key=lambda s: abs(s - avg_scale_x))

                if 0.85 <= avg_scale_y <= 1.15:
                    self.scale_y = 1.0
                elif 0.5 <= avg_scale_y <= 2.5:
                    standard_scales = [1.0, 1.25, 1.5, 1.75, 2.0]
                    self.scale_y = min(standard_scales, key=lambda s: abs(s - avg_scale_y))

            if x_diffs and y_diffs:
                avg_off_x = sum(x_diffs) / len(x_diffs)
                avg_off_y = sum(y_diffs) / len(y_diffs)
                # If offset is small (< 30px human jitter), zero it out
                if abs(avg_off_x) < 30:
                    self.offset_x = 0.0
                elif abs(avg_off_x) < 100:
                    self.offset_x = avg_off_x

                if abs(avg_off_y) < 30:
                    self.offset_y = 0.0
                elif abs(avg_off_y) < 100:
                    self.offset_y = avg_off_y

        self.is_calibrated = True
        self.save()
        return {
            "is_calibrated": True,
            "screen_width": self.screen_width,
            "screen_height": self.screen_height,
            "scale_x": self.scale_x,
            "scale_y": self.scale_y,
            "offset_x": self.offset_x,
            "offset_y": self.offset_y
        }

    def get_virtual_bounds(self) -> Tuple[int, int, int, int]:
        """Return (min_x, min_y, max_x, max_y) across all connected monitors."""
        if sys.platform == "win32":
            try:
                import ctypes
                user32 = ctypes.windll.user32
                vx = int(user32.GetSystemMetrics(76))
                vy = int(user32.GetSystemMetrics(77))
                vw = int(user32.GetSystemMetrics(78))
                vh = int(user32.GetSystemMetrics(79))
                if vw > 0 and vh > 0:
                    self.virtual_left, self.virtual_top = vx, vy
                    self.virtual_width, self.virtual_height = vw, vh
                    return vx, vy, vx + vw - 1, vy + vh - 1
            except Exception:
                pass
        return (
            self.virtual_left,
            self.virtual_top,
            self.virtual_left + max(self.screen_width, self.virtual_width) - 1,
            self.virtual_top + max(self.screen_height, self.virtual_height) - 1,
        )

    def map_coordinates(self, x: float, y: float) -> Tuple[int, int]:
        """Map visual/input coordinates to true physical OS cursor coordinates across all monitors."""
        mapped_x = (x * self.scale_x) + self.offset_x
        mapped_y = (y * self.scale_y) + self.offset_y

        min_x, min_y, max_x, max_y = self.get_virtual_bounds()
        clamped_x = max(min_x, min(max_x, int(round(mapped_x))))
        clamped_y = max(min_y, min(max_y, int(round(mapped_y))))
        return clamped_x, clamped_y

calibration_manager = CalibrationManager.get_instance()

