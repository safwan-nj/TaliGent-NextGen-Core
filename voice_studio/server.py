"""
TaliGent Voice Studio — Standalone Production TTS & Voice Cloning Server.

Supports:
  1. Microsoft Edge Neural TTS (edge_tts)
  2. ElevenLabs HD API
  3. Local XTTS v2 Voice Cloning (reusing repo's isolated voices_env when available)

Binds strictly to 127.0.0.1:4350 (overridable via VOICE_STUDIO_PORT).
"""

from __future__ import annotations

import asyncio
import base64
import datetime
import importlib.util
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


STUDIO_DIR = Path(__file__).resolve().parent
REPO_ROOT = STUDIO_DIR.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
DATA_DIR = STUDIO_DIR / "data"
STATIC_DIR = STUDIO_DIR / "static"
SAMPLES_DIR = STUDIO_DIR / "samples"
OUTPUTS_DIR = STUDIO_DIR / "outputs"
PREVIEWS_DIR = DATA_DIR / "previews"

SETTINGS_FILE = DATA_DIR / "settings.json"
HISTORY_FILE = DATA_DIR / "history.json"
EDGE_CACHE_FILE = DATA_DIR / "edge_voices_cache.json"
ELEVEN_CACHE_FILE = DATA_DIR / "elevenlabs_voices_cache.json"

EDGE_SOURCE_FILES = [
    EDGE_CACHE_FILE,
    REPO_ROOT / "data" / "edge_voices.json",
    REPO_ROOT / "web_ui" / "src" / "data" / "default_edge_voices.json",
]
ELEVEN_SOURCE_FILES = [
    ELEVEN_CACHE_FILE,
    REPO_ROOT / "data" / "elevenlabs_voices.json",
    REPO_ROOT / "web_ui" / "src" / "data" / "default_eleven_voices.json",
]
REPO_VOICES_DIR = REPO_ROOT / "data" / "voices"
CLONE_PYTHON = REPO_ROOT / "data" / "voices_env" / "Scripts" / "python.exe"
CLONE_SCRIPT = REPO_ROOT / "data" / "voices_env" / "clone_voice.py"
CLONE_MODEL_DIR = REPO_ROOT / "data" / "voices_env" / "models" / "xtts_v2"

DEFAULT_PORT = int(os.environ.get("VOICE_STUDIO_PORT", "4350") or "4350")
MAX_UPLOAD_BYTES = 25 * 1024 * 1024
MAX_HISTORY_ITEMS = 200

DEFAULT_SETTINGS: Dict[str, Any] = {
    "eleven_api_key": "",
    "eleven_model_id": "eleven_multilingual_v2",
    "eleven_voice_id": "IES4nrmZdUBHByLBde0P",
    "eleven_stability": 0.50,
    "eleven_similarity_boost": 0.75,
    "eleven_style": 0.0,
    "eleven_speed": 1.0,
    "edge_voice_id": "ar-JO-TaimNeural",
    "edge_voice_id_ar": "ar-JO-TaimNeural",
    "edge_voice_id_en": "en-US-AndrewMultilingualNeural",
    "edge_voice_id_de": "de-DE-FlorianMultilingualNeural",
    "edge_auto_mixed": True,
    "edge_rate": 0,
    "edge_pitch": 0,
    "clone_sample": "default_arabic.wav",
    "clone_lang": "ar",
    "clone_temperature": 0.62,
    "clone_speed": 0.95,
    "clone_device": "auto",
}


def ensure_dirs() -> None:
    for d in (DATA_DIR, STATIC_DIR, SAMPLES_DIR, OUTPUTS_DIR, PREVIEWS_DIR):
        d.mkdir(parents=True, exist_ok=True)


def mask_key(raw: str) -> str:
    clean = str(raw or "").strip()
    if not clean:
        return ""
    if len(clean) <= 4:
        return "*" * len(clean)
    return ("*" * min(12, len(clean) - 4)) + clean[-4:]


def read_json(path: Path, default: Any) -> Any:
    if not path.is_file():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return default


def write_json_atomic(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def load_settings() -> Dict[str, Any]:
    raw = read_json(SETTINGS_FILE, {})
    merged = dict(DEFAULT_SETTINGS)
    if isinstance(raw, dict):
        for k, v in raw.items():
            if k in DEFAULT_SETTINGS and v is not None:
                merged[k] = v
    env_key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if env_key and not merged.get("eleven_api_key"):
        merged["eleven_api_key"] = env_key
    return merged


def public_settings(st: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    s = dict(st or load_settings())
    raw_key = str(s.get("eleven_api_key") or "").strip()
    s["eleven_api_key_masked"] = mask_key(raw_key)
    s["has_eleven_key"] = bool(raw_key)
    s.pop("eleven_api_key", None)
    return s


def save_settings_patch(patch: Dict[str, Any]) -> Dict[str, Any]:
    cur = load_settings()
    if not isinstance(patch, dict):
        return public_settings(cur)

    if patch.get("clear_eleven_api_key") is True:
        cur["eleven_api_key"] = ""
    elif "eleven_api_key" in patch:
        cand = str(patch.get("eleven_api_key") or "").strip()
        # Preserve stored key if client echoes back masked placeholder or empty string
        if cand and "*" not in cand:
            cur["eleven_api_key"] = cand

    float_bounds = {
        "eleven_stability": (0.0, 1.0),
        "eleven_similarity_boost": (0.0, 1.0),
        "eleven_style": (0.0, 1.0),
        "eleven_speed": (0.7, 1.2),
        "clone_temperature": (0.05, 1.0),
        "clone_speed": (0.5, 2.0),
    }
    int_bounds = {
        "edge_rate": (-50, 100),
        "edge_pitch": (-50, 50),
    }
    if "clone_device" in patch:
        dev_val = str(patch["clone_device"] or "auto").strip().lower()
        if dev_val in ("auto", "cuda", "cpu"):
            cur["clone_device"] = dev_val
    if "edge_auto_mixed" in patch:
        cur["edge_auto_mixed"] = bool(patch["edge_auto_mixed"])

    str_keys = (
        "eleven_model_id",
        "eleven_voice_id",
        "edge_voice_id",
        "edge_voice_id_ar",
        "edge_voice_id_en",
        "edge_voice_id_de",
        "clone_sample",
        "clone_lang",
    )

    for k, (lo, hi) in float_bounds.items():
        if k in patch:
            try:
                cur[k] = max(lo, min(hi, float(patch[k])))
            except (TypeError, ValueError):
                pass

    for k, (lo, hi) in int_bounds.items():
        if k in patch:
            try:
                cur[k] = max(lo, min(hi, int(float(patch[k]))))
            except (TypeError, ValueError):
                pass

    for k in str_keys:
        if k in patch and patch[k] is not None:
            val = str(patch[k]).strip()
            if val:
                cur[k] = val[:120]

    # Remember preferred voice per language automatically for mixed-language reading
    ev = str(cur.get("edge_voice_id") or "")
    if ev.startswith("ar-"):
        cur["edge_voice_id_ar"] = ev
    elif ev.startswith("en-"):
        cur["edge_voice_id_en"] = ev
    elif ev.startswith("de-"):
        cur["edge_voice_id_de"] = ev

    write_json_atomic(SETTINGS_FILE, cur)
    return public_settings(cur)


def sanitize_filename(name: str) -> str:
    base = Path(str(name or "").replace("\\", "/")).name
    clean = re.sub(r"[^A-Za-z0-9._\-\u0600-\u06FF]+", "_", base).strip("._")
    return clean[:120]


def list_clone_samples() -> List[Dict[str, Any]]:
    from core.features import feature_manager
    voice_pro = feature_manager.get_provider("voice_pro")
    if voice_pro and feature_manager.is_enabled("voice_cloning_xtts"):
        return voice_pro.list_studio_clone_samples()
    return []


def resolve_sample_path(filename: str) -> Optional[Path]:
    from core.features import feature_manager
    voice_pro = feature_manager.get_provider("voice_pro")
    if voice_pro and feature_manager.is_enabled("voice_cloning_xtts"):
        return voice_pro.resolve_clone_sample_path(filename)
    clean = Path(str(filename or "").replace("\\", "/")).name
    if not clean or clean in (".", ".."):
        return None
    for folder in (SAMPLES_DIR, REPO_VOICES_DIR):
        cand = folder / clean
        try:
            cand_res = cand.resolve()
            if folder.is_dir() and cand_res.is_file() and cand_res.parent == folder.resolve():
                return cand_res
        except Exception:
            continue
    return None


CURATED_EDGE_VOICES: List[Dict[str, str]] = [
    {"id": "en-US-AndrewMultilingualNeural", "name": "Microsoft AndrewMultilingual Online (Natural) - English (United States)", "gender": "Male", "locale": "en-US"},
    {"id": "en-US-AvaMultilingualNeural", "name": "Microsoft AvaMultilingual Online (Natural) - English (United States)", "gender": "Female", "locale": "en-US"},
    {"id": "en-US-BrianMultilingualNeural", "name": "Microsoft BrianMultilingual Online (Natural) - English (United States)", "gender": "Male", "locale": "en-US"},
    {"id": "en-US-EmmaMultilingualNeural", "name": "Microsoft EmmaMultilingual Online (Natural) - English (United States)", "gender": "Female", "locale": "en-US"},
    {"id": "en-US-GuyNeural", "name": "Microsoft Guy Online (Natural) - English (United States)", "gender": "Male", "locale": "en-US"},
    {"id": "en-US-JennyNeural", "name": "Microsoft Jenny Online (Natural) - English (United States)", "gender": "Female", "locale": "en-US"},
    {"id": "en-US-AriaNeural", "name": "Microsoft Aria Online (Natural) - English (United States)", "gender": "Female", "locale": "en-US"},
    {"id": "en-GB-RyanNeural", "name": "Microsoft Ryan Online (Natural) - English (United Kingdom)", "gender": "Male", "locale": "en-GB"},
    {"id": "en-GB-SoniaNeural", "name": "Microsoft Sonia Online (Natural) - English (United Kingdom)", "gender": "Female", "locale": "en-GB"},
    {"id": "de-DE-FlorianMultilingualNeural", "name": "Microsoft FlorianMultilingual Online (Natural) - German (Germany)", "gender": "Male", "locale": "de-DE"},
    {"id": "de-DE-SeraphinaMultilingualNeural", "name": "Microsoft SeraphinaMultilingual Online (Natural) - German (Germany)", "gender": "Female", "locale": "de-DE"},
    {"id": "de-DE-ConradNeural", "name": "Microsoft Conrad Online (Natural) - German (Germany)", "gender": "Male", "locale": "de-DE"},
    {"id": "de-DE-KatjaNeural", "name": "Microsoft Katja Online (Natural) - German (Germany)", "gender": "Female", "locale": "de-DE"},
    {"id": "de-DE-KillianNeural", "name": "Microsoft Killian Online (Natural) - German (Germany)", "gender": "Male", "locale": "de-DE"},
    {"id": "de-DE-AmalaNeural", "name": "Microsoft Amala Online (Natural) - German (Germany)", "gender": "Female", "locale": "de-DE"},
    {"id": "de-AT-JonasNeural", "name": "Microsoft Jonas Online (Natural) - German (Austria)", "gender": "Male", "locale": "de-AT"},
    {"id": "de-AT-IngridNeural", "name": "Microsoft Ingrid Online (Natural) - German (Austria)", "gender": "Female", "locale": "de-AT"},
    {"id": "de-CH-JanNeural", "name": "Microsoft Jan Online (Natural) - German (Switzerland)", "gender": "Male", "locale": "de-CH"},
    {"id": "de-CH-LeniNeural", "name": "Microsoft Leni Online (Natural) - German (Switzerland)", "gender": "Female", "locale": "de-CH"},
]


def _edge_voice_sort_key(item: Dict[str, Any]) -> Tuple[int, int, str, str]:
    loc = str(item.get("locale") or "")
    vid = str(item.get("id") or "")
    name = str(item.get("name") or "")
    if loc.startswith("ar"):
        lang_rank = 0
    elif loc.startswith("en"):
        lang_rank = 1
    elif loc.startswith("de"):
        lang_rank = 2
    else:
        lang_rank = 3
    multi_rank = 0 if ("multilingual" in vid.lower() or "multilingual" in name.lower()) else 1
    return (lang_rank, multi_rank, loc, vid)


def _merge_curated_edge_voices(voices: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    by_id: Dict[str, Dict[str, Any]] = {}
    for entry in voices:
        if not isinstance(entry, dict):
            continue
        vid = str(entry.get("id") or "").strip()
        if not vid:
            continue
        loc = str(entry.get("locale") or "").strip()
        if not loc and "-" in vid:
            parts = vid.split("-")
            if len(parts) >= 2:
                loc = f"{parts[0]}-{parts[1]}"
        by_id[vid] = {
            "id": vid,
            "name": str(entry.get("name") or vid),
            "gender": str(entry.get("gender") or ""),
            "locale": loc,
        }
    for cur in CURATED_EDGE_VOICES:
        by_id.setdefault(cur["id"], dict(cur))
    merged = list(by_id.values())
    merged.sort(key=_edge_voice_sort_key)
    return merged


def get_edge_voices(refresh: bool = False) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    if refresh:
        if importlib.util.find_spec("edge_tts") is None:
            return [], "edge_tts package is not installed in this Python environment."
        try:
            import edge_tts

            async def _fetch():
                return await edge_tts.list_voices()

            raw = asyncio.run(_fetch())
            norm = []
            for v in raw:
                if not isinstance(v, dict):
                    continue
                short_id = str(v.get("ShortName") or "").strip()
                if not short_id:
                    continue
                norm.append({
                    "id": short_id,
                    "name": str(v.get("FriendlyName") or short_id),
                    "gender": str(v.get("Gender") or ""),
                    "locale": str(v.get("Locale") or ""),
                })
            if norm:
                norm = _merge_curated_edge_voices(norm)
                write_json_atomic(EDGE_CACHE_FILE, norm)
                return norm, None
        except Exception as exc:
            return [], f"Failed to refresh Edge voices: {exc}"

    for src in EDGE_SOURCE_FILES:
        data = read_json(src, None)
        if isinstance(data, list) and data:
            return _merge_curated_edge_voices(data), None
    return _merge_curated_edge_voices([]), None


def get_eleven_voices(refresh: bool = False) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    from core.features import feature_manager
    voice_pro = feature_manager.get_provider("voice_pro")
    if refresh:
        if not voice_pro or not feature_manager.is_enabled("elevenlabs_tts"):
            return [], "ميزة ElevenLabs HD متاحة في نسخة TaliGent Pro."
        st = load_settings()
        api_key = str(st.get("eleven_api_key") or "").strip()
        if not api_key:
            return [], "ElevenLabs API key is not configured yet."
        ok, norm, err = voice_pro.verify_eleven_key_sync(api_key, save_to_data=True)
        if ok and norm:
            write_json_atomic(ELEVEN_CACHE_FILE, norm)
            return norm, None
        return [], err or "ElevenLabs returned an empty voice list."

    if voice_pro and feature_manager.is_enabled("elevenlabs_tts"):
        cached = voice_pro.list_eleven_voices()
        if cached:
            return cached, None
    for src in ELEVEN_SOURCE_FILES:
        data = read_json(src, None)
        if isinstance(data, list) and data:
            return data, None
    return [], None


def load_history() -> List[Dict[str, Any]]:
    raw = read_json(HISTORY_FILE, [])
    if not isinstance(raw, list):
        return []
    return [item for item in raw if isinstance(item, dict) and item.get("filename")]


def save_history(items: List[Dict[str, Any]]) -> None:
    write_json_atomic(HISTORY_FILE, items[:MAX_HISTORY_ITEMS])


def detect_compute_device() -> Dict[str, Any]:
    """Probe the isolated XTTS Python runtime when Pro voice cloning is enabled."""
    from core.features import feature_manager
    voice_pro = feature_manager.get_provider("voice_pro")
    if voice_pro and feature_manager.is_enabled("voice_cloning_xtts"):
        return voice_pro.check_clone_readiness().get("compute", {"cuda_available": False, "gpu_name": "", "recommended_device": "cpu"})
    return {"cuda_available": False, "gpu_name": "", "recommended_device": "cpu"}


def check_health() -> Dict[str, Any]:
    from core.features import feature_manager
    st = load_settings()
    edge_ok = importlib.util.find_spec("edge_tts") is not None
    voice_pro = feature_manager.get_provider("voice_pro")
    if voice_pro and feature_manager.is_enabled("voice_cloning_xtts"):
        readiness = voice_pro.check_clone_readiness()
        clone_ready = bool(readiness.get("clone_ready"))
        model_ok = bool(readiness.get("clone_model_ready"))
        compute = readiness.get("compute", {"cuda_available": False, "gpu_name": "", "recommended_device": "cpu"})
        samples = list_clone_samples()
    else:
        clone_ready = False
        model_ok = False
        compute = {"cuda_available": False, "gpu_name": "", "recommended_device": "cpu"}
        samples = []
    return {
        "ok": True,
        "port": DEFAULT_PORT,
        "edition": feature_manager.edition,
        "is_pro": feature_manager.is_pro,
        "features": feature_manager.get_features_map(),
        "edge_available": edge_ok,
        "eleven_configured": bool(feature_manager.is_enabled("elevenlabs_tts") and str(st.get("eleven_api_key") or "").strip()),
        "clone_ready": clone_ready,
        "clone_model_ready": model_ok,
        "sample_count": len(samples),
        "compute": compute,
    }


_SCRIPT_TOKEN_RE = re.compile(
    r"([\u0621-\u064A\u064B-\u065F\u066E-\u06D3\u06FA-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]+|"
    r"[A-Za-zÀ-ÖØ-öø-ÿßẞ]+)"
)
_AR_CHAR_RE = re.compile(r"[\u0621-\u064A\u066E-\u06D3\u06FA-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")
_DE_SPECIAL_CHARS = set("äöüßÄÖÜẞ")
_DE_WORDS = {
    "der", "die", "das", "den", "dem", "des", "ein", "eine", "einen", "einem", "einer", "eines",
    "und", "oder", "aber", "nicht", "kein", "keine", "ist", "sind", "war", "waren", "wird", "werden",
    "wurde", "hat", "haben", "ich", "du", "wir", "ihr", "mein", "meine", "dein", "deine", "ihre",
    "unsere", "mit", "für", "von", "zu", "zum", "zur", "auf", "aus", "bei", "nach", "über", "unter",
    "durch", "ohne", "gegen", "hallo", "guten", "morgen", "abend", "danke", "bitte", "sehr", "auch",
    "noch", "nur", "schon", "wie", "was", "wer", "wo", "wann", "warum", "heißt", "heisst", "heiße",
    "heisse", "willkommen", "eigenständige", "sprachsynthese", "umgebung", "jetzt", "einsatzbereit",
    "deutsch", "gut", "gute", "sprache", "probe", "beispiel", "können", "müssen", "möchte",
}
_EN_WORDS = {
    "the", "and", "or", "but", "not", "is", "are", "was", "were", "will", "be", "have", "has", "had",
    "this", "that", "these", "those", "for", "from", "with", "into", "about", "welcome", "to", "your",
    "standalone", "neural", "speech", "voice", "studio", "ready", "hello", "world", "please", "thank",
    "you", "we", "they", "english", "sample", "project", "local", "cloning",
}


def _detect_latin_language(text: str, default_latin: str = "en") -> str:
    if any(ch in _DE_SPECIAL_CHARS for ch in text):
        return "de"
    words = re.findall(r"[a-zA-ZäöüßÄÖÜ]+", text.lower())
    de_hits = sum(1 for w in words if w in _DE_WORDS)
    en_hits = sum(1 for w in words if w in _EN_WORDS)
    if de_hits > en_hits:
        return "de"
    if en_hits > de_hits:
        return "en"
    return default_latin if default_latin in ("en", "de") else "en"


def split_mixed_language_segments(
    text: str,
    default_lang: str = "ar",
    default_latin: str = "en",
) -> List[Tuple[str, str]]:
    """Split text into script-coherent (lang, chunk) runs for natural multi-language Edge TTS."""
    raw = str(text or "").strip()
    if not raw:
        return []

    parts = _SCRIPT_TOKEN_RE.split(raw)
    tagged: List[Tuple[str, str]] = []
    for part in parts:
        if not part:
            continue
        if _SCRIPT_TOKEN_RE.fullmatch(part):
            kind = "ar" if _AR_CHAR_RE.search(part) else "latin"
        else:
            kind = "neutral"
        tagged.append((kind, part))

    # Merge contiguous same-script tokens across neutral whitespace/digits/punctuation
    runs: List[Tuple[str, str]] = []
    pending_lead = ""
    i = 0
    while i < len(tagged):
        kind, chunk = tagged[i]
        if kind == "neutral":
            if not runs:
                pending_lead += chunk
            else:
                prev_kind, prev_text = runs[-1]
                next_kind = tagged[i + 1][0] if i + 1 < len(tagged) else ""
                if next_kind == prev_kind:
                    runs[-1] = (prev_kind, prev_text + chunk)
                else:
                    # Keep clause-ending punctuation/digits on previous run; opening brackets/spaces go to next
                    m_ws = re.match(r"^(.*?)(\s+['\"(\[{«]*)$", chunk, re.DOTALL)
                    if m_ws:
                        runs[-1] = (prev_kind, prev_text + m_ws.group(1))
                        pending_lead += m_ws.group(2)
                    else:
                        runs[-1] = (prev_kind, prev_text + chunk)
        else:
            merged_chunk = pending_lead + chunk
            pending_lead = ""
            if runs and runs[-1][0] == kind:
                runs[-1] = (kind, runs[-1][1] + merged_chunk)
            else:
                runs.append((kind, merged_chunk))
        i += 1

    if pending_lead:
        if runs:
            runs[-1] = (runs[-1][0], runs[-1][1] + pending_lead)
        else:
            return [(default_lang, pending_lead.strip())]

    out: List[Tuple[str, str]] = []
    for kind, chunk in runs:
        cleaned = chunk.strip()
        if not cleaned or not re.search(r"[0-9A-Za-zÀ-ÖØ-öø-ÿßẞ\u0621-\u064A\u066E-\u06D3\u06FA-\u06FF]", cleaned):
            continue
        lang = "ar" if kind == "ar" else _detect_latin_language(cleaned, default_latin=default_latin)
        if out and out[-1][0] == lang:
            out[-1] = (lang, f"{out[-1][1]} {cleaned}")
        else:
            out.append((lang, cleaned))

    return out or [(default_lang, raw)]


def _strip_id3v2_tag(mp3_bytes: bytes) -> bytes:
    if len(mp3_bytes) >= 10 and mp3_bytes[:3] == b"ID3":
        size = (
            ((mp3_bytes[6] & 0x7F) << 21)
            | ((mp3_bytes[7] & 0x7F) << 14)
            | ((mp3_bytes[8] & 0x7F) << 7)
            | (mp3_bytes[9] & 0x7F)
        )
        footer = 10 if (mp3_bytes[5] & 0x10) else 0
        offset = 10 + size + footer
        if offset < len(mp3_bytes):
            return mp3_bytes[offset:]
    return mp3_bytes


def synthesize_edge(
    text: str,
    voice_id: str,
    rate_pct: int,
    pitch_hz: int,
    out_path: Path,
    *,
    auto_mixed: bool = True,
    ar_voice: str = "ar-JO-TaimNeural",
    en_voice: str = "en-US-AndrewMultilingualNeural",
    de_voice: str = "de-DE-FlorianMultilingualNeural",
) -> List[str]:
    if importlib.util.find_spec("edge_tts") is None:
        raise RuntimeError("حزمة edge_tts غير مثبتة في بيئة بايثون الحالية (pip install edge-tts).")
    import edge_tts

    rate_str = f"{'+' if rate_pct >= 0 else ''}{int(rate_pct)}%"
    pitch_str = f"{'+' if pitch_hz >= 0 else ''}{int(pitch_hz)}Hz"

    voice_lang = (voice_id.split("-")[0] if "-" in voice_id else "ar").lower()
    default_latin = "de" if voice_lang == "de" else "en"

    if auto_mixed:
        segments = split_mixed_language_segments(text, default_lang=voice_lang or "ar", default_latin=default_latin)
    else:
        segments = [(voice_lang or "ar", text)]

    # Respect explicitly selected non-Arabic voice for pure-Latin text
    has_ar_seg = any(lang == "ar" for lang, _ in segments)
    seg_jobs: List[Tuple[str, str]] = []
    for seg_lang, seg_text in segments:
        if not auto_mixed:
            chosen = voice_id
        elif seg_lang == voice_lang:
            chosen = voice_id
        elif seg_lang == "ar":
            chosen = ar_voice or voice_id
        elif seg_lang == "de":
            chosen = voice_id if (not has_ar_seg and voice_lang in ("en", "de")) else (de_voice or voice_id)
        else:
            chosen = voice_id if (not has_ar_seg and voice_lang in ("en", "de")) else (en_voice or voice_id)

        if seg_jobs and seg_jobs[-1][0] == chosen:
            seg_jobs[-1] = (chosen, f"{seg_jobs[-1][1]} {seg_text}")
        else:
            seg_jobs.append((chosen, seg_text))

    async def _run_segments() -> bytes:
        joined = bytearray()
        for idx, (seg_voice, seg_text) in enumerate(seg_jobs):
            comm = edge_tts.Communicate(seg_text, seg_voice, rate=rate_str, pitch=pitch_str)
            seg_buf = bytearray()
            async for msg in comm.stream():
                if msg.get("type") == "audio":
                    seg_buf.extend(msg.get("data") or b"")
            if seg_buf:
                chunk_bytes = bytes(seg_buf) if idx == 0 else _strip_id3v2_tag(bytes(seg_buf))
                joined.extend(chunk_bytes)
        return bytes(joined)

    audio_bytes = asyncio.run(_run_segments())
    if not audio_bytes or len(audio_bytes) < 100:
        raise RuntimeError("Edge TTS returned empty audio.")
    out_path.write_bytes(audio_bytes)

    used: List[str] = []
    for v, _ in seg_jobs:
        if v not in used:
            used.append(v)
    return used


def synthesize_elevenlabs(
    text: str,
    voice_id: str,
    api_key: str,
    model_id: str,
    stability: float,
    similarity_boost: float,
    style: float,
    speed: float,
    out_path: Path,
) -> None:
    from core.features import feature_manager
    voice_pro = feature_manager.get_provider("voice_pro")
    if not voice_pro or not feature_manager.is_enabled("elevenlabs_tts"):
        raise RuntimeError("ميزة ElevenLabs HD متاحة في نسخة TaliGent Pro. يمكنك استخدام محرك Edge TTS العصبي المجاني فوراً.")
    voice_pro.synthesize_eleven_mp3_sync(
        text=text,
        voice_id=voice_id,
        api_key=api_key,
        model_id=model_id,
        stability=stability,
        similarity_boost=similarity_boost,
        style=style,
        speed=speed,
        out_path=out_path,
    )


def synthesize_clone(
    text: str,
    sample_filename: str,
    lang: str,
    temperature: float,
    speed: float,
    out_path: Path,
    device: str = "auto",
    segments: Optional[List[Any]] = None,
) -> Dict[str, Any]:
    from core.features import feature_manager
    voice_pro = feature_manager.get_provider("voice_pro")
    if not voice_pro or not feature_manager.is_enabled("voice_cloning_xtts"):
        raise RuntimeError("ميزة الاستنساخ الصوتي المحلي (XTTS-v2) متاحة في نسخة TaliGent Pro. يمكنك استخدام محرك Edge TTS العصبي المجاني فوراً.")
    if hasattr(voice_pro, "synthesize_clone_wav_detailed"):
        return voice_pro.synthesize_clone_wav_detailed(
            text=text,
            sample_filename=sample_filename,
            lang=lang,
            temperature=temperature,
            speed=speed,
            out_path=out_path,
            device=device,
            segments=segments,
        )
    dev = voice_pro.synthesize_clone_wav_sync(
        text=text,
        sample_filename=sample_filename,
        lang=lang,
        temperature=temperature,
        speed=speed,
        out_path=out_path,
        device=device,
    )
    return {"device": dev, "audio_duration_sec": None, "segment_timings": []}


def get_or_create_edge_preview(voice_id: str) -> Path:
    clean_id = str(voice_id or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{3,80}", clean_id):
        raise ValueError("Invalid voice id")
    ensure_dirs()
    cache_path = PREVIEWS_DIR / f"{clean_id}.mp3"
    if not cache_path.is_file() or cache_path.stat().st_size < 100:
        low = clean_id.lower()
        if low.startswith("ar-"):
            sample_text = "مرحباً، هذا نموذج لصوتي في استوديو تاليجنت."
        elif low.startswith("de-"):
            sample_text = "Hallo, dies ist eine kurze Hörprobe meiner Stimme im TaliGent Voice Studio."
        else:
            sample_text = "Hello, this is a quick preview of my voice in TaliGent Voice Studio."
        synthesize_edge(sample_text, clean_id, 0, 0, cache_path, auto_mixed=False)
    return cache_path


def run_synthesis(body: Dict[str, Any]) -> Dict[str, Any]:
    """Shared synthesis + history persistence handler for HTTP /api/synthesize and MCP stdio server."""
    ensure_dirs()
    raw_segments = body.get("segments")
    segments: Optional[List[Any]] = raw_segments if isinstance(raw_segments, list) and raw_segments else None
    text = str(body.get("text") or "").strip()
    if not text and segments:
        seg_texts = [
            str(s.get("text") if isinstance(s, dict) else s).strip()
            for s in segments
            if (isinstance(s, dict) and s.get("text")) or isinstance(s, str)
        ]
        text = "\n".join(t for t in seg_texts if t)
    engine = str(body.get("engine") or "edge").strip().lower()
    if not text:
        raise ValueError("Provide either 'text' or non-empty 'segments'.")

    st = load_settings()
    clip_id = f"clip_{int(time.time())}_{uuid.uuid4().hex[:6]}"
    ext = ".wav" if engine == "clone" else ".mp3"
    filename = f"{clip_id}{ext}"
    out_path = OUTPUTS_DIR / filename
    t0 = time.monotonic()
    audio_duration_sec: Optional[float] = None
    segment_timings: List[Dict[str, Any]] = []

    try:
        if engine == "edge":
            voice_id = str(body.get("voice") or st.get("edge_voice_id") or "ar-JO-TaimNeural").strip()
            rate_pct = int(float(body.get("rate", st.get("edge_rate", 0))))
            pitch_hz = int(float(body.get("pitch", st.get("edge_pitch", 0))))
            auto_mixed = bool(body.get("auto_mixed", st.get("edge_auto_mixed", True)))
            ar_voice = str(
                body.get("ar_voice")
                or (voice_id if voice_id.startswith("ar-") else st.get("edge_voice_id_ar") or "ar-JO-TaimNeural")
            ).strip()
            en_voice = str(
                body.get("en_voice")
                or (voice_id if voice_id.startswith("en-") else st.get("edge_voice_id_en") or "en-US-AndrewMultilingualNeural")
            ).strip()
            de_voice = str(
                body.get("de_voice")
                or (voice_id if voice_id.startswith("de-") else st.get("edge_voice_id_de") or "de-DE-FlorianMultilingualNeural")
            ).strip()
            used_voices = synthesize_edge(
                text,
                voice_id,
                rate_pct,
                pitch_hz,
                out_path,
                auto_mixed=auto_mixed,
                ar_voice=ar_voice,
                en_voice=en_voice,
                de_voice=de_voice,
            )
            voice_label = str(body.get("voice_label") or voice_id)
            params_used: Dict[str, Any] = {
                "rate": rate_pct,
                "pitch": pitch_hz,
                "auto_mixed": auto_mixed,
                "voices_used": used_voices,
            }
        elif engine == "elevenlabs":
            voice_id = str(body.get("voice") or st.get("eleven_voice_id") or "IES4nrmZdUBHByLBde0P").strip()
            inline_key = str(body.get("api_key") or "").strip()
            api_key = inline_key if (inline_key and "*" not in inline_key) else str(st.get("eleven_api_key") or "").strip()
            model_id = str(body.get("model_id") or st.get("eleven_model_id") or "eleven_multilingual_v2").strip()
            stability = float(body.get("stability", st.get("eleven_stability", 0.5)))
            similarity = float(body.get("similarity_boost", st.get("eleven_similarity_boost", 0.75)))
            style = float(body.get("style", st.get("eleven_style", 0.0)))
            speed = float(body.get("speed", st.get("eleven_speed", 1.0)))
            synthesize_elevenlabs(text, voice_id, api_key, model_id, stability, similarity, style, speed, out_path)
            voice_label = str(body.get("voice_label") or voice_id)
            params_used = {"model_id": model_id, "stability": stability, "similarity_boost": similarity, "style": style, "speed": speed}
        elif engine == "clone":
            sample_name = str(body.get("voice") or st.get("clone_sample") or "default_arabic.wav").strip()
            lang = str(body.get("lang") or st.get("clone_lang") or "ar").strip()
            temp = float(body.get("temperature", st.get("clone_temperature", 0.62)))
            speed = float(body.get("speed", st.get("clone_speed", 0.95)))
            req_device = str(body.get("device") or st.get("clone_device") or "auto").strip().lower()
            clone_res = synthesize_clone(text, sample_name, lang, temp, speed, out_path, device=req_device, segments=segments)
            actual_device = str(clone_res.get("device") or "cpu")
            audio_duration_sec = clone_res.get("audio_duration_sec")
            segment_timings = list(clone_res.get("segment_timings") or [])
            voice_id = sample_name
            voice_label = str(body.get("voice_label") or sample_name)
            params_used = {"lang": lang, "temperature": temp, "speed": speed, "device": actual_device}
        else:
            raise ValueError(f"Unsupported engine: {engine}")
    except Exception:
        if out_path.is_file():
            try:
                out_path.unlink()
            except Exception:
                pass
        raise

    copied_out = ""
    raw_out_dest = str(body.get("output_path") or "").strip()
    if raw_out_dest:
        dest_p = Path(raw_out_dest)
        dest_p.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(out_path, dest_p)
        copied_out = str(dest_p.resolve())

    elapsed_ms = int((time.monotonic() - t0) * 1000)
    item: Dict[str, Any] = {
        "id": clip_id,
        "engine": engine,
        "voice_id": voice_id,
        "voice_label": voice_label,
        "text": text,
        "text_preview": (text[:120] + "...") if len(text) > 120 else text,
        "filename": filename,
        "audio_url": f"/outputs/{urllib.parse.quote(filename)}",
        "audio_path": str(out_path.resolve()),
        "size_bytes": out_path.stat().st_size,
        "duration_ms": elapsed_ms,
        "created_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "params": params_used,
    }
    if copied_out:
        item["output_path"] = copied_out
    if audio_duration_sec is not None:
        item["audio_duration_sec"] = audio_duration_sec
    if segment_timings:
        item["segment_timings"] = segment_timings
    hist = load_history()
    hist.insert(0, item)
    save_history(hist)
    return item


class VoiceStudioHandler(BaseHTTPRequestHandler):
    server_version = "TaliGentVoiceStudio/1.0"

    def log_message(self, fmt: str, *args: Any) -> None:
        # Suppress verbose per-request access logs while keeping real errors
        pass

    def _send_json(self, code: int, obj: Any) -> None:
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _read_json_body(self, max_bytes: int = MAX_UPLOAD_BYTES) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length") or "0")
        if length <= 0:
            return {}
        if length > max_bytes:
            raise ValueError(f"Request body too large ({length} bytes)")
        raw = self.rfile.read(length)
        data = json.loads(raw.decode("utf-8", errors="replace"))
        return data if isinstance(data, dict) else {}

    def _serve_file(self, path: Path, content_type: Optional[str] = None, force_download: bool = False) -> None:
        if not path.is_file():
            self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "File not found"})
            return

        size = path.stat().st_size
        ctype = content_type or mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        range_hdr = self.headers.get("Range")

        if range_hdr and range_hdr.startswith("bytes="):
            try:
                spec = range_hdr[6:].split(",")[0].strip()
                start_s, end_s = spec.split("-", 1)
                start = int(start_s) if start_s else 0
                end = int(end_s) if end_s else size - 1
                start = max(0, min(start, size - 1))
                end = max(start, min(end, size - 1))
                chunk_len = end - start + 1
                with open(path, "rb") as f:
                    f.seek(start)
                    data = f.read(chunk_len)
                self.send_response(HTTPStatus.PARTIAL_CONTENT)
                self.send_header("Content-Type", ctype)
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
            except Exception:
                pass

        data = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(len(data)))
        if force_download:
            self.send_header("Content-Disposition", f'attachment; filename="{path.name}"')
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        if path in ("/", "/index.html"):
            self._serve_file(STATIC_DIR / "index.html", "text/html; charset=utf-8")
            return
        if path == "/style.css":
            self._serve_file(STATIC_DIR / "style.css", "text/css; charset=utf-8")
            return
        if path == "/app.js":
            self._serve_file(STATIC_DIR / "app.js", "application/javascript; charset=utf-8")
            return

        if path == "/api/health":
            self._send_json(HTTPStatus.OK, check_health())
            return

        if path == "/api/settings":
            self._send_json(HTTPStatus.OK, {"ok": True, "settings": public_settings()})
            return

        if path == "/api/voices":
            engine = (qs.get("engine", ["edge"])[0] or "edge").strip().lower()
            refresh = (qs.get("refresh", ["0"])[0] or "0").strip() in ("1", "true", "yes")
            if engine == "edge":
                voices, err = get_edge_voices(refresh=refresh)
                self._send_json(HTTPStatus.OK if not err else HTTPStatus.BAD_REQUEST, {"ok": err is None, "voices": voices, "error": err})
            elif engine == "elevenlabs":
                voices, err = get_eleven_voices(refresh=refresh)
                self._send_json(HTTPStatus.OK if not err else HTTPStatus.BAD_REQUEST, {"ok": err is None, "voices": voices, "error": err})
            elif engine == "clone":
                self._send_json(HTTPStatus.OK, {"ok": True, "voices": list_clone_samples()})
            else:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": f"Unknown engine: {engine}"})
            return

        if path == "/api/preview/edge":
            voice_id = (qs.get("voice", [""])[0] or "").strip()
            try:
                p = get_or_create_edge_preview(voice_id)
                self._serve_file(p, "audio/mpeg")
            except ValueError as ve:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(ve)})
            except Exception as exc:
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": str(exc)})
            return

        if path.startswith("/api/samples/"):
            fname = urllib.parse.unquote(path[len("/api/samples/"):])
            sp = resolve_sample_path(fname)
            if not sp:
                self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Sample not found"})
                return
            self._serve_file(sp)
            return

        if path == "/api/history":
            self._send_json(HTTPStatus.OK, {"ok": True, "items": load_history()})
            return

        if path.startswith("/outputs/"):
            fname = Path(urllib.parse.unquote(path[len("/outputs/"):])).name
            out_file = (OUTPUTS_DIR / fname).resolve()
            if not out_file.is_file() or out_file.parent != OUTPUTS_DIR.resolve():
                self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Output audio not found"})
                return
            dl = (qs.get("download", ["0"])[0] or "0") in ("1", "true")
            self._serve_file(out_file, force_download=dl)
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Not found"})

    def do_POST(self) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path

        try:
            body = self._read_json_body()
        except Exception as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": f"Invalid JSON payload: {exc}"})
            return

        if path == "/api/settings":
            updated = save_settings_patch(body)
            self._send_json(HTTPStatus.OK, {"ok": True, "settings": updated})
            return

        if path == "/api/samples/upload":
            raw_name = sanitize_filename(str(body.get("filename") or f"sample_{int(time.time())}.wav"))
            if not raw_name.lower().endswith((".wav", ".mp3", ".ogg", ".flac", ".m4a")):
                raw_name += ".wav"
            b64_data = str(body.get("content_base64") or "").strip()
            if "," in b64_data and b64_data.lower().startswith("data:"):
                b64_data = b64_data.split(",", 1)[1]
            if not b64_data:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Missing content_base64 audio data"})
                return
            try:
                audio_bytes = base64.b64decode(b64_data, validate=True)
            except Exception as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": f"Invalid base64 audio: {exc}"})
                return
            if not audio_bytes or len(audio_bytes) > MAX_UPLOAD_BYTES:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Sample size invalid or exceeds 25MB"})
                return
            dest = SAMPLES_DIR / raw_name
            dest.write_bytes(audio_bytes)
            self._send_json(HTTPStatus.OK, {
                "ok": True,
                "sample": {
                    "id": dest.name,
                    "name": dest.stem.replace("_", " "),
                    "filename": dest.name,
                    "source": "uploaded",
                    "size_bytes": len(audio_bytes),
                    "url": f"/api/samples/{urllib.parse.quote(dest.name)}",
                },
            })
            return

        if path == "/api/synthesize":
            try:
                item = run_synthesis(body)
            except Exception as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
                return
            self._send_json(HTTPStatus.OK, {"ok": True, "item": item})
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Not found"})

    def do_DELETE(self) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path
        if path.startswith("/api/history/"):
            target_id = urllib.parse.unquote(path[len("/api/history/"):]).strip()
            hist = load_history()
            kept: List[Dict[str, Any]] = []
            removed: Optional[Dict[str, Any]] = None
            for item in hist:
                if item.get("id") == target_id and removed is None:
                    removed = item
                else:
                    kept.append(item)
            if not removed:
                self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "History item not found"})
                return
            save_history(kept)
            out_file = (OUTPUTS_DIR / Path(str(removed.get("filename") or "")).name).resolve()
            if out_file.is_file() and out_file.parent == OUTPUTS_DIR.resolve():
                try:
                    out_file.unlink()
                except Exception:
                    pass
            self._send_json(HTTPStatus.OK, {"ok": True, "deleted": target_id})
            return
        self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Not found"})


def main() -> int:
    ensure_dirs()
    server = ThreadingHTTPServer(("127.0.0.1", DEFAULT_PORT), VoiceStudioHandler)
    print(f"TaliGent Voice Studio running at http://127.0.0.1:{DEFAULT_PORT}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down TaliGent Voice Studio...", flush=True)
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
