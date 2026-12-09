"""
TaliGent-NextGen — Open-Core Feature Flags & Modular Extension Registry.

Provides a single source of truth for feature availability across Core (Open-Source)
and Pro (Modular Extensions). When `pro_extensions/` is absent or disabled, every
consumer falls back gracefully to Core behavior with zero import errors.
"""

from __future__ import annotations

import importlib
import logging
import os
from typing import Any, Dict, Optional

logger = logging.getLogger("Features")

# Default Open-Core feature flags (Core = False for paid Pro extensions).
# New future Pro features can be added here or registered dynamically via register_flag().
DEFAULT_PRO_FLAGS: Dict[str, bool] = {
    "voice_cloning_xtts": False,   # Local XTTS-v2 voice cloning (WhatsApp & Voice Studio)
    "elevenlabs_tts": False,       # Cloud ElevenLabs HD TTS integration (WhatsApp & Voice Studio)
    "pro_brain_packs": False,      # Pre-distilled BrainDB Playbook & Skill packs
    "pro_themes": False,           # Exclusive Pro Glassmorphism UI themes (glass-morphism-light & glass-morphism-dark)
    "pro_custom_characters": False, # Pro Custom Mascot Character image import
}


class FeatureManager:
    """Central registry managing edition state, feature flags, and optional Pro extension providers."""

    def __init__(self) -> None:
        self._features: Dict[str, bool] = dict(DEFAULT_PRO_FLAGS)
        self._providers: Dict[str, Any] = {}
        self._edition: str = "core"
        self._extension_installed: bool = False
        self._license_info: Dict[str, Any] = {"tier": "core", "active": False}
        self.reload()

    def reload(self) -> None:
        """Discover and initialize `pro_extensions` if available and not overridden by env."""
        self._features = dict(DEFAULT_PRO_FLAGS)
        self._providers.clear()
        self._edition = "core"
        self._extension_installed = False
        self._license_info = {"tier": "core", "active": False}

        forced_edition = os.environ.get("TALIGENT_EDITION", "").strip().lower()
        disable_pro = os.environ.get("TALIGENT_DISABLE_PRO", "").strip().lower() in ("1", "true", "yes")
        if forced_edition == "core" or disable_pro:
            logger.info("TaliGent running in forced Core (Open-Source) edition.")
            return

        try:
            pro_mod = importlib.import_module("pro_extensions")
            self._extension_installed = True
            register_fn = getattr(pro_mod, "register_extensions", None)
            if callable(register_fn):
                register_fn(self)
                if any(self._features.values()):
                    self._edition = "pro"
                logger.info(
                    "TaliGent Pro extensions loaded (edition=%s, features=%s)",
                    self._edition,
                    self._features,
                )
        except ModuleNotFoundError:
            logger.info("Running TaliGent Core (Open-Source Edition — pro_extensions not present).")
        except Exception as exc:
            logger.warning("Failed to initialize pro_extensions; falling back to Core safely: %s", exc)

    @property
    def edition(self) -> str:
        return self._edition

    @property
    def is_pro(self) -> bool:
        return self._edition == "pro"

    @property
    def extension_installed(self) -> bool:
        return self._extension_installed

    def register_flag(self, flag_name: str, enabled: bool = False) -> None:
        """Register or update a feature flag (supports future Pro extensions cleanly)."""
        self._features[str(flag_name).strip()] = bool(enabled)
        if any(self._features.values()):
            self._edition = "pro"

    def set_license_info(self, info: Dict[str, Any]) -> None:
        if isinstance(info, dict):
            self._license_info = dict(info)

    def register_provider(self, name: str, provider_obj: Any) -> None:
        self._providers[str(name).strip()] = provider_obj

    def get_provider(self, name: str) -> Optional[Any]:
        return self._providers.get(str(name).strip())

    def is_enabled(self, flag_name: str) -> bool:
        return bool(self._features.get(flag_name, False))

    def get_features_map(self) -> Dict[str, bool]:
        return dict(self._features)

    def get_public_status(self) -> Dict[str, Any]:
        """Serializable status payload for WebSocket UI and Voice Studio clients."""
        brain_ext = self.get_provider("brain_packs")
        packs = []
        if brain_ext and self.is_enabled("pro_brain_packs") and hasattr(brain_ext, "list_packs"):
            try:
                packs = brain_ext.list_packs()
            except Exception:
                packs = []
        char_ext = self.get_provider("custom_characters")
        custom_chars = []
        if char_ext and self.is_enabled("pro_custom_characters") and hasattr(char_ext, "list_characters"):
            try:
                custom_chars = char_ext.list_characters()
            except Exception:
                custom_chars = []
        return {
            "edition": self._edition,
            "is_pro": self.is_pro,
            "extension_installed": self._extension_installed,
            "features": dict(self._features),
            "license": dict(self._license_info),
            "available_brain_packs": packs,
            "custom_characters": custom_chars,
        }


feature_manager = FeatureManager()
