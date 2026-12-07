import threading
import time
import logging
from typing import Any, Optional, Tuple, List
from dataclasses import dataclass
from core.config import AppConfig

_VISION_IMPORT_ERRORS: List[str] = []

try:
    import cv2
except Exception as _exc:
    cv2 = None
    _VISION_IMPORT_ERRORS.append(f"cv2: {_exc}")

try:
    import mss
except Exception as _exc:
    mss = None
    _VISION_IMPORT_ERRORS.append(f"mss: {_exc}")

try:
    import numpy as np
except Exception as _exc:
    np = None
    _VISION_IMPORT_ERRORS.append(f"numpy: {_exc}")

_VISION_IMPORT_ERROR = "; ".join(_VISION_IMPORT_ERRORS)

# Configure logging
logger = logging.getLogger("VisionProvider")

@dataclass
class FrameData:
    frame: Any
    timestamp: float

class VisionProvider:
    """
    High-performance vision provider for TaliGent-NextGen.
    Handles high-FPS screen capture using mss and frame processing via OpenCV.
    """
    def __init__(self, config: AppConfig):
        self.config = config
        self._available = (mss is not None and np is not None)
        if not self._available:
            logger.warning(
                f"Vision dependencies unavailable ({_VISION_IMPORT_ERROR or 'missing mss/numpy'}); "
                "screen vision capture disabled, backend server will continue normally."
            )
            self.monitor = {"top": 0, "left": 0, "width": 1920, "height": 1080}
        else:
            try:
                with mss.mss() as sct:
                    if len(sct.monitors) > 1:
                        self.monitor = dict(sct.monitors[1])
                    else:
                        self.monitor = dict(sct.monitors[0])
            except Exception as e:
                logger.warning(f"Could not query monitors in __init__: {e}")
                self.monitor = {"top": 0, "left": 0, "width": 1920, "height": 1080}
        self.latest_frame: Optional[FrameData] = None
        self._lock = threading.Lock()
        self._running = False
        self._thread: Optional[threading.Thread] = None
        
        self.fps = config.vision.capture_fps
        self.interval = 1.0 / self.fps
        logger.info(f"VisionProvider initialized with monitor: {self.monitor} (available={self._available})")

    def update_monitor_for_cursor(self, cursor_x: int, cursor_y: int) -> bool:
        """Disabled: Locked to primary monitor only."""
        return False

    def start(self):
        if not self._available:
            logger.info("VisionProvider.start() skipped because vision dependencies are unavailable.")
            return
        self._running = True
        self._thread = threading.Thread(target=self._capture_loop, daemon=True, name="VisionCaptureThread")
        self._thread.start()
        logger.info(f"Vision Provider started at {self.fps} FPS on monitor {self.monitor}.")

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=1.0)

    def _capture_loop(self):
        if not self._available:
            return
        # mss handles are thread-local on Windows: create it in this thread.
        try:
            with mss.mss() as sct:
                target_mon = dict(sct.monitors[1]) if len(sct.monitors) > 1 else dict(sct.monitors[0])
                while self._running:
                    # If vision is disabled or project workspace mode is active, do NOT grab the screen!
                    from core.capabilities import capabilities
                    if not capabilities.vision_enabled or capabilities.workspace_root:
                        with self._lock:
                            self.latest_frame = None
                        time.sleep(0.25)
                        continue

                    start_time = time.time()

                    try:
                        # Capture screen
                        screenshot = sct.grab(target_mon)
                        # Fast, 100% crash-proof conversion: BGRA raw bytes directly to BGR numpy array
                        # Windows GDI returns 4 bytes per pixel: B, G, R, A
                        raw_bytes = screenshot.raw
                        bgra_arr = np.frombuffer(raw_bytes, dtype=np.uint8).reshape((screenshot.height, screenshot.width, 4))
                        # Pure slice of first 3 channels (B, G, R) - eliminates C-level cv2.cvtColor dispatch issues
                        frame = np.ascontiguousarray(bgra_arr[:, :, :3])

                        with self._lock:
                            self.latest_frame = FrameData(frame=frame, timestamp=time.time())
                    except Exception as grab_err:
                        logger.warning(f"Temporary frame capture failure: {grab_err}")
                        try:
                            sct.close()
                            sct = mss.mss()
                            target_mon = dict(sct.monitors[1]) if len(sct.monitors) > 1 else dict(sct.monitors[0])
                        except Exception:
                            pass
                        time.sleep(1.0)

                    # Maintain FPS
                    elapsed = time.time() - start_time
                    time.sleep(max(0.005, self.interval - elapsed))
        except Exception as e:
            logger.error(f"Vision capture loop stopped unexpectedly: {e}")

    def get_latest_frame(self) -> Optional[Any]:
        if not self._available:
            return None
        from core.capabilities import capabilities
        if not capabilities.vision_enabled or capabilities.workspace_root:
            return None
        with self._lock:
            if self.latest_frame:
                return self.latest_frame.frame
            return None

    def get_active_window_and_elements(self) -> Tuple[List, Optional[dict]]:
        from core.capabilities import capabilities
        if not self._available or not capabilities.vision_enabled or capabilities.workspace_root:
            return [], None
        frame = self.get_latest_frame()
        try:
            if not hasattr(self, '_detector'):
                from vision.detector import Detector
                self._detector = Detector()
            return self._detector.detect_with_window_info(frame)
        except Exception as e:
            logger.warning(f"Detection error in get_active_window_and_elements: {e}")
            return [], None

    def get_elements(self) -> List:
        elements, _ = self.get_active_window_and_elements()
        return elements

    def process_frame(self) -> Optional[Any]:
        """
        Renders/processes the frame. Can be extended for YOLO/OpenCV filters.
        """
        frame = self.get_latest_frame()
        if frame is not None:
            # Example: Grayscale conversion or other preprocessing
            return frame
        return None

# Global provider instance
vision_provider = None

def init_vision(config: AppConfig) -> VisionProvider:
    global vision_provider
    vision_provider = VisionProvider(config)
    vision_provider.start()
    return vision_provider
