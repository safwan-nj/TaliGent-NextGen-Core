import json
import logging
import yaml
from pathlib import Path
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

logger = logging.getLogger("Config")

class BusConfig(BaseModel):
    host: str
    port: int

class VisionConfig(BaseModel):
    capture_fps: int
    detect_fps: int
    max_age_ms: int

class GuardConfig(BaseModel):
    tolerance_px: int
    grace_ms: int
    resume_hotkey: str
    kill_hotkey: str

class LLMConfig(BaseModel):
    base_url: str
    model: str
    auto_compact_context: bool = True
    compact_threshold_steps: int = 6
    context_window: int = 128000

class ToolsConfig(BaseModel):
    blocked_hotkeys: List[str]

class AppConfig(BaseModel):
    bus: BusConfig
    vision: VisionConfig
    guard: GuardConfig
    llm: LLMConfig
    tools: ToolsConfig

    @classmethod
    def load_config(cls, path: str = "config/default.yaml") -> "AppConfig":
        from core.paths import get_base_dir, get_app_data_dir
        config_path = get_app_data_dir() / path
        if not config_path.exists():
            config_path = get_base_dir() / path
        if not config_path.exists():
            config_path = Path(path)
        if not config_path.exists():
            raise FileNotFoundError(f"Config file not found at {path}")
        
        with open(config_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        
        return cls(**data)

# ----------------------------------------------------------------------
# Provider Management (Step 1)
# ----------------------------------------------------------------------
class ProviderConfig(BaseModel):
    id: str
    name: str
    type: str  # "lm_studio", "openai", "custom"
    base_url: str
    api_key: str = ""
    default_model: str = ""
    is_active: bool = False

class ProviderManager:
    """Manages multi-provider configurations stored in data/providers.json."""

    def __init__(self, json_path: Optional[Path] = None):
        if json_path is None:
            from core.paths import get_data_file
            self.json_path = get_data_file("data/providers.json")
        else:
            self.json_path = json_path
        self._ensure_file()

    def _ensure_file(self) -> None:
        if not self.json_path.exists():
            self.json_path.parent.mkdir(parents=True, exist_ok=True)
            default_data: Dict[str, Any] = {
                "active_provider_id": "lm_studio",
                "providers": [
                    {
                        "id": "lm_studio",
                        "name": "LM Studio Local",
                        "type": "lm_studio",
                        "base_url": "http://localhost:1234/v1",
                        "api_key": "",
                        "default_model": "google/gemma-4-26b-a4b-qat",
                        "is_active": True,
                    },
                    {
                        "id": "openai",
                        "name": "OpenAI Official",
                        "type": "openai",
                        "base_url": "https://api.openai.com/v1",
                        "api_key": "",
                        "default_model": "gpt-4o",
                        "is_active": False,
                    },
                ],
            }
            with open(self.json_path, "w", encoding="utf-8") as f:
                json.dump(default_data, f, indent=2, ensure_ascii=False)

    def _read_data(self) -> Dict[str, Any]:
        self._ensure_file()
        try:
            with open(self.json_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
        except Exception as e:
            logger.error(f"Failed to read providers.json: {e}")
        return {"active_provider_id": "lm_studio", "providers": []}

    def _write_data(self, data: Dict[str, Any]) -> None:
        self.json_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.json_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def list_providers(self) -> List[ProviderConfig]:
        data = self._read_data()
        providers_raw = data.get("providers", [])
        active_id = data.get("active_provider_id", "")
        result: List[ProviderConfig] = []
        for p in providers_raw:
            try:
                cfg = ProviderConfig(**p)
                cfg.is_active = (cfg.id == active_id)
                result.append(cfg)
            except Exception as e:
                logger.warning(f"Skipping invalid provider config {p}: {e}")
        return result

    def get_active_provider(self) -> ProviderConfig:
        providers = self.list_providers()
        for p in providers:
            if p.is_active:
                return p
        if providers:
            providers[0].is_active = True
            return providers[0]
        # Fallback default
        return ProviderConfig(
            id="lm_studio",
            name="LM Studio Local",
            type="lm_studio",
            base_url="http://localhost:1234/v1",
            api_key="",
            default_model="google/gemma-4-26b-a4b-qat",
            is_active=True,
        )

    def set_active_provider(self, provider_id: str) -> bool:
        data = self._read_data()
        providers_raw = data.get("providers", [])
        found = False
        for p in providers_raw:
            if p.get("id") == provider_id:
                p["is_active"] = True
                found = True
            else:
                p["is_active"] = False
        if found:
            data["active_provider_id"] = provider_id
            data["providers"] = providers_raw
            self._write_data(data)
            return True
        return False

    def save_provider(self, provider: ProviderConfig) -> None:
        data = self._read_data()
        providers_raw = data.get("providers", [])
        updated = False
        new_list: List[Dict[str, Any]] = []
        for p in providers_raw:
            if p.get("id") == provider.id:
                new_list.append(provider.model_dump())
                updated = True
            else:
                new_list.append(p)
        if not updated:
            new_list.append(provider.model_dump())
        data["providers"] = new_list
        if provider.is_active:
            data["active_provider_id"] = provider.id
        self._write_data(data)

    def delete_provider(self, provider_id: str) -> bool:
        data = self._read_data()
        providers_raw = data.get("providers", [])
        filtered = [p for p in providers_raw if p.get("id") != provider_id]
        if len(filtered) < len(providers_raw):
            data["providers"] = filtered
            if data.get("active_provider_id") == provider_id and filtered:
                data["active_provider_id"] = filtered[0].get("id")
            self._write_data(data)
            return True
        return False

    def get_auto_compact_context(self) -> bool:
        data = self._read_data()
        return bool(data.get("auto_compact_context", True))

    def set_auto_compact_context(self, enabled: bool) -> None:
        data = self._read_data()
        data["auto_compact_context"] = bool(enabled)
        self._write_data(data)

# Global singletons
config: Optional[AppConfig] = None
_provider_manager: Optional[ProviderManager] = None

def load_config() -> AppConfig:
    global config
    config = AppConfig.load_config()
    return config

def get_provider_manager() -> ProviderManager:
    global _provider_manager
    if _provider_manager is None:
        _provider_manager = ProviderManager()
    return _provider_manager

