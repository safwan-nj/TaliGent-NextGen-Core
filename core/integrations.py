"""
Centralized Integration Manager for TaliGent-NextGen (ComfyUI Local & MCP Servers).
Stores configuration in data/integrations_config.json and resolves output folders
inside the assistant's data directory.
"""

import json
import logging
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from core.paths import get_app_data_dir, get_data_file

logger = logging.getLogger("Integrations")

DEFAULT_INTEGRATIONS_CONFIG: Dict[str, Any] = {
    "comfyui": {
        "enabled": True,
        "base_url": "http://127.0.0.1:8188",
        "timeout_sec": 300,
        "output_dir": "data/comfyui_outputs",
    },
    "mcp": {
        "enabled": False,
        "servers": [],
    },
}


class IntegrationsManager:
    """Manages ComfyUI and MCP integration settings."""

    def __init__(self) -> None:
        self.config_path = get_data_file("data/integrations_config.json")
        self._ensure_file()

    def _ensure_file(self) -> None:
        if not self.config_path.exists():
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            self.save_config(DEFAULT_INTEGRATIONS_CONFIG)

    def load_config(self) -> Dict[str, Any]:
        self._ensure_file()
        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                raw = json.load(f)
            if isinstance(raw, dict):
                merged = json.loads(json.dumps(DEFAULT_INTEGRATIONS_CONFIG))
                if isinstance(raw.get("comfyui"), dict):
                    merged["comfyui"].update(raw["comfyui"])
                if isinstance(raw.get("mcp"), dict):
                    merged["mcp"].update(raw["mcp"])
                return merged
        except Exception as e:
            logger.warning(f"Failed to read integrations_config.json: {e}")
        return json.loads(json.dumps(DEFAULT_INTEGRATIONS_CONFIG))

    def save_config(self, cfg: Dict[str, Any]) -> Dict[str, Any]:
        merged = json.loads(json.dumps(DEFAULT_INTEGRATIONS_CONFIG))
        if isinstance(cfg, dict):
            if isinstance(cfg.get("comfyui"), dict):
                merged["comfyui"].update(cfg["comfyui"])
            if isinstance(cfg.get("mcp"), dict):
                merged["mcp"].update(cfg["mcp"])

        # Normalize base_url
        url = str(merged["comfyui"].get("base_url") or "http://127.0.0.1:8188").strip().rstrip("/")
        merged["comfyui"]["base_url"] = url or "http://127.0.0.1:8188"

        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump(merged, f, indent=2, ensure_ascii=False)
        return merged

    def get_comfyui_output_dir(self) -> Path:
        cfg = self.load_config()
        rel_or_abs = str(cfg["comfyui"].get("output_dir") or "data/comfyui_outputs").strip()
        p = Path(rel_or_abs)
        if not p.is_absolute():
            p = get_app_data_dir() / p
        p.mkdir(parents=True, exist_ok=True)
        return p

    @staticmethod
    def test_comfyui_connection(base_url: Optional[str] = None, timeout: float = 5.0) -> Tuple[bool, str, Dict[str, Any]]:
        if not base_url:
            base_url = integrations_manager.load_config()["comfyui"]["base_url"]
        clean_url = str(base_url).strip().rstrip("/")
        try:
            req = urllib.request.Request(f"{clean_url}/system_stats", headers={"User-Agent": "TaliGent/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                stats = json.loads(resp.read().decode("utf-8", errors="replace"))
            devices = stats.get("devices") or []
            dev_desc = ""
            if devices and isinstance(devices, list):
                d0 = devices[0]
                vram_total = round(float(d0.get("vram_total", 0)) / (1024 ** 3), 1)
                vram_free = round(float(d0.get("vram_free", 0)) / (1024 ** 3), 1)
                dev_desc = f" | GPU: {d0.get('name', 'CUDA')} ({vram_free}GB / {vram_total}GB VRAM free)"
            return True, f"متصل بـ ComfyUI بنجاح ({clean_url}){dev_desc}", stats
        except urllib.error.HTTPError as he:
            return False, f"استجاب خادم ComfyUI برمز HTTP {he.code}", {}
        except Exception as e:
            return False, f"تعذر الاتصال بـ ComfyUI على {clean_url}: {e}", {}


integrations_manager = IntegrationsManager()
