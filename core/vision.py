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
        if not capabilities.vision_enabled:
            return None
        with self._lock:
            if self.latest_frame:
                return self.latest_frame.frame
            return None

    def capture_on_demand(
        self,
        window_title: str = "",
        monitor: int = 0,
        annotate_elements: bool = True,
        max_width: int = 1280,
    ) -> dict:
        """
        Capture an exact window (across ANY monitor, including Monitor 2) or specified monitor on demand,
        even when workspace_root is set. Uses mss + Pillow (works even if cv2 is unavailable).
        When annotate_elements=True, overlays numbered Set-of-Mark (#id) badges for cached UIA elements.
        """
        import base64
        import io
        from PIL import Image, ImageDraw
        from core.capabilities import capabilities

        if not capabilities.vision_enabled:
            return {"ok": False, "error": "Screen vision is disabled (/vision-disable)."}
        if mss is None:
            return {"ok": False, "error": f"mss screen capture unavailable ({_VISION_IMPORT_ERROR})."}

        with mss.mss() as sct:
            all_monitors = sct.monitors  # [0]=virtual desktop, [1]=primary, [2]=second, ...
            virt = all_monitors[0]
            v_left, v_top = int(virt["left"]), int(virt["top"])
            v_right, v_bottom = v_left + int(virt["width"]), v_top + int(virt["height"])
            monitors_info = [
                {
                    "index": idx,
                    "left": int(m["left"]),
                    "top": int(m["top"]),
                    "width": int(m["width"]),
                    "height": int(m["height"]),
                }
                for idx, m in enumerate(all_monitors[1:], 1)
            ]

            target_rect = None
            target_label = "primary"
            if window_title or (not monitor or int(monitor) <= 0):
                try:
                    from core.ui_automation import ui_automation_manager
                    b = ui_automation_manager.get_target_window_bounds(window_title or None)
                    if b and b.get("rect"):
                        r = b["rect"]
                        rx = max(v_left, int(r["x"]))
                        ry = max(v_top, int(r["y"]))
                        rr = min(v_right, int(r["x"]) + int(r["width"]))
                        rb = min(v_bottom, int(r["y"]) + int(r["height"]))
                        if rr - rx >= 100 and rb - ry >= 80:
                            target_rect = {"left": rx, "top": ry, "width": rr - rx, "height": rb - ry}
                            target_label = b.get("title") or "target_window"
                except Exception:
                    pass

            if target_rect is None:
                m_idx = int(monitor or 1)
                if 1 <= m_idx < len(all_monitors):
                    m = all_monitors[m_idx]
                    target_rect = {"left": int(m["left"]), "top": int(m["top"]), "width": int(m["width"]), "height": int(m["height"])}
                    target_label = f"monitor_{m_idx}"
                else:
                    m = all_monitors[1] if len(all_monitors) > 1 else all_monitors[0]
                    target_rect = {"left": int(m["left"]), "top": int(m["top"]), "width": int(m["width"]), "height": int(m["height"])}
                    target_label = "monitor_1"

            shot = sct.grab(target_rect)
            img = Image.frombytes("RGB", (shot.width, shot.height), shot.bgra, "raw", "BGRX")

        ox, oy = int(target_rect["left"]), int(target_rect["top"])
        ow, oh = int(target_rect["width"]), int(target_rect["height"])
        annotated_count = 0
        elements_legend: List[str] = []

        if annotate_elements:
            try:
                from core.ui_automation import ui_automation_manager
                # Auto-populate UIA cache if empty or window changed so screenshots aren't blind
                need_scan = (not ui_automation_manager.cached_elements) or (
                    window_title and window_title.lower() not in (ui_automation_manager.latest_window_title or "").lower()
                )
                if need_scan:
                    ui_automation_manager.inspect_ui(
                        max_elements=45,
                        window_title=window_title or None,
                        time_budget=1.2,
                    )

                # Draw crisp physical-pixel coordinate grid & edge ruler BEFORE resizing!
                # Model reads EXACT physical OS coordinates straight off the image — ZERO scaling math.
                base_rgba = img.convert("RGBA")
                grid_layer = Image.new("RGBA", base_rgba.size, (0, 0, 0, 0))
                gdraw = ImageDraw.Draw(grid_layer)
                step = 200
                first_gx = ((ox + step - 1) // step) * step
                for gx in range(first_gx, ox + ow, step):
                    lx = gx - ox
                    gdraw.line([(lx, 0), (lx, oh)], fill=(255, 255, 255, 58), width=1)
                    lbl = str(gx)
                    gdraw.rectangle([lx + 2, 26, lx + 8 + len(lbl) * 7, 42], fill=(0, 0, 0, 195))
                    gdraw.text((lx + 5, 28), lbl, fill=(255, 230, 120, 255))
                first_gy = ((oy + step - 1) // step) * step
                for gy in range(first_gy, oy + oh, step):
                    ly = gy - oy
                    gdraw.line([(0, ly), (ow, ly)], fill=(255, 255, 255, 58), width=1)
                    lbl = str(gy)
                    gdraw.rectangle([2, ly + 2, 8 + len(lbl) * 7, ly + 18], fill=(0, 0, 0, 195))
                    gdraw.text((5, ly + 4), lbl, fill=(120, 235, 255, 255))
                img = Image.alpha_composite(base_rgba, grid_layer).convert("RGB")

                draw = ImageDraw.Draw(img)
                draw.rectangle([0, 0, min(ow, 620), 24], fill=(10, 14, 24))
                draw.text(
                    (8, 5),
                    f"{target_label[:38]} | PHYSICAL PIXEL RULER origin=({ox},{oy}) size={ow}x{oh}",
                    fill=(255, 255, 255),
                )
                for el in list(ui_automation_manager.cached_elements.values())[:50]:
                    bx1, by1, bx2, by2 = el.bbox
                    lx1, ly1 = bx1 - ox, by1 - oy
                    lx2, ly2 = bx2 - ox, by2 - oy
                    if lx2 < 0 or ly2 < 0 or lx1 > ow or ly1 > oh:
                        continue
                    draw.rectangle([max(0, lx1), max(0, ly1), min(ow - 1, lx2), min(oh - 1, ly2)], outline=(0, 230, 160), width=2)
                    tag = f"#{el.id}"
                    tx, ty = max(0, lx1), max(0, ly1)
                    draw.rectangle([tx, ty, tx + max(24, len(tag) * 8 + 6), ty + 16], fill=(0, 130, 95))
                    draw.text((tx + 3, ty + 2), tag, fill=(255, 255, 255))
                    annotated_count += 1
                    if len(elements_legend) < 30:
                        elements_legend.append(f"#{el.id} [{el.control_type}] \"{el.name[:48]}\" @({el.center[0]},{el.center[1]})")
            except Exception:
                pass

        scale = 1.0
        if img.width > int(max_width or 1280):
            scale = float(max_width) / float(img.width)
            new_h = max(1, int(round(img.height * scale)))
            img = img.resize((int(max_width), new_h), Image.Resampling.LANCZOS)

        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=78)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return {
            "ok": True,
            "image_base64": b64,
            "target": target_label,
            "origin_x": ox,
            "origin_y": oy,
            "width": ow,
            "height": oh,
            "image_width": img.width,
            "image_height": img.height,
            "scale": round(scale, 4),
            "annotated_elements": annotated_count,
            "elements_legend": elements_legend,
            "monitors": monitors_info,
        }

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
