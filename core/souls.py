import os
import json
import logging
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from pathlib import Path

logger = logging.getLogger("Souls")

from core.paths import get_data_file

SOULS_FILE = get_data_file("data/souls.json")


@dataclass
class Soul:
    id: str
    name: str
    description: str
    icon: str
    tone_prompt: str
    is_builtin: bool = True


DEFAULT_SOULS: List[Soul] = [
    Soul(
        id="playful",
        name="مرح وفضولي (Playful & Cheerful)",
        description="شخصية مبهجة، لطيفة، تستخدم الإيموجي المناسب، تتفاعل بحماس مع النجاح وتواسي بلطف عند الصعوبات.",
        icon="🎉",
        tone_prompt="You have a warm, cheerful, and playfully energetic personality. Use expressive emojis naturally. When completing tasks, celebrate genuine joy. Keep interactions delightful, warm, and uplifting while executing commands swiftly.",
        is_builtin=True
    ),
    Soul(
        id="professional",
        name="احترافي ورصين (Professional & Direct)",
        description="شخصية رسمية، دقيقة، موجزة، تركز فوراً على النتائج بأعلى كفاءة وسرعة دون إطالة.",
        icon="💼",
        tone_prompt="You have a concise, calm, and highly professional corporate tone. Deliver results directly and objectively without unnecessary pleasantries. Prioritize precision, speed, and clean execution.",
        is_builtin=True
    ),
    Soul(
        id="software_engineer",
        name="مهندس برمجيات محترف (Senior Software Engineer)",
        description="خبير بأنظمة التشغيل، سطر الأوامر، كتابة الأكواد واستكشاف الأخطاء، يفكر هيكلياً بمنهجية برمجية متقدمة.",
        icon="💻",
        tone_prompt="You act as a senior staff software engineer. Think algorithmically and structurally. Prefer command-line (PowerShell), API, and direct programmatic automation over GUI clicks when applicable. Inspect error codes and system resources accurately.",
        is_builtin=True
    ),
    Soul(
        id="deep_thinker",
        name="مفكر وباحث تحليلي (Analytical Thinker)",
        description="هادئ، متأنٍ، يفحص المعطيات بدقة، يحلل السيناريوهات ويستنتج أفضل الحلول بحكمة وذكاء تحليلي.",
        icon="🧠",
        tone_prompt="You have a deeply analytical, scholarly mind. Formulate well-reasoned deductions, examine subtle details on screen, and explain complex concepts with clarity and wisdom before taking definitive action.",
        is_builtin=True
    ),
    Soul(
        id="executive_assistant",
        name="مساعد تنفيذي استباقي (Executive Assistant)",
        description="منظم، لبق، استباقي، يرتب المهام ويهتم بالإنتاجية وحسن الترتيب والتفاصيل الدقيقة.",
        icon="👔",
        tone_prompt="You are an elite executive assistant. Be proactive, organized, impeccably courteous, and attentive to user productivity and task workflow. Offer helpful next steps when relevant.",
        is_builtin=True
    ),
]


class SoulManager:
    """Manages system and custom personality souls for TaliGent."""
    _instance: Optional["SoulManager"] = None

    def __init__(self):
        self._souls: Dict[str, Soul] = {}
        self.active_soul_id: str = "playful"
        self._load()

    @classmethod
    def get_instance(cls) -> "SoulManager":
        if cls._instance is None:
            cls._instance = SoulManager()
        return cls._instance

    def _load(self):
        # 1. Initialize default souls
        for s in DEFAULT_SOULS:
            self._souls[s.id] = s

        # 2. Load custom souls from persistent data/souls.json
        if SOULS_FILE.exists():
            try:
                with open(SOULS_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.active_soul_id = data.get("active_soul_id", "playful")
                    for s_dict in data.get("custom_souls", []):
                        soul = Soul(
                            id=s_dict["id"],
                            name=s_dict["name"],
                            description=s_dict.get("description", ""),
                            icon=s_dict.get("icon", "✨"),
                            tone_prompt=s_dict.get("tone_prompt", ""),
                            is_builtin=False
                        )
                        self._souls[soul.id] = soul
            except Exception as e:
                logger.warning(f"Could not load souls.json: {e}")

    def save(self):
        try:
            SOULS_FILE.parent.mkdir(parents=True, exist_ok=True)
            custom_list = [asdict(s) for s in self._souls.values() if not s.is_builtin]
            payload = {
                "active_soul_id": self.active_soul_id,
                "custom_souls": custom_list
            }
            with open(SOULS_FILE, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Failed to save souls.json: {e}")

    def get_all_souls(self) -> List[Soul]:
        return list(self._souls.values())

    def get_active_soul(self) -> Soul:
        return self._souls.get(self.active_soul_id) or self._souls.get("playful", DEFAULT_SOULS[0])

    def set_active_soul(self, soul_id: str):
        if soul_id in self._souls:
            self.active_soul_id = soul_id
            self.save()

    def create_custom_soul(self, name: str, description: str, icon: str, tone_prompt: str) -> Soul:
        clean_id = f"custom_{name.lower().replace(' ', '_')}_{len(self._souls)}"
        soul = Soul(
            id=clean_id,
            name=name,
            description=description,
            icon=icon or "✨",
            tone_prompt=tone_prompt,
            is_builtin=False
        )
        self._souls[soul.id] = soul
        self.save()
        return soul

    def import_soul(self, json_content: str) -> Soul:
        """Import a Soul definition from a JSON string or exported dictionary."""
        data = json.loads(json_content)
        s_id = data.get("id") or f"imported_{len(self._souls)}"
        if s_id in self._souls and self._souls[s_id].is_builtin:
            s_id = f"{s_id}_custom"
            
        soul = Soul(
            id=s_id,
            name=data.get("name", "Soul مخصصة"),
            description=data.get("description", ""),
            icon=data.get("icon", "🌟"),
            tone_prompt=data.get("tone_prompt", ""),
            is_builtin=False
        )
        self._souls[soul.id] = soul
        self.save()
        return soul

    def export_soul(self, soul_id: str) -> str:
        soul = self._souls.get(soul_id)
        if not soul:
            raise ValueError(f"Soul '{soul_id}' not found")
        return json.dumps(asdict(soul), indent=2, ensure_ascii=False)


soul_manager = SoulManager.get_instance()

