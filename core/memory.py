import os
import re
import sys
import json
import time
import socket
import urllib.parse
import logging
from pathlib import Path
from typing import List, Optional, Dict, Any

logger = logging.getLogger("MemoryManager")

# Add optional external Hindsight Python client to path if configured via environment
HINDSIGHT_PATH = os.environ.get("HINDSIGHT_CLIENT_PATH", "").strip()
if HINDSIGHT_PATH and os.path.exists(HINDSIGHT_PATH) and HINDSIGHT_PATH not in sys.path:
    sys.path.append(HINDSIGHT_PATH)

class MemoryManager:
    """
    Unified memory manager integrating Vectorize Hindsight with local persistence.
    Allows TaliGent-NextGen to retain successful procedures and recall context.
    """
    def __init__(self, bank_id: str = "taligent-nextgen", hindsight_url: str = "http://localhost:8888"):
        self.bank_id = bank_id
        self.hindsight_url = hindsight_url
        self.hindsight_client = None
        self.local_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "memory.json")
        os.makedirs(os.path.dirname(self.local_file), exist_ok=True)
        
        # Safe check and init
        self._init_hindsight()

    def _init_hindsight(self):
        # 1. Probe if daemon port is actively listening before importing/connecting
        try:
            parsed = urllib.parse.urlparse(self.hindsight_url)
            host = parsed.hostname or "localhost"
            port = parsed.port or 8888
            with socket.create_connection((host, port), timeout=0.2):
                pass
        except Exception:
            logger.info("Hindsight daemon not reachable on localhost:8888. Local memory active.")
            self.hindsight_client = None
            return

        # 2. Port is open, initialize client dynamically
        try:
            import importlib
            hindsight_mod = importlib.import_module("hindsight_client")
            HindsightClass = getattr(hindsight_mod, "Hindsight")
            self.hindsight_client = HindsightClass(base_url=self.hindsight_url)
            logger.info("Connected to Hindsight memory engine.")
        except Exception as e:
            logger.info(f"Hindsight client init skipped: {e}")
            self.hindsight_client = None

    def retain(self, goal: str, steps: List[str]):
        """Store a successful procedure or learned workflow with strict quality filtering."""
        if not steps or not goal:
            return

        goal_clean = goal.strip()
        goal_lower = goal_clean.lower()

        # Reject retaining user complaints, abusive prompts, or negative feedback
        abusive_keywords = (
            "حيوان", "بهيم", "لعن", "غبي", "لماذا اغلقت", "لم تشغل", "اين الاغنية",
            "شرموط", "عرصة", "قحبة", "حمار", "محشش", "تخلف", "زهايمر",
            "لا تولد", "لاتولد", "خطأ", "غلط", "خربت", "تم إلغاء",
            "استلمت فيديو عرضي", "ولدته باستخدام", "عدت للغباء",
            "stupid", "idiot", "alzheimer", "why did you close",
        )
        if any(bad in goal_lower for bad in abusive_keywords):
            logger.info("Skipped retaining memory: prompt contains complaint or negative feedback.")
            return

        # Filter out failed or halted steps, keep successful tool steps
        flawed_step_markers = ("failed", "blocked", "تم إيقاف", "[تنبيه:", "notice:", "anti-loop", "timed out", "error:")
        valid_steps = [s for s in steps if not any(m in s.lower() for m in flawed_step_markers)]
        if not valid_steps:
            logger.info("Skipped retaining memory: no clean successful steps found.")
            return
        steps = valid_steps

        # Reject retaining if trajectory has zero successful tool executions
        if len(steps) < 1:
            return

        # Reject retaining if trajectory involves sensitive credentials (Zero-Retention Protocol)
        if any("request_credential" in s or "password" in s.lower() or "credentials" in s.lower() for s in steps):
            logger.info("Skipped retaining memory: contains sensitive credentials (Zero-Retention).")
            return

        # Sanitize steps: replace raw pixel coordinates with semantic element references
        # so resized or non-maximized windows don't inherit brittle coordinates.
        clean_steps = []
        for s in steps[:8]:
            s_short = s.strip()[:220]
            if "click(" in s_short and "'x':" in s_short:
                import re
                s_clean = re.sub(r"click\(\{'x':\s*\d+,\s*'y':\s*\d+[^}]*\}\)", "click({'element_id': 'target_control'})", s_short)
                clean_steps.append(s_clean)
            else:
                clean_steps.append(s_short)

        content = f"Goal: {goal_clean[:200]}\nProcedure:\n" + "\n".join(clean_steps)
        logger.info(f"Retaining high-quality memory for goal: '{goal_clean}'")
        
        # 1. Always persist locally
        self._retain_local(goal_clean, content)

        # 2. Store in Hindsight if connected
        if self.hindsight_client:
            try:
                self.hindsight_client.retain(bank_id=self.bank_id, content=content, context="procedures")
            except Exception as e:
                logger.debug(f"Hindsight retain skipped: {e}")

    def _retain_local(self, goal: str, content: str):
        data = self._load_local()
        data[goal.lower().strip()] = content[:1200]
        try:
            with open(self.local_file, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Failed to save local memory: {e}")

    def recall(self, query: str) -> List[str]:
        """Recall relevant, high-quality past memories for a goal."""
        memories = []
        if not query:
            return memories

        stop_words = {
            "في", "من", "على", "الى", "إلى", "عن", "مع", "هذا", "هذه", "هو", "هي", "أن", "ان",
            "ما", "هل", "لا", "نعم", "و", "ثم", "أو", "او", "كل", "أي", "اي", "الآن", "الان",
            "المطلوب", "صفحة", "ملف", "مشروع", "كود", "شاشة", "المتصفح", "افتح", "اعرض", "نفذ",
            "in", "on", "at", "to", "for", "the", "a", "an", "is", "of", "and", "or", "with", "from"
        }
        query_words = {w for w in query.lower().split() if len(w) > 2 and w not in stop_words}
        if len(query_words) < 3:
            return memories

        # 1. Local search (strict similarity threshold so unrelated past tasks never pollute context)
        local_data = self._load_local()
        scored_memories = []
        for saved_goal, content in local_data.items():
            if saved_goal == "__dislikes__" or not isinstance(content, str):
                continue
            saved_words = {w for w in saved_goal.lower().split() if len(w) > 2 and w not in stop_words}
            if not saved_words:
                continue
            overlap = query_words & saved_words
            if len(overlap) >= 3:
                score = len(overlap) / max(len(query_words), len(saved_words))
                if score >= 0.65:
                    scored_memories.append((score, content[:600]))

        scored_memories.sort(key=lambda x: x[0], reverse=True)
        for _, content in scored_memories[:1]:
            if content not in memories:
                memories.append(content)

        # 2. Recall from Hindsight if connected
        if self.hindsight_client:
            try:
                res = self.hindsight_client.recall(bank_id=self.bank_id, query=query)
                if res and hasattr(res, "results"):
                    for r in res.results:
                        if hasattr(r, "text") and r.text not in memories:
                            memories.append(r.text)
            except Exception as e:
                logger.debug(f"Hindsight recall skipped: {e}")

        return memories

    def retain_negative_feedback(self, goal: str, response: str, reason: str = ""):
        """Store negative feedback (dislike) to prevent repeating an unsatisfactory approach."""
        if not goal or not response:
            return
        local_data = self._load_local()
        dislikes = local_data.setdefault("__dislikes__", [])
        entry = {
            "goal": goal.strip(),
            "disliked_response": response.strip()[:300],
            "reason": reason or "User provided negative rating (dislike)",
            "timestamp": time.time()
        }
        dislikes.append(entry)
        if len(dislikes) > 25:
            dislikes.pop(0)
        try:
            with open(self.local_file, "w", encoding="utf-8") as f:
                json.dump(local_data, f, indent=2, ensure_ascii=False)
            logger.info(f"Retained negative feedback for goal: '{goal[:60]}'")
        except Exception as e:
            logger.error(f"Failed to save negative memory: {e}")

        if self.hindsight_client:
            try:
                content = f"DISLIKED_METHOD: For goal '{goal.strip()}', user disliked: {response.strip()[:200]}. Avoid repeating this strategy."
                self.hindsight_client.retain(bank_id=self.bank_id, content=content, context="negative_feedback")
            except Exception as e:
                logger.debug(f"Hindsight negative retain skipped: {e}")

    def recall_negative_feedback(self, query: str) -> List[str]:
        """Recall previously disliked strategies for a matching goal."""
        negative_notes = []
        if not query:
            return negative_notes
        local_data = self._load_local()
        dislikes = local_data.get("__dislikes__", [])
        query_words = set(query.lower().split())
        for d in dislikes:
            saved_words = set(d.get("goal", "").lower().split())
            overlap = query_words & saved_words
            if len(overlap) >= 2 or (overlap and len(overlap) / max(1, len(saved_words)) >= 0.4):
                note = f"- Avoided approach for '{d.get('goal')}': {d.get('disliked_response')}"
                if note not in negative_notes:
                    negative_notes.append(note)
        return negative_notes[:2]

    def _load_local(self) -> dict:
        if os.path.exists(self.local_file):
            try:
                with open(self.local_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}


memory_manager = MemoryManager()


class ProjectMemoryStore:
    """
    Persistent project-level memory stored inside the workspace root under '.taligent/'.
    Maintains project summaries, inspected files, architectures, and completed milestones
    directly inside the project directory so future goals and sessions don't start from scratch.
    """
    @staticmethod
    def get_memory_dir(workspace_root: str, create: bool = False) -> str:
        d = os.path.join(workspace_root, ".taligent")
        if create:
            os.makedirs(d, exist_ok=True)
        return d

    @staticmethod
    def get_memory_file(workspace_root: str, create: bool = False) -> str:
        d = ProjectMemoryStore.get_memory_dir(workspace_root, create=create)
        return os.path.join(d, "project_memory.json")

    @classmethod
    def load(cls, workspace_root: str) -> Dict[str, Any]:
        fpath = cls.get_memory_file(workspace_root, create=False)
        if os.path.exists(fpath):
            try:
                with open(fpath, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                logger.warning(f"Could not load .taligent memory: {e}")
        return {
            "project_name": os.path.basename(workspace_root),
            "project_path": workspace_root,
            "created_at": time.time(),
            "last_updated": time.time(),
            "inspected_files": {},
            "completed_milestones": []
        }

    @classmethod
    def save(cls, workspace_root: str, data: Dict[str, Any]) -> None:
        try:
            fpath = cls.get_memory_file(workspace_root, create=True)
            data["last_updated"] = time.time()
            with open(fpath, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.warning(f"Could not save .taligent memory: {e}")

    @classmethod
    def record_completed_goal(cls, workspace_root: str, goal: str, summary: str, inspected_files: Optional[List[str]] = None):
        if not workspace_root or not os.path.exists(workspace_root):
            return

        mem = cls.load(workspace_root)

        # Always record inspected files so future goals remember what was examined
        if inspected_files:
            files_dict = mem.setdefault("inspected_files", {})
            for fp in inspected_files:
                if fp:
                    files_dict[fp] = time.strftime("%Y-%m-%d %H:%M:%S")

        # Reject polluted/complaint/no-generation goals and flawed/cancelled summaries
        g_low = (goal or "").lower()
        bad_goals = (
            "حيوان", "بهيم", "لعن", "غبي", "شرموط", "عرصة", "قحبة", "حمار", "محشش",
            "تخلف", "زهايمر", "لا تولد", "لاتولد", "خطأ", "غلط", "خربت",
            "استلمت فيديو", "ولدته باستخدام", "عدت للغباء",
            "stupid", "idiot", "alzheimer", "do not generate", "don't generate",
        )
        flawed_indicators = (
            "[تم إيقاف", "🛑", "تم إلغاء", "فشل", "the user wants", "the next logical step",
            "i need to", "سأقوم", "anti-loop", "smali directory is missing",
            "smali directory is empty", "apktool hasn't generated it yet",
        )
        s_lower = (summary or "").lower()
        if summary and not any(bad in g_low for bad in bad_goals) and not any(bad in s_lower for bad in flawed_indicators):
            mem.setdefault("completed_milestones", []).append({
                "goal": goal,
                "summary": summary[:1200],
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
            })
            mem["completed_milestones"] = mem["completed_milestones"][-10:]

        cls.save(workspace_root, mem)

    @classmethod
    def get_prompt_context(cls, workspace_root: str) -> str:
        if not workspace_root or not os.path.exists(workspace_root):
            return ""
        mem = cls.load(workspace_root)
        milestones = mem.get("completed_milestones", [])
        inspected = list(mem.get("inspected_files", {}).keys())[-10:]

        bad_goals = (
            "حيوان", "بهيم", "لعن", "غبي", "شرموط", "عرصة", "قحبة", "حمار", "محشش",
            "تخلف", "زهايمر", "لا تولد", "لاتولد", "خطأ", "غلط", "خربت",
            "استلمت فيديو", "ولدته باستخدام", "عدت للغباء",
            "stupid", "idiot", "alzheimer",
        )
        flawed_indicators = (
            "[تم إيقاف", "🛑", "تم إلغاء", "فشل", "⚠️", "the user wants", "the next logical step", "i need to",
            "سأقوم", "تم بلوغ الحد الأقصى", "لم يقم النموذج", "anti-loop", "smali directory is missing",
            "smali directory is empty", "apktool hasn't generated it yet",
        )

        valid_milestones = []
        for m in milestones:
            g_str = str(m.get("goal", "") or "").lower()
            s = str(m.get("summary", "")).strip()
            s_low = s.lower()
            if s and not any(bg in g_str for bg in bad_goals) and not any(bad in s_low for bad in flawed_indicators):
                valid_milestones.append(m)

        parts = []
        if valid_milestones:
            parts.append("PRIOR COMPLETED TASKS (.taligent/project_memory.json):")
            for m in valid_milestones[-2:]:
                parts.append(f"- Task: \"{m.get('goal', '')}\"")
                if m.get("summary"):
                    parts.append(f"  Summary:\n{m.get('summary')[:400]}")
        if inspected:
            parts.append("FILES ALREADY INSPECTED (Do NOT re-read unless editing):")
            for f in inspected[-8:]:
                parts.append(f"- {f}")

        if parts:
            return "PROJECT PERSISTENT MEMORY (.taligent):\n" + "\n".join(parts) + "\n\n"
        return ""


class MissionStore:
    """
    Persistent Mission Anchor, Standing Rules, Checklist & Workspace Artifact Scanner.
    Stored in `<workspace_root>/.taligent/mission_state.json` (with session-only dict fallback)
    so long projects retain standing user rules, custom workflows, output dirs, and checklists
    across context compactions and multi-turn conversations.
    """

    _SKIP_DIRS = frozenset({
        ".git", "node_modules", "__pycache__", "outputs", "venv", ".venv",
        ".taligent", "dist_release", "build", ".next", ".cache", "voices_env",
    })
    _SKIP_JSON_NAMES = frozenset({
        "package.json", "package-lock.json", "tsconfig.json", "jsconfig.json",
        "mission_state.json", "project_memory.json", "connectors_config.json",
        "skills_manifest.json", "edge_voices.json", "elevenlabs_voices.json",
        "settings.json", "config.json", "manifest.json", "icons.json",
        "data.json", "db.json", "schema.json", "composer.json",
        "launch.json", "tasks.json", ".eslintrc.json", "tsconfig.app.json",
    })
    _COMPLAINT_FILTER = (
        "غبي", "زهايمر", "حيوان", "بهيم", "تناحة", "شرموط", "عرصة", "قحبة",
        "حمار", "محشش", "تخلف", "لعن", "كس ", "لا تولد", "لاتولد",
        "خطأ", "غلط", "خربت", "تم إلغاء", "استلمت فيديو", "ولدته باستخدام", "عدت للغباء",
        "stupid", "idiot", "alzheimer",
    )

    _ASPECT_RATIOS = frozenset({"9:16", "16:9", "1:1", "4:5", "3:4", "4:3", "2:3", "3:2", "21:9"})

    _IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp")

    @staticmethod
    def default_state() -> Dict[str, Any]:
        return {
            "objective": "",
            "spec_file": "",
            "spec_digest": "",
            "standing_rules": [],
            "tasks": [],
            "preferred_workflow": "",
            "preferred_video_workflow": "",
            "preferred_image_workflow": "",
            "active_reference_image": "",
            "default_aspect_ratio": "",
            "default_duration_sec": None,
            "no_external_tts": False,
            "voice_language": "",
            "camera_framing": "",
            "output_dir": "",
            "approved_assets": [],
            "rejected_assets": [],
            "updated_at": time.time(),
        }

    @classmethod
    def _sanitize_workflow_ref(cls, raw: Any) -> str:
        """Extract clean .json workflow path/filename from LLM prose (e.g. 'LTX (video.json)' -> 'video.json')."""
        s = str(raw or "").strip().strip('"\'`()[]')
        if not s:
            return ""
        # Match Windows spaced drive path OR non-space relative/Unix path ending with .json
        matches = re.findall(r'([A-Za-z]:\\[^"\'\r\n<>|()]+\.json|[A-Za-z0-9_\-\./\\]+\.json)', s, flags=re.IGNORECASE)
        for cand in matches:
            c = cand.strip().strip('"\'`()[]')
            base = os.path.basename(c).lower()
            if base and base not in cls._SKIP_JSON_NAMES:
                return c
        return ""

    @classmethod
    def _normalize_image_ref(cls, raw: Any) -> str:
        s = str(raw or "").strip().strip('"\'`()[]<>')
        if not s or len(s) > 320:
            return ""
        if Path(s).suffix.lower() not in cls._IMAGE_EXTS:
            return ""
        return s

    @classmethod
    def resolve_workspace_image(cls, raw_img: str, workspace_root: Optional[str]) -> str:
        """Resolve an image filename/path against workspace_root (preferring images/assets over outputs/)."""
        clean = cls._normalize_image_ref(raw_img)
        if not clean:
            return ""
        p_raw = Path(clean)
        if p_raw.is_absolute() and p_raw.is_file():
            return str(p_raw)
        if not workspace_root or not os.path.isdir(workspace_root):
            return clean
        root_p = Path(workspace_root)
        direct = root_p / clean
        if direct.is_file():
            return str(direct.resolve())
        target_bn = p_raw.name.lower()
        candidates: List[Tuple[int, float, Path]] = []
        skip_walk = set(cls._SKIP_DIRS) | {"archive"}
        try:
            for cur, dirnames, filenames in os.walk(root_p):
                dirnames[:] = [d for d in sorted(dirnames) if d.lower() not in skip_walk and not d.startswith(".")]
                rel_parts = [pt.lower() for pt in Path(cur).relative_to(root_p).parts]
                if "archive" in rel_parts:
                    continue
                for fn in filenames:
                    if fn.lower() == target_bn:
                        fp = Path(cur) / fn
                        prio = 0 if ("images" in rel_parts or "assets" in rel_parts or not rel_parts) else 1
                        candidates.append((prio, -fp.stat().st_mtime, fp))
        except Exception:
            pass
        if candidates:
            candidates.sort(key=lambda x: (x[0], x[1]))
            return str(candidates[0][2].resolve())
        return clean

    @classmethod
    def resolve_family_workflow(cls, family: str, workspace_root: Optional[str], modality: str = "video") -> str:
        """Find a valid (non-broken, non-UI) workspace workflow matching family (e.g. 'ltx') and modality."""
        if not workspace_root or not os.path.isdir(workspace_root):
            return ""
        fam = (family or "").strip().lower()
        arts = cls.scan_workspace_artifacts(workspace_root).get("custom_workflows", [])
        candidates = [
            w for w in arts
            if "[UI-format" not in w and "[BROKEN/INVALID" not in w
        ]
        if not candidates:
            return ""
        # Prioritize name matches first when a family was named
        if fam:
            matching = [w for w in candidates if fam in w.lower()]
            others = [w for w in candidates if fam not in w.lower()]
            ordered = matching + (others if not matching else [])
        else:
            ordered = candidates

        from core.background_watcher import _resolve_workflow_file, inspect_comfy_workflow
        ws_p = Path(workspace_root)
        for cand in ordered:
            try:
                p_wf = _resolve_workflow_file(cand, ws_p)
                if not p_wf or not p_wf.is_file():
                    continue
                info = inspect_comfy_workflow(json.loads(p_wf.read_text(encoding="utf-8-sig")))
                if info.get("output_type") == modality:
                    return cand
            except Exception:
                continue
        return ""

    @classmethod
    def _classify_workflow_modality(cls, wf_ref: str, workspace_root: Optional[str]) -> str:
        """Return 'video', 'image', or 'unknown' by inspecting wf_ref on disk."""
        clean = cls._sanitize_workflow_ref(wf_ref)
        if not clean:
            return "unknown"
        try:
            from core.background_watcher import _resolve_workflow_file, inspect_comfy_workflow
            ws_p = Path(workspace_root) if workspace_root and os.path.isdir(workspace_root) else None
            p_wf = _resolve_workflow_file(clean, ws_p)
            if p_wf and p_wf.is_file():
                info = inspect_comfy_workflow(json.loads(p_wf.read_text(encoding="utf-8-sig")))
                return str(info.get("output_type") or "unknown")
        except Exception:
            pass
        low = clean.lower()
        if any(k in low for k in ("ltx", "wan", "i2v", "t2v", "video", "hunyuan", "kling")):
            return "video"
        return "unknown"

    @classmethod
    def detect_engine_intent(cls, text: str) -> Dict[str, Any]:
        """Negation- and complaint-aware parser distinguishing MiniMax requests from MiniMax prohibitions."""
        out: Dict[str, Any] = {
            "wants_builtin": False,
            "wants_builtin_video": False,
            "wants_builtin_image": False,
            "forbids_minimax": False,
            "requested_family": "",
            "for_video": False,
            "for_image_only": False,
        }
        raw = str(text or "").strip()
        if not raw:
            return out

        minimax_pat = re.compile(
            r"(?:ميني\s*(?:\S+\s+)?ماكس|\bminimax\b|الافتراضي|\bbuilt[-\s]?in\b|\bdefault\s+workflow\b|بدون\s+وورك\s*فلو|\bwithout\s+workflow\b|المدمج)",
            re.IGNORECASE,
        )
        family_pats = (
            ("ltx", re.compile(r"(?<![A-Za-z0-9_])ltx(?:\s*2(?:\.\d+)?)?(?![A-Za-z0-9_])|ال\s*تي\s*اكس|إل\s*تي\s*إكس|ل\s*تي\s*اكس", re.IGNORECASE)),
            ("wan", re.compile(r"(?<![A-Za-z0-9_])wan(?:\s*2(?:\.\d+)?)?(?![A-Za-z0-9_])", re.IGNORECASE)),
            ("flux", re.compile(r"(?<![A-Za-z0-9_])flux(?![A-Za-z0-9_])", re.IGNORECASE)),
            ("hunyuan", re.compile(r"(?<![A-Za-z0-9_])hunyuan(?![A-Za-z0-9_])", re.IGNORECASE)),
            ("kling", re.compile(r"(?<![A-Za-z0-9_])kling(?![A-Za-z0-9_])", re.IGNORECASE)),
        )
        neg_or_complaint_pat = re.compile(
            r"(?:^|\s)(?:لا(?:\s+بقى|\s+تستعمل|\s+تستخدم|\s+تستدعي|\s+تكرر|\s+تولد)?|لن|ممنوع|اترك|توقف|بطل|مو|مش|بدل(?:اً|\s+من)?|وليس|رغم|إلا\s+أن|الا\s+ان|استلمت|ولدته|ولدت|تستدعي|تستعمل|مازلت|ما\s+زلت|عدت|\bno\b|\bnot\b|\bnever\b|\bdon't\b|\bdo\s+not\b|\bstop\b|\bleave\b|\binstead\b|\bgot\b|\breceived\b)",
            re.IGNORECASE,
        )

        # Split on punctuation and lookaheads before contrastive/new-command boundaries (preserving negation words inside clauses!)
        clauses = re.split(
            r'[\r\n،؛\.!\؟]+|(?=\s+(?:واستخدم|واستعمل|وبدلا|وبدل|ولا\s+|وابتعد|و\s*تستخدم|و\s*التوليد|and\s+use|now\s+use|instead\s+use))|(?=\b(?:رغم(?:\s+ان|\s+أن)?|إلا\s+أن|الا\s+ان|وليس|بدلا(?:\s+من)?|بدل(?:\s+من)?|instead\s+of|rather\s+than)\b)',
            raw,
            flags=re.IGNORECASE,
        )

        affirm_builtin_video = False
        affirm_builtin_image = False
        affirm_builtin_generic = False
        forbids_minimax = False
        req_family = ""
        fam_video = False
        fam_img_only = False

        for cl in clauses:
            c = cl.strip()
            if not c:
                continue
            c_low = c.lower()
            c_video = any(k in c_low for k in ("فيديو", "للفيديو", "video", "i2v", "t2v", "تحريك"))
            c_img = any(k in c_low for k in ("للصور", "صورة", "صور", "كاراكتر", "اكسبريشن", "character", "expression", "portrait", "t2i", "i2i")) and not c_video

            if c_video:
                out["for_video"] = True

            # Check custom family mentions in this clause
            for fam_name, fpat in family_pats:
                m_f = fpat.search(c)
                if m_f:
                    prefix_win = c_low[max(0, m_f.start() - 35):m_f.start()]
                    is_neg_fam = bool(
                        re.search(r"(?:اترك|توقف|بدل|لا|ممنوع|وليس|instead|stop|leave|drop|no|not)\s*$", prefix_win.strip())
                        or any(k in prefix_win for k in ("اترك", "توقف", "تجنب", "منع", "بدل", "leave", "drop", "instead of"))
                        or any(k in c_low for k in ("لا تدعم", "doesn't support", "does not support"))
                    )
                    if not is_neg_fam:
                        req_family = fam_name
                        if c_video:
                            fam_video = True
                        elif c_img:
                            fam_img_only = True

            # Check MiniMax / built-in mentions in this clause
            m_mm = minimax_pat.search(c)
            if m_mm:
                prefix_win = c_low[max(0, m_mm.start() - 60):m_mm.start() + len(m_mm.group(0)) + 25]
                is_neg_mm = bool(
                    neg_or_complaint_pat.search(c_low)
                    or neg_or_complaint_pat.search(prefix_win)
                )
                if is_neg_mm:
                    forbids_minimax = True
                else:
                    if c_img:
                        affirm_builtin_image = True
                    elif c_video:
                        affirm_builtin_video = True
                    else:
                        affirm_builtin_generic = True

        out["forbids_minimax"] = forbids_minimax
        out["requested_family"] = req_family
        if req_family and not fam_video and fam_img_only:
            out["for_image_only"] = True

        if not forbids_minimax:
            if affirm_builtin_image and not affirm_builtin_video and not affirm_builtin_generic:
                out["wants_builtin_image"] = True
            elif affirm_builtin_video and not req_family:
                out["wants_builtin_video"] = True
                out["wants_builtin"] = True
            elif affirm_builtin_generic and not req_family:
                out["wants_builtin"] = True
                out["wants_builtin_video"] = True
                out["wants_builtin_image"] = True
            elif affirm_builtin_image and affirm_builtin_video and not req_family:
                out["wants_builtin"] = True
                out["wants_builtin_video"] = True
                out["wants_builtin_image"] = True
        else:
            # Even if MiniMax was complained about for video, user might explicitly ask MiniMax for still images only
            if affirm_builtin_image and not affirm_builtin_video:
                out["wants_builtin_image"] = True

        return out

    @classmethod
    def _normalize_state(cls, data: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        base = cls.default_state()
        if isinstance(data, dict):
            base["objective"] = str(data.get("objective") or "").strip()[:300]
            base["spec_file"] = str(data.get("spec_file") or "").strip()[:260]
            base["spec_digest"] = str(data.get("spec_digest") or "").strip()[:1600]
            base["standing_rules"] = [str(x).strip() for x in (data.get("standing_rules") or []) if str(x).strip()][:12]
            tasks_norm: List[Dict[str, Any]] = []
            for idx, t in enumerate(data.get("tasks") or [], 1):
                if isinstance(t, dict):
                    title = str(
                        t.get("title")
                        or t.get("description")
                        or t.get("task")
                        or t.get("name")
                        or t.get("step")
                        or t.get("label")
                        or ""
                    ).strip()
                    if not title:
                        continue
                    st = str(t.get("status") or "pending").lower()
                    if st not in ("pending", "in_progress", "done", "blocked"):
                        st = "pending"
                    tasks_norm.append({
                        "id": str(t.get("id") or t.get("step_id") or idx),
                        "title": title[:160],
                        "status": st,
                        "notes": str(t.get("notes") or "")[:160],
                    })
                elif isinstance(t, str) and t.strip():
                    tasks_norm.append({"id": str(idx), "title": t.strip()[:160], "status": "pending", "notes": ""})
            base["tasks"] = tasks_norm[:20]
            base["preferred_video_workflow"] = cls._sanitize_workflow_ref(data.get("preferred_video_workflow") or "")
            base["preferred_image_workflow"] = cls._sanitize_workflow_ref(data.get("preferred_image_workflow") or "")
            base["preferred_workflow"] = cls._sanitize_workflow_ref(data.get("preferred_workflow") or "")
            if not base["preferred_workflow"]:
                base["preferred_workflow"] = base["preferred_video_workflow"] or base["preferred_image_workflow"]
            base["active_reference_image"] = cls._normalize_image_ref(data.get("active_reference_image") or "")
            ar = str(data.get("default_aspect_ratio") or "").strip()
            base["default_aspect_ratio"] = ar if ar in cls._ASPECT_RATIOS else ""
            raw_dur = data.get("default_duration_sec")
            try:
                if raw_dur is not None and str(raw_dur).strip() != "":
                    d_f = float(raw_dur)
                    if 2.0 <= d_f <= 30.0:
                        base["default_duration_sec"] = round(d_f, 2)
            except (TypeError, ValueError):
                pass
            base["no_external_tts"] = bool(data.get("no_external_tts", False))
            base["voice_language"] = str(data.get("voice_language") or "").strip()[:40]
            base["camera_framing"] = str(data.get("camera_framing") or "").strip()[:40]
            base["output_dir"] = str(data.get("output_dir") or "").strip()
            base["approved_assets"] = [str(x).strip() for x in (data.get("approved_assets") or []) if str(x).strip()][:10]
            base["rejected_assets"] = [str(x).strip() for x in (data.get("rejected_assets") or []) if str(x).strip()][:10]
            base["updated_at"] = float(data.get("updated_at") or time.time())
        return base

    @staticmethod
    def get_mission_file(workspace_root: str, create: bool = False) -> str:
        d = ProjectMemoryStore.get_memory_dir(workspace_root, create=create)
        return os.path.join(d, "mission_state.json")

    @classmethod
    def load(cls, workspace_root: Optional[str] = None, session_state: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if workspace_root and os.path.exists(workspace_root):
            fpath = cls.get_mission_file(workspace_root, create=False)
            if os.path.exists(fpath):
                try:
                    with open(fpath, "r", encoding="utf-8") as f:
                        return cls._normalize_state(json.load(f))
                except Exception as e:
                    logger.warning(f"Could not load mission_state.json: {e}")
        return cls._normalize_state(session_state)

    @classmethod
    def save(cls, data: Dict[str, Any], workspace_root: Optional[str] = None, session_state: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        norm = cls._normalize_state(data)
        norm["updated_at"] = time.time()
        if isinstance(session_state, dict):
            session_state.clear()
            session_state.update(norm)
        if workspace_root and os.path.exists(workspace_root):
            try:
                fpath = cls.get_mission_file(workspace_root, create=True)
                with open(fpath, "w", encoding="utf-8") as f:
                    json.dump(norm, f, ensure_ascii=False, indent=2)
            except Exception as e:
                logger.warning(f"Could not save mission_state.json: {e}")
        return norm

    @classmethod
    def _is_software_build_spec(cls, text: str) -> bool:
        """Return True when text specifies a software/web application build rather than a ComfyUI media prompt."""
        low = str(text or "").lower()
        if not low.strip():
            return False
        has_comfy_neg = any(
            nk in low for nk in ("without comfyui", "no comfyui", "not comfyui", "without comfy", "بدون كومفي", "بدون comfy")
        )
        explicit_comfy = (not has_comfy_neg) and any(
            k in low for k in (
                "comfyui", "comfy/", "minimax", "ltx", "wan2", "flux",
                "comfyui_studio_run", "وورك فلو", "الورك فلو", "كاراكتر شيت", "ميني ماكس", "ال تي اكس",
            )
        )
        if explicit_comfy:
            return False
        sw_cues = (
            "node:http", "node 18", "node 20", "package.json", "html/css/js", "playwright",
            "fastapi", "flask", "django", "vite", "express", "local web app", "npm run",
            "es modules", "server.js", "mock-apis", "e2e.mjs", "localhost only", "127.0.0.1:",
            "تطبيق ويب", "بناء تطبيق", "بناء مشروع", "برمجة موقع", "شغل المشروع", "معاينة المشروع",
        )
        return any(k in low for k in sw_cues)

    @classmethod
    def _build_spec_digest(cls, text: str, max_chars: int = 1200) -> str:
        """Build a deterministic compact digest keeping title, stack/port/API/test highlights of a long spec."""
        raw = str(text or "").strip()
        if not raw:
            return ""
        lines = [re.sub(r"\s+", " ", ln).strip() for ln in raw.splitlines() if ln.strip()]
        if not lines:
            return ""
        kept: List[str] = []
        # 1. Opening summary (first 1-3 lines)
        for ln in lines[:3]:
            kept.append(ln)
        seen = set(kept)
        # 2. Section headers, bullets, ports, paths, endpoints, stack specs
        sig_pat = re.compile(
            r"^(?:STACK|APIS|PIPELINE|LOOK|TESTS|TESTS AND TOOLS|REQUIREMENTS|ARCHITECTURE|ENDPOINTS|\d+\.|[-*])"
            r"|127\.0\.0\.1:\d+|localhost:\d+|\.(?:mjs|js|ts|py|html|css|json|bat)\b|npm\s+run|node:",
            re.IGNORECASE,
        )
        for ln in lines[3:]:
            if ln in seen:
                continue
            if sig_pat.search(ln) or (ln.isupper() and len(ln) <= 32):
                kept.append(ln)
                seen.add(ln)
            if sum(len(x) + 1 for x in kept) >= max_chars:
                break
        digest = "\n".join(kept)
        if len(digest) > max_chars:
            digest = digest[: max_chars - 18].rstrip() + "\n... [spec digest]"
        return digest

    @classmethod
    def extract_user_directives(cls, text: str, workspace_root: Optional[str] = None) -> Dict[str, Any]:
        """Deterministically extract engine intent, locked media defaults, workflow JSONs, output dirs & standing rules."""
        is_sw_spec = cls._is_software_build_spec(text)
        out: Dict[str, Any] = {
            "standing_rules": [],
            "preferred_workflow": "",
            "preferred_video_workflow": "",
            "preferred_image_workflow": "",
            "active_reference_image": "",
            "default_aspect_ratio": "",
            "default_duration_sec": None,
            "no_external_tts": None,
            "voice_language": "",
            "camera_framing": "",
            "output_dir": "",
            "approved_assets": [],
            "rejected_assets": [],
            "engine_intent": {
                "wants_builtin": False,
                "wants_builtin_video": False,
                "wants_builtin_image": False,
                "forbids_minimax": False,
                "requested_family": "",
                "for_video": False,
                "for_image_only": False,
            } if is_sw_spec else cls.detect_engine_intent(text),
        }
        if not text or not isinstance(text, str):
            return out

        ar_cues = (
            "من الان فصاعدا", "من الآن فصاعداً", "دائما", "دائماً", "دوما", "دوماً",
            "التزم", "لا تستخدم", "اطلاقا", "إطلاقاً", "لا داعي", "المرجع الوحيد",
            "المسار المعتمد", "احفظ في", "احفظ النتيجة في", "بأكمله", "بخطوة واحدة",
        )
        en_cues = (
            "from now on", "always ", "never ", "do not use", "don't use",
            "output folder", "save to", "only reference", "approved reference",
        )

        # Standing rules (strictly filter out swear-laden/complaint chatter)
        raw_clauses = re.split(r'[\r\n]+|(?<=[\.\!\؟؛])\s+', text)
        for raw in raw_clauses:
            clause = raw.strip(" \t-•*")
            if len(clause) < 8:
                continue
            low = clause.lower()
            if any(bad in low for bad in cls._COMPLAINT_FILTER):
                continue
            if any(cue in low for cue in ar_cues) or any(cue in low for cue in en_cues):
                cleaned = re.sub(r'\s+', ' ', clause).strip()
                if len(cleaned) > 220:
                    cleaned = cleaned[:217].rstrip() + "..."
                if cleaned not in out["standing_rules"]:
                    out["standing_rules"].append(cleaned)

        # Pure software/web app specs must NOT trigger ComfyUI workflow, image, aspect-ratio, or TTS voice locks!
        if is_sw_spec:
            return out

        # 1. Explicit .json ComfyUI workflow reference (require explicit workflow/Comfy cues; skip app data/config JSONs)
        low_all = text.lower()
        wf_cues = ("وورك فلو", "الورك فلو", "workflow", "comfyui", "comfy", "ltx", "wan", "flux", "كومفي")
        has_wf_cue = any(c in low_all for c in wf_cues)
        if has_wf_cue or ".json" in low_all:
            json_matches = re.findall(r'([A-Za-z0-9_\-\.\\/:]+\.json)\b', text, flags=re.IGNORECASE)
            for jm in json_matches:
                cand = cls._sanitize_workflow_ref(jm)
                if not cand:
                    continue
                norm_cand = cand.replace("\\", "/").lower()
                base = os.path.basename(norm_cand)
                if base in cls._SKIP_JSON_NAMES:
                    continue
                is_verified_comfy = False
                if workspace_root and os.path.isdir(workspace_root):
                    try:
                        from core.background_watcher import _resolve_workflow_file, is_comfy_api_workflow
                        p_wf = _resolve_workflow_file(cand, Path(workspace_root))
                        if p_wf and p_wf.is_file():
                            wf_obj = json.loads(p_wf.read_text(encoding="utf-8-sig", errors="ignore"))
                            is_verified_comfy = is_comfy_api_workflow(wf_obj)
                    except Exception:
                        pass
                if (norm_cand.startswith(("data/", "config/", ".")) or not has_wf_cue) and not is_verified_comfy:
                    continue
                out["preferred_workflow"] = cand
                mod = cls._classify_workflow_modality(cand, workspace_root)
                if mod == "video":
                    out["preferred_video_workflow"] = cand
                elif mod == "image":
                    out["preferred_image_workflow"] = cand
                break

        # Resolve named family (e.g. "ltx") when no explicit .json path was given
        ei = out["engine_intent"]
        if not out["preferred_workflow"] and ei.get("requested_family") and workspace_root:
            fam_mod = "image" if ei.get("for_image_only") else "video"
            fam_wf = cls.resolve_family_workflow(ei["requested_family"], workspace_root, modality=fam_mod)
            if fam_wf:
                if fam_mod == "video":
                    out["preferred_video_workflow"] = fam_wf
                else:
                    out["preferred_image_workflow"] = fam_wf
                out["preferred_workflow"] = fam_wf

        # 2. Detect explicit output directory directives
        dir_patterns = [
            r'(?:المسار\s*(?:الجديد\s*و)?المعتمد|في\s+المسار|في\s+المجلد|المجلد\s+المعتمد|احفظ\s+(?:الناتج|النتيجة|الصور|الملفات)?\s*في|save\s+to|output[_\s]*(?:dir|folder))\s*(?:للمخرجات|الحفظ)?\s*[:=]?\s*(?:["\']([A-Za-z]:\\[^"\'\r\n<>|]+|[A-Za-z0-9_\-]+(?:[\\/][A-Za-z0-9_\-\. ]+)+)["\']|([A-Za-z]:\\[^\r\n"\'<>|\u0600-\u06FF]+)|([A-Za-z0-9_\-]+(?:[\\/][A-Za-z0-9_\-\.]+)+))',
        ]
        for pat in dir_patterns:
            m_dir = re.search(pat, text, flags=re.IGNORECASE)
            if m_dir:
                cand_dir = next((g for g in m_dir.groups() if g), "").strip().rstrip("\\/ .,:;")
                if cand_dir and not re.search(r'\.(png|jpg|jpeg|webp|mp4|json|docx|md|txt|py)$', cand_dir, re.I):
                    out["output_dir"] = cand_dir
                    break

        # 3. Extract active reference image (full path OR bare filename in image-reference clauses)
        img_clauses = re.split(
            r'[\r\n،؛]+|\.\s+|\.$|(?=\s+(?:اما|أما|وليس|while|whereas|instead\s+of)\b)',
            text,
            flags=re.IGNORECASE,
        )
        img_ref_cues = (
            "الصورة", "صورة", "المرجع", "مرجعية", "المسار", "باستخدام", "بل الصورة",
            "اضفتها", "المحددة", "كمرجع", "image", "photo", "reference", "use ",
        )
        rej_asset_cues = ("مرفوض", "rejected", "تجاهل", "انس", "غير مقبول", "الغباء", "الخاطئة", "wrong", "وليس", "instead of")
        for clause in img_clauses:
            c_low = clause.lower()
            is_rej = any(k in c_low for k in rej_asset_cues)
            is_app = any(k in c_low for k in ("المعتمدة", "الوحيدة المقبولة", "المقبولة", "المرجع الوحيد", "كمرجع", "اعتماد", "approved", "source of truth"))

            full_imgs = re.findall(r'([A-Za-z]:[\\/][^"\'\r\n<>|`]+?\.(?:png|jpg|jpeg|webp))', clause, flags=re.IGNORECASE)
            bare_imgs = re.findall(r'([A-Za-z0-9_\-\.]+\.(?:png|jpg|jpeg|webp))\b', clause, flags=re.IGNORECASE)

            chosen_cands: List[str] = []
            for fi in full_imgs:
                chosen_cands.append(fi.strip().strip('"\'`'))
            if not chosen_cands:
                for bi in bare_imgs:
                    chosen_cands.append(bi.strip().strip('"\'`'))

            if chosen_cands and not is_rej and (full_imgs or any(k in c_low for k in img_ref_cues)):
                resolved_ref = cls.resolve_workspace_image(chosen_cands[-1], workspace_root)
                if resolved_ref:
                    out["active_reference_image"] = resolved_ref

            for im in bare_imgs:
                fname = im.strip()
                if is_rej and not is_app:
                    if fname not in out["rejected_assets"]:
                        out["rejected_assets"].append(fname)
                elif is_app:
                    if fname not in out["approved_assets"]:
                        out["approved_assets"].append(fname)

        # 4. Complaint-immune aspect ratio, duration, camera framing, voice language & no-TTS extraction
        directive_clauses = re.split(r'[\r\n،؛!\؟]+|\.\s+|\.$|\b(?:بل|لكن|instead|rather)\b', text, flags=re.IGNORECASE)
        complaint_report_pat = re.compile(
            r"(?:^|\s)(?:استلمت|طلع|ظهر|شو\s+بدي|كان\s+فقط|كانت\s+فقط|فقط\s+\d|only\s+\d|was\s+only|got\s+a|received\s+a)",
            re.IGNORECASE,
        )
        for d_cl in directive_clauses:
            d_s = d_cl.strip()
            if not d_s:
                continue
            d_low = d_s.lower()
            is_complaint_rep = bool(complaint_report_pat.search(d_low))

            # Aspect ratio (skip complaint descriptions like "استلمت فيديو عرضي من ميني ماكس")
            if not is_complaint_rep:
                if any(k in d_low for k in ("9:16", "عمودي", "عموديا", "عمودياً", "للريلز", "ريلز", "reels", "shorts", "vertical")):
                    out["default_aspect_ratio"] = "9:16"
                elif any(k in d_low for k in ("16:9", "عرضي", "عرضيا", "افقي", "أفقي", "landscape", "widescreen", "horizontal")):
                    out["default_aspect_ratio"] = "16:9"
                else:
                    for ar_lit in ("4:5", "3:4", "4:3", "1:1", "21:9"):
                        if ar_lit in d_low:
                            out["default_aspect_ratio"] = ar_lit
                            break
                    if not out["default_aspect_ratio"] and any(k in d_low for k in ("مربع", "square")):
                        out["default_aspect_ratio"] = "1:1"

            # Duration (strictly ignore complaint mentions like "شو بدي بفيديو من 5 ثواني" or "كان فقط 3 ثوان")
            if not is_complaint_rep:
                m_dur = re.search(
                    r'(?:ليكن|يكون|خلّ?ي|خلي|اجعل|بمدة|مدة(?:\s+الفيديو)?|زمن(?:\s+الفيديو)?|طول(?:\s+الفيديو)?|duration(?:\s*_?sec)?)\s*(?:هو|تكون|يكون|بحدود|حوالي|[:=])?\s*(\d+(?:\.\d+)?)\s*(?:ثوان[ٍي]?|ثانية|ثانيه|sec|seconds|s\b)?',
                    d_low,
                    flags=re.IGNORECASE,
                )
                if not m_dur:
                    m_dur = re.search(r'(\d+(?:\.\d+)?)\s*(?:ثوان[ٍي]?|ثانية|ثانيه|seconds?)\b', d_low, flags=re.IGNORECASE)
                if m_dur:
                    try:
                        dv = float(m_dur.group(1))
                        if 2.0 <= dv <= 30.0:
                            out["default_duration_sec"] = round(dv, 2)
                    except (TypeError, ValueError):
                        pass

            # No external TTS
            if any(k in d_low for k in ("لا تستخدم tts", "لا تستعمل tts", "بدون tts", "لا داعي ل tts", "no tts", "no external tts", "الكلام في البرومبت", "مباشرة في البرومبت", "بدون فويس اوفر")):
                out["no_external_tts"] = True
            elif any(k in d_low for k in ("استخدم tts", "شغل tts", "توليد صوت منفصل", "use tts")):
                out["no_external_tts"] = False

            # Camera framing (skip negated close-up like "لا تكون اللقطة قريبة بل متوسطة")
            if any(k in d_low for k in ("لقطة متوسطة", "متوسطة", "medium shot")):
                out["camera_framing"] = "Medium shot"
            elif any(k in d_low for k in ("لقطة واسعة", "واسعة", "wide shot")):
                out["camera_framing"] = "Wide shot"
            elif any(k in d_low for k in ("لقطة قريبة", "close-up", "closeup")) and not any(n in d_low for n in ("لا تكون", "ليست", "بدل", "not ", "no ")):
                out["camera_framing"] = "Close-up"

            # Voice / spoken language
            if any(k in d_low for k in ("الالمانية", "الألمانية", "المانية", "ألمانية", "الماني", "ألماني", "german")):
                out["voice_language"] = "German"
            elif any(k in d_low for k in ("المصرية", "مصرية", "مصري", "egyptian arabic", "egyptian dialect")):
                out["voice_language"] = "Egyptian Arabic"
            elif any(k in d_low for k in ("شامية", "سورية", "السورية", "syrian")):
                out["voice_language"] = "Syrian Arabic"
            elif (
                any(k in d_low for k in ("انجليزية", "إنكليزية", "انكليزية", "إنجليزية", "english"))
                and not any(ex in d_low for ex in ("loanwords in english", "english science", "english nouns", "english terms"))
            ):
                out["voice_language"] = "English"

        return out

    @classmethod
    def ingest_user_message(
        cls,
        text: str,
        workspace_root: Optional[str] = None,
        session_state: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Extract directives from user message and persist into MissionStore if anything meaningful changed."""
        state = cls.load(workspace_root, session_state=session_state)
        ext = cls.extract_user_directives(text, workspace_root=workspace_root)
        changed = False

        # Save verbatim detailed specifications (>= 350 chars) so multi-turn/compact never loses stack/API/UI requirements
        raw_text = str(text or "").strip()
        raw_low = raw_text.lower()
        if (
            len(raw_text) >= 350
            and "متابعة للمهمة السابقة" not in raw_text
            and not any(bad in raw_low for bad in cls._COMPLAINT_FILTER)
        ):
            digest = cls._build_spec_digest(raw_text, max_chars=1200)
            if digest and state.get("spec_digest") != digest:
                state["spec_digest"] = digest
                changed = True
            if not state.get("objective"):
                first_line = next((ln.strip(" #-*") for ln in raw_text.splitlines() if ln.strip()), "")
                if first_line:
                    state["objective"] = first_line[:220]
                    changed = True
            if workspace_root and os.path.isdir(workspace_root):
                try:
                    mem_dir = Path(ProjectMemoryStore.get_memory_dir(workspace_root, create=True))
                    spec_path = mem_dir / "project_spec.md"
                    spec_path.write_text(raw_text, encoding="utf-8")
                    if state.get("spec_file") != ".taligent/project_spec.md":
                        state["spec_file"] = ".taligent/project_spec.md"
                        changed = True
                except Exception as _sp_err:
                    logger.debug(f"Could not write project_spec.md: {_sp_err}")

        # Migrate legacy preferred_workflow into video/image slot if unset
        if state.get("preferred_workflow") and not state.get("preferred_video_workflow") and not state.get("preferred_image_workflow"):
            leg_mod = cls._classify_workflow_modality(state["preferred_workflow"], workspace_root)
            if leg_mod == "video":
                state["preferred_video_workflow"] = state["preferred_workflow"]
                changed = True
            elif leg_mod == "image":
                state["preferred_image_workflow"] = state["preferred_workflow"]
                changed = True

        existing_norm = {re.sub(r'\s+', ' ', r.lower()) for r in state["standing_rules"]}
        for rule in ext["standing_rules"]:
            r_norm = re.sub(r'\s+', ' ', rule.lower())
            if r_norm not in existing_norm:
                state["standing_rules"].append(rule)
                existing_norm.add(r_norm)
                changed = True
        if len(state["standing_rules"]) > 12:
            state["standing_rules"] = state["standing_rules"][-12:]

        ei = ext.get("engine_intent") or {}
        if not ext["preferred_workflow"]:
            # Only clear custom workflows when the user affirmatively requested built-in/MiniMax for that modality!
            if ei.get("wants_builtin_video"):
                prev_vid = state.get("preferred_video_workflow") or ""
                if state["preferred_video_workflow"]:
                    state["preferred_video_workflow"] = ""
                    changed = True
                if state["preferred_workflow"] and (state["preferred_workflow"] == prev_vid or cls._classify_workflow_modality(state["preferred_workflow"], workspace_root) == "video"):
                    state["preferred_workflow"] = ""
                    changed = True
                if state["standing_rules"]:
                    filtered_rules = [r for r in state["standing_rules"] if "ltx" not in r.lower()]
                    if len(filtered_rules) != len(state["standing_rules"]):
                        state["standing_rules"] = filtered_rules
                        changed = True
            if ei.get("wants_builtin_image"):
                prev_img = state.get("preferred_image_workflow") or ""
                if state["preferred_image_workflow"]:
                    state["preferred_image_workflow"] = ""
                    changed = True
                if state["preferred_workflow"] and prev_img and state["preferred_workflow"] == prev_img:
                    state["preferred_workflow"] = ""
                    changed = True

        if ei.get("forbids_minimax") and not ext.get("preferred_video_workflow") and not state.get("preferred_video_workflow") and workspace_root:
            auto_vid = cls.resolve_family_workflow(ei.get("requested_family") or "ltx", workspace_root, modality="video")
            if not auto_vid:
                auto_vid = cls.resolve_family_workflow("", workspace_root, modality="video")
            if auto_vid:
                ext["preferred_video_workflow"] = auto_vid
                if not ext["preferred_workflow"]:
                    ext["preferred_workflow"] = auto_vid

        # Apply extracted workflow pins
        for wf_field in ("preferred_video_workflow", "preferred_image_workflow", "preferred_workflow"):
            cand_raw = ext.get(wf_field) or ""
            if cand_raw:
                wf_cand = cls._sanitize_workflow_ref(cand_raw)
                wf_exists = False
                if wf_cand and workspace_root and os.path.exists(workspace_root):
                    p_try = Path(wf_cand) if os.path.isabs(wf_cand) else (Path(workspace_root) / wf_cand)
                    if not (p_try.exists() and p_try.is_file()):
                        from core.background_watcher import _resolve_workflow_file
                        p_alt = _resolve_workflow_file(wf_cand, Path(workspace_root))
                        if p_alt and p_alt.is_file():
                            p_try = p_alt
                    wf_exists = p_try.exists() and p_try.is_file()
                    if wf_exists:
                        try:
                            wf_cand = str(p_try.resolve().relative_to(Path(workspace_root).resolve())).replace("\\", "/")
                        except Exception:
                            wf_cand = str(p_try)
                if wf_cand and (wf_exists or not state[wf_field]):
                    if state[wf_field] != wf_cand:
                        state[wf_field] = wf_cand
                        changed = True

        if not state["preferred_workflow"] and (state["preferred_video_workflow"] or state["preferred_image_workflow"]):
            state["preferred_workflow"] = state["preferred_video_workflow"] or state["preferred_image_workflow"]
            changed = True

        # Apply locked media defaults (newest explicit user directive always wins)
        if ext.get("active_reference_image") and state.get("active_reference_image") != ext["active_reference_image"]:
            state["active_reference_image"] = ext["active_reference_image"]
            changed = True
        if ext.get("default_aspect_ratio") and state.get("default_aspect_ratio") != ext["default_aspect_ratio"]:
            state["default_aspect_ratio"] = ext["default_aspect_ratio"]
            changed = True
        if ext.get("default_duration_sec") is not None and state.get("default_duration_sec") != ext["default_duration_sec"]:
            state["default_duration_sec"] = ext["default_duration_sec"]
            changed = True
        if ext.get("no_external_tts") is not None and state.get("no_external_tts") != bool(ext["no_external_tts"]):
            state["no_external_tts"] = bool(ext["no_external_tts"])
            changed = True
        if ext.get("voice_language") and state.get("voice_language") != ext["voice_language"]:
            state["voice_language"] = ext["voice_language"]
            changed = True
        if ext.get("camera_framing") and state.get("camera_framing") != ext["camera_framing"]:
            state["camera_framing"] = ext["camera_framing"]
            changed = True

        if ext["output_dir"] and state["output_dir"] != ext["output_dir"]:
            state["output_dir"] = ext["output_dir"]
            changed = True

        for a in ext["approved_assets"]:
            if a not in state["approved_assets"]:
                state["approved_assets"].append(a)
                changed = True
        for r in ext["rejected_assets"]:
            if r not in state["rejected_assets"]:
                state["rejected_assets"].append(r)
                changed = True

        if changed:
            return cls.save(state, workspace_root=workspace_root, session_state=session_state)
        if isinstance(session_state, dict) and not session_state:
            session_state.update(state)
        return state

    @classmethod
    def update_from_tool(
        cls,
        action: str,
        *,
        workspace_root: Optional[str] = None,
        session_state: Optional[Dict[str, Any]] = None,
        objective: str = "",
        tasks: Optional[List[Any]] = None,
        step_id: str = "",
        status: str = "",
        notes: str = "",
        rule: str = "",
        preferred_workflow: Optional[str] = None,
        video_workflow: str = "",
        image_workflow: str = "",
        reference_image: str = "",
        aspect_ratio: str = "",
        duration_sec: Optional[float] = None,
        no_external_tts: Optional[bool] = None,
        voice_language: str = "",
        camera_framing: str = "",
        output_dir: str = "",
        approve_asset: str = "",
        reject_asset: str = "",
    ) -> Dict[str, Any]:
        """Mutate MissionStore deterministically from the `project_plan` tool."""
        act = str(action or "status").strip().lower()
        state = cls.load(workspace_root, session_state=session_state)

        def _apply_media_overrides() -> None:
            if video_workflow:
                raw_vw = str(video_workflow).strip()
                if raw_vw.lower() in ("none", "clear", "default", "builtin", "minimax"):
                    state["preferred_video_workflow"] = ""
                else:
                    c_vw = cls._sanitize_workflow_ref(raw_vw)
                    if c_vw:
                        state["preferred_video_workflow"] = c_vw
                        state["preferred_workflow"] = c_vw
            if image_workflow:
                raw_iw = str(image_workflow).strip()
                if raw_iw.lower() in ("none", "clear", "default", "builtin", "minimax"):
                    state["preferred_image_workflow"] = ""
                else:
                    c_iw = cls._sanitize_workflow_ref(raw_iw)
                    if c_iw:
                        state["preferred_image_workflow"] = c_iw
            if reference_image:
                res_img = cls.resolve_workspace_image(reference_image, workspace_root)
                if res_img:
                    state["active_reference_image"] = res_img
            if aspect_ratio and str(aspect_ratio).strip() in cls._ASPECT_RATIOS:
                state["default_aspect_ratio"] = str(aspect_ratio).strip()
            if duration_sec is not None:
                try:
                    dv = float(duration_sec)
                    if 2.0 <= dv <= 30.0:
                        state["default_duration_sec"] = round(dv, 2)
                except (TypeError, ValueError):
                    pass
            if no_external_tts is not None:
                state["no_external_tts"] = bool(no_external_tts)
            if voice_language:
                state["voice_language"] = str(voice_language).strip()[:40]
            if camera_framing:
                state["camera_framing"] = str(camera_framing).strip()[:40]

        if act == "clear":
            state = cls.default_state()
            return cls.save(state, workspace_root=workspace_root, session_state=session_state)

        if act == "set_plan":
            if objective:
                state["objective"] = str(objective).strip()[:300]
            if isinstance(tasks, list):
                new_tasks = []
                for idx, item in enumerate(tasks, 1):
                    if isinstance(item, dict):
                        title = str(
                            item.get("title")
                            or item.get("description")
                            or item.get("task")
                            or item.get("name")
                            or item.get("step")
                            or item.get("label")
                            or ""
                        ).strip()
                        tid = str(item.get("id") or item.get("step_id") or idx).strip() or str(idx)
                        st = str(item.get("status") or "pending").lower()
                        if st not in ("pending", "in_progress", "done", "blocked"):
                            st = "pending"
                        nts = str(item.get("notes") or "")
                    else:
                        title = str(item or "").strip()
                        tid = str(idx)
                        st = "pending"
                        nts = ""
                    if title:
                        new_tasks.append({"id": tid, "title": title[:160], "status": st, "notes": nts[:160]})
                state["tasks"] = new_tasks[:20]
            if rule:
                r_s = str(rule).strip()[:220]
                if r_s and r_s not in state["standing_rules"]:
                    state["standing_rules"].append(r_s)
            if preferred_workflow:
                clean_wf = cls._sanitize_workflow_ref(preferred_workflow)
                if clean_wf:
                    state["preferred_workflow"] = clean_wf
                    mod = cls._classify_workflow_modality(clean_wf, workspace_root)
                    if mod == "video":
                        state["preferred_video_workflow"] = clean_wf
                    elif mod == "image":
                        state["preferred_image_workflow"] = clean_wf
            if output_dir:
                state["output_dir"] = str(output_dir).strip()
            _apply_media_overrides()
            return cls.save(state, workspace_root=workspace_root, session_state=session_state)

        if act in ("update_step", "complete_step", "step"):
            target_id = str(step_id or "").strip()
            target_low = target_id.lower()
            new_st = str(status or ("done" if act == "complete_step" else "in_progress")).strip().lower()
            if new_st not in ("pending", "in_progress", "done", "blocked"):
                new_st = "in_progress"
            matched = False
            for idx, t in enumerate(state["tasks"], 1):
                cur_id = str(t.get("id") or "").strip()
                if target_id and (
                    cur_id == target_id
                    or cur_id.lower() == target_low
                    or target_low in str(t.get("title", "")).lower()
                ):
                    t["status"] = new_st
                    if notes:
                        t["notes"] = str(notes).strip()[:160]
                    matched = True
                    break
            if not matched and target_id.isdigit():
                i0 = int(target_id) - 1
                if 0 <= i0 < len(state["tasks"]):
                    state["tasks"][i0]["status"] = new_st
                    if notes:
                        state["tasks"][i0]["notes"] = str(notes).strip()[:160]
                    matched = True
            return cls.save(state, workspace_root=workspace_root, session_state=session_state)

        if act == "add_rule" and rule:
            r_s = str(rule).strip()[:220]
            if r_s and r_s not in state["standing_rules"]:
                state["standing_rules"].append(r_s)
            return cls.save(state, workspace_root=workspace_root, session_state=session_state)

        if act == "remove_rule" and rule:
            r_low = str(rule).strip().lower()
            state["standing_rules"] = [r for r in state["standing_rules"] if r_low not in r.lower()]
            return cls.save(state, workspace_root=workspace_root, session_state=session_state)

        if act in ("set_config", "config"):
            if preferred_workflow is not None:
                raw_pw = str(preferred_workflow).strip()
                if raw_pw.lower() in ("none", "clear", "default", "builtin", "minimax"):
                    state["preferred_workflow"] = ""
                    state["preferred_video_workflow"] = ""
                    state["preferred_image_workflow"] = ""
                elif raw_pw:
                    clean_wf = cls._sanitize_workflow_ref(raw_pw)
                    if clean_wf:
                        state["preferred_workflow"] = clean_wf
                        mod = cls._classify_workflow_modality(clean_wf, workspace_root)
                        if mod == "video":
                            state["preferred_video_workflow"] = clean_wf
                        elif mod == "image":
                            state["preferred_image_workflow"] = clean_wf
            if output_dir is not None and str(output_dir).strip():
                state["output_dir"] = str(output_dir).strip()
            if approve_asset:
                a_s = str(approve_asset).strip()
                if a_s not in state["approved_assets"]:
                    state["approved_assets"].append(a_s)
                state["rejected_assets"] = [r for r in state["rejected_assets"] if r != a_s]
            if reject_asset:
                r_s = str(reject_asset).strip()
                if r_s not in state["rejected_assets"]:
                    state["rejected_assets"].append(r_s)
                state["approved_assets"] = [a for a in state["approved_assets"] if a != r_s]
            if objective:
                state["objective"] = str(objective).strip()[:300]
            _apply_media_overrides()
            return cls.save(state, workspace_root=workspace_root, session_state=session_state)

        return state

    @classmethod
    def scan_workspace_artifacts(cls, workspace_root: Optional[str]) -> Dict[str, List[str]]:
        """Bounded fast read-only scan of blueprints (.md/.docx/.txt/.pdf), ComfyUI workflows (.json), and skills/."""
        res: Dict[str, List[str]] = {"blueprints": [], "custom_workflows": [], "skill_docs": []}
        if not workspace_root or not os.path.isdir(workspace_root):
            return res

        root_p = Path(workspace_root)
        bp_cues = (
            "plan", "blueprint", "prompt", "script", "roadmap", "bible",
            "instruction", "readme", "skill", "خطة", "دستور", "برومبت", "مخطط", "سيناريو",
        )
        inspected_count = 0
        try:
            for cur_dir, dirnames, filenames in os.walk(root_p):
                rel_dir = Path(cur_dir).relative_to(root_p)
                depth = len(rel_dir.parts)
                dirnames[:] = [d for d in sorted(dirnames) if d not in cls._SKIP_DIRS and not d.startswith(".")]
                if depth >= 2:
                    dirnames[:] = []

                in_skills_dir = bool(rel_dir.parts and rel_dir.parts[0].lower() == "skills")
                for fn in sorted(filenames):
                    inspected_count += 1
                    if inspected_count > 250:
                        return res
                    fp = Path(cur_dir) / fn
                    rel_s = fp.relative_to(root_p).as_posix()
                    ext = fp.suffix.lower()
                    fn_low = fn.lower()

                    if in_skills_dir and len(res["skill_docs"]) < 8:
                        if ext in (".md", ".txt", ".py", ".json"):
                            res["skill_docs"].append(rel_s)
                    elif ext in (".md", ".docx", ".txt", ".pdf") and len(res["blueprints"]) < 10:
                        if any(c in fn_low for c in bp_cues):
                            res["blueprints"].append(rel_s)
                    elif ext == ".json" and fn_low not in cls._SKIP_JSON_NAMES and len(res["custom_workflows"]) < 8:
                        try:
                            if fp.stat().st_size <= 524_288:
                                parsed = json.loads(fp.read_text(encoding="utf-8", errors="ignore"))
                                if isinstance(parsed, dict):
                                    api_nodes = sum(
                                        1 for v in parsed.values()
                                        if isinstance(v, dict) and isinstance(v.get("class_type"), str)
                                    )
                                    if api_nodes >= 2:
                                        try:
                                            from core.background_watcher import validate_comfy_workflow
                                            val = validate_comfy_workflow(parsed, base_url=None)
                                            if not val.get("valid", True):
                                                summ = str(val.get("summary") or "invalid nodes").strip()[:90]
                                                res["custom_workflows"].append(f"{rel_s} [BROKEN/INVALID: {summ}]")
                                            else:
                                                res["custom_workflows"].append(rel_s)
                                        except Exception:
                                            res["custom_workflows"].append(rel_s)
                                    elif isinstance(parsed.get("nodes"), list) and isinstance(parsed.get("links"), list):
                                        res["custom_workflows"].append(f"{rel_s} [UI-format: needs Export API Format]")
                        except Exception:
                            pass
        except Exception as e:
            logger.debug(f"Workspace artifact scan warning: {e}")
        return res

    @classmethod
    def render_anchor(cls, state: Optional[Dict[str, Any]], workspace_root: Optional[str] = None) -> str:
        """Render a compact, high-signal Mission & Task Supervisor Anchor prioritizing locked settings first."""
        st = cls._normalize_state(state)
        artifacts = cls.scan_workspace_artifacts(workspace_root)

        has_locked = bool(
            st["preferred_video_workflow"]
            or st["preferred_image_workflow"]
            or st["preferred_workflow"]
            or st["active_reference_image"]
            or st["default_aspect_ratio"]
            or st["default_duration_sec"] is not None
            or st["no_external_tts"]
            or st["voice_language"]
            or st["camera_framing"]
            or st["output_dir"]
        )
        has_any = bool(
            has_locked
            or st["objective"]
            or st["spec_file"]
            or st["spec_digest"]
            or st["standing_rules"]
            or st["tasks"]
            or st["approved_assets"]
            or st["rejected_assets"]
            or artifacts["blueprints"]
            or artifacts["custom_workflows"]
            or artifacts["skill_docs"]
        )
        if not has_any:
            return ""

        lines = ["MISSION & TASK SUPERVISOR ANCHOR (PERSISTENT — NEVER FORGET ACROSS TURNS):"]

        if st["spec_file"] or st["spec_digest"]:
            sp_hdr = st["spec_file"] or ".taligent/project_spec.md"
            lines.append(f"PROJECT SPECIFICATION (VERBATIM SPEC SAVED AT '{sp_hdr}' — CALL read_file FOR FULL DETAILS):")
            if st["spec_digest"]:
                for dln in st["spec_digest"].splitlines():
                    lines.append(f"  {dln}")

        if has_locked:
            lines.append("LOCKED MEDIA & WORKFLOW SETTINGS (HARD-ENFORCED BY SUPERVISOR — ALWAYS OBEY):")
            vid_wf = st["preferred_video_workflow"] or (
                st["preferred_workflow"] if cls._classify_workflow_modality(st["preferred_workflow"], workspace_root) == "video" else ""
            )
            img_wf = st["preferred_image_workflow"]
            if vid_wf:
                lines.append(f"- Video Workflow (MANDATORY for i2v/t2v — NEVER use MiniMax): `{vid_wf}`")
            if img_wf:
                lines.append(f"- Image Workflow: `{img_wf}`")
            elif st["preferred_workflow"] and st["preferred_workflow"] != vid_wf:
                lines.append(f"- Preferred Workflow: `{st['preferred_workflow']}`")
            if st["active_reference_image"]:
                lines.append(f"- Active Reference Image (MANDATORY): `{st['active_reference_image']}`")
            if st["default_aspect_ratio"]:
                lines.append(f"- Locked Aspect Ratio: `{st['default_aspect_ratio']}`")
            if st["default_duration_sec"] is not None:
                dur_disp = int(st["default_duration_sec"]) if float(st["default_duration_sec"]).is_integer() else st["default_duration_sec"]
                lines.append(f"- Locked Video Duration: `{dur_disp}` seconds")
            if st["no_external_tts"]:
                lines.append("- External TTS (`tts_studio_tool`): DISABLED — write ALL dialogue & audio cues directly inside `prompt`!")
            if st["camera_framing"]:
                lines.append(f"- Camera Framing: `{st['camera_framing']}`")
            if st["voice_language"]:
                lines.append(f"- Spoken Dialogue Language: `{st['voice_language']}`")
            if st["output_dir"]:
                lines.append(f"- Approved Output Directory: `{st['output_dir']}`")

        if st["objective"]:
            lines.append(f"- Objective: {st['objective']}")
        if st["standing_rules"]:
            lines.append("- Standing User Rules (MANDATORY — obey on every turn):")
            for r in st["standing_rules"][-6:]:
                lines.append(f"  * {r}")
        if st["tasks"]:
            lines.append("- Active Plan Checklist (update via `project_plan`):")
            sym_map = {"done": "[x]", "in_progress": "[>]", "blocked": "[!]", "pending": "[ ]"}
            for t in st["tasks"][:12]:
                note_s = f" ({t['notes']})" if t.get("notes") else ""
                lines.append(f"  {sym_map.get(t['status'], '[ ]')} {t['id']}. {t['title']}{note_s}")
        if st["approved_assets"]:
            lines.append(f"- Approved Reference Assets: {', '.join(st['approved_assets'][-5:])}")
        if st["rejected_assets"]:
            lines.append(f"- Rejected Assets (DO NOT reuse): {', '.join(st['rejected_assets'][-5:])}")
        if artifacts["custom_workflows"]:
            valid_wfs = [w for w in artifacts["custom_workflows"] if "[BROKEN/INVALID" not in w and "[UI-format" not in w]
            broken_or_ui_wfs = [w for w in artifacts["custom_workflows"] if "[BROKEN/INVALID" in w or "[UI-format" in w]
            if valid_wfs:
                lines.append("- Valid Custom ComfyUI Workflows on Disk: " + ", ".join(valid_wfs[:5]))
            if broken_or_ui_wfs:
                lines.append("- Broken/UI ComfyUI JSONs on Disk (BROKEN — DO NOT USE): " + ", ".join(broken_or_ui_wfs[:3]))
        if artifacts["blueprints"]:
            lines.append("- Project Blueprints & Prompt Docs on Disk: " + ", ".join(artifacts["blueprints"][:6]))
        if artifacts["skill_docs"]:
            lines.append("- Project Skills Docs (`skills/`): " + ", ".join(artifacts["skill_docs"][:6]))

        rendered = "\n".join(lines)
        if len(rendered) > 3000:
            rendered = rendered[:2965].rstrip() + "\n  ... [anchor trimmed]"
        return rendered + "\n\n"
