"""
Multilingual Code-Switching Speech-to-Text Helper (Arabic + English + German).

Tier 1: Uses `faster-whisper` inside isolated `data/voices_env/` with `language=None`
        (or explicit ar/en/de) and a multilingual technical prompt so mixed Arabic + English
        + German speech is transcribed naturally in one pass without transliterating English/German
        into Arabic letters.
Tier 2: Falls back cleanly to Google Web Speech API via `speech_recognition` if `faster-whisper`
        is unavailable or cannot download a model offline.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Optional, Tuple

from core.paths import build_isolated_subprocess_env

REPO_ROOT = Path(__file__).resolve().parent.parent
VOICES_PY = REPO_ROOT / "data" / "voices_env" / "Scripts" / "python.exe"
WHISPER_CACHE_DIR = REPO_ROOT / "data" / "voices_env" / "models" / "whisper"

_WORKER_CODE = r'''
import json, os, sys
wav_path = sys.argv[1]
lang_arg = sys.argv[2]
cache_dir = sys.argv[3]
os.makedirs(cache_dir, exist_ok=True)
from faster_whisper import WhisperModel
import torch
device = "cuda" if torch.cuda.is_available() else "cpu"
compute_type = "float16" if device == "cuda" else "int8"
model = WhisperModel("small", device=device, compute_type=compute_type, download_root=cache_dir)
lang = None if lang_arg in ("auto", "", "none") else lang_arg.split("-")[0].lower()
segments, info = model.transcribe(
    wav_path,
    language=lang,
    vad_filter=True,
    vad_parameters={"min_silence_duration_ms": 350},
    initial_prompt="محادثة تقنية باللغة العربية مع مصطلحات English و Deutsch.",
)
text = " ".join(s.text.strip() for s in segments if s.text and s.text.strip()).strip()
print(json.dumps({"ok": True, "text": text, "detected_language": getattr(info, "language", "")}, ensure_ascii=False))
'''


_FASTER_WHISPER_AVAILABLE: Optional[bool] = None


def _has_faster_whisper() -> bool:
    """Probe once whether `faster_whisper` is installed in `data/voices_env`."""
    global _FASTER_WHISPER_AVAILABLE
    if _FASTER_WHISPER_AVAILABLE is not None:
        return _FASTER_WHISPER_AVAILABLE
    if not VOICES_PY.is_file():
        _FASTER_WHISPER_AVAILABLE = False
        return False
    try:
        popen_kw = {}
        if sys.platform == "win32":
            popen_kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        proc = subprocess.run(
            [str(VOICES_PY), "-c", "import importlib.util, sys; sys.exit(0 if importlib.util.find_spec('faster_whisper') else 1)"],
            capture_output=True,
            timeout=10,
            env=build_isolated_subprocess_env(VOICES_PY),
            **popen_kw,
        )
        _FASTER_WHISPER_AVAILABLE = (proc.returncode == 0)
    except Exception:
        _FASTER_WHISPER_AVAILABLE = False
    return _FASTER_WHISPER_AVAILABLE


def transcribe_wav_sync(wav_bytes: bytes, lang_code: str = "auto") -> Tuple[str, str]:
    """
    Transcribe WAV audio bytes supporting mixed AR+EN+DE speech.
    Returns (transcribed_text, engine_used).
    """
    if not wav_bytes or len(wav_bytes) < 100:
        return "", "empty"

    clean_lang = str(lang_code or "auto").strip()

    # Tier 1: Local Multilingual faster-whisper inside voices_env
    if _has_faster_whisper():
        tf_wav = tempfile.NamedTemporaryFile(suffix="_stt.wav", delete=False)
        tf_wav.write(wav_bytes)
        tf_wav.close()
        try:
            popen_kw = {}
            if sys.platform == "win32":
                popen_kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
            proc = subprocess.run(
                [str(VOICES_PY), "-c", _WORKER_CODE, tf_wav.name, clean_lang, str(WHISPER_CACHE_DIR)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=38,
                env=build_isolated_subprocess_env(VOICES_PY),
                **popen_kw,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                last_ln = proc.stdout.strip().splitlines()[-1]
                parsed = json.loads(last_ln)
                if parsed.get("ok") and str(parsed.get("text") or "").strip():
                    return str(parsed.get("text") or "").strip(), f"whisper:{parsed.get('detected_language') or clean_lang}"
        except Exception:
            pass
        finally:
            try:
                os.remove(tf_wav.name)
            except OSError:
                pass

    # Tier 2: Fallback to SpeechRecognition Google STT
    import io
    import speech_recognition as sr

    if clean_lang in ("auto", "", "none"):
        langs_to_try = ["ar-SA", "en-US", "de-DE"]
    else:
        langs_to_try = [clean_lang]

    r = sr.Recognizer()
    with sr.AudioFile(io.BytesIO(wav_bytes)) as source:
        audio = r.record(source)

    for lg in langs_to_try:
        try:
            text = r.recognize_google(audio, language=lg)
            if text and str(text).strip():
                return str(text).strip(), f"google:{lg}"
        except sr.UnknownValueError:
            continue
        except sr.RequestError as req_err:
            raise RuntimeError(f"Google STT request failed: {req_err}")

    return "", "empty"
