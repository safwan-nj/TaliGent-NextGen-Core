from typing import Optional

import cv2
import mss
import numpy as np
import threading
import time
import logging
from dataclasses import dataclass

logger = logging.getLogger("VisionCapture")

@dataclass
class FrameData:
    frame: np.ndarray
    timestamp: float

class VisionCapture:
    """
    High-performance screen capture component.
    """
    def __init__(self, fps: int):
        self.sct = mss.mss()
        self.monitor = self.sct.monitors[1]
        self.fps = fps
        self.interval = 1.0 / fps
        self.latest_frame: Optional[FrameData] = None
        self._lock = threading.Lock()
        self._running = False
        self._thread: Optional[threading.Thread] = None

    def start(self):
        self._running = True
        self._thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._thread.start()
        logger.info(f"VisionCapture started at {self.fps} FPS.")

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join()

    def _capture_loop(self):
        while self._running:
            start_time = time.time()
            screenshot = self.sct.grab(self.monitor)
            frame = np.array(screenshot)
            frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
            
            with self._lock:
                self.latest_frame = FrameData(frame=frame, timestamp=time.time())
            
            elapsed = time.time() - start_time
            time.sleep(max(0, self.interval - elapsed))

    def get_latest_frame(self) -> Optional[np.ndarray]:
        with self._lock:
            if self.latest_frame:
                return self.latest_frame.frame
            return None
