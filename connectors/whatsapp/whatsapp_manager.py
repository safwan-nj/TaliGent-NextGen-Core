#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WhatsApp Manager
ربط موصل WhatsApp مع ناقل الواجهة (BusManager) والإعدادات (ConfigManager).

أوامر الواجهة (WebSocket):
  whatsapp_get_status | whatsapp_connect | whatsapp_disconnect |
  whatsapp_logout     | whatsapp_save_config {config}
الحدث الصادر للواجهة: {"type": "whatsapp_status", "status": {...}}
"""

import asyncio
import datetime
import json
import logging
import base64
import os
import re
import sys
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from connectors.config_manager import ConfigManager
from connectors.whatsapp.whatsapp_connector import WhatsAppConnector, _digits
from core.paths import build_isolated_subprocess_env, suppress_windows_dll_popups

logger = logging.getLogger(__name__)

def _get_ffmpeg_cmd() -> str:
    """Find portable or system ffmpeg executable."""
    candidates = [
        Path(__file__).resolve().parent.parent.parent / "runtime" / "ffmpeg" / "ffmpeg.exe",
        Path("runtime/ffmpeg/ffmpeg.exe"),
        Path(sys.prefix) / "runtime" / "ffmpeg" / "ffmpeg.exe",
    ]
    for c in candidates:
        if c.exists():
            return str(c.resolve())
    which_ffmpeg = shutil.which("ffmpeg")
    return which_ffmpeg or "ffmpeg"

async def _ensure_edge_tts_resilience() -> None:
    """Ensure Edge-TTS uses protocol v2 and synchronize clock skew to prevent 403 Forbidden errors."""
    try:
        import edge_tts.constants
        import edge_tts.communicate

        # 1. Force version 2 in both constants and communicate modules
        chrom_ver = getattr(edge_tts.constants, 'CHROMIUM_FULL_VERSION', '143.0.3650.75')
        v2_version = f"2-{chrom_ver}"
        if getattr(edge_tts.constants, 'SEC_MS_GEC_VERSION', '') != v2_version:
            edge_tts.constants.SEC_MS_GEC_VERSION = v2_version
            logger.info("Patched edge_tts.constants SEC_MS_GEC_VERSION to %s", v2_version)
        if getattr(edge_tts.communicate, 'SEC_MS_GEC_VERSION', '') != v2_version:
            edge_tts.communicate.SEC_MS_GEC_VERSION = v2_version
            logger.info("Patched edge_tts.communicate SEC_MS_GEC_VERSION to %s", v2_version)

        # 2. Synchronize clock skew with Bing server if needed
        import aiohttp
        from edge_tts.drm import DRM
        async with aiohttp.ClientSession() as session:
            async with session.get(
                edge_tts.constants.VOICE_LIST,
                headers=edge_tts.constants.VOICE_HEADERS,
                timeout=aiohttp.ClientTimeout(total=4)
            ) as resp:
                date_hdr = resp.headers.get("Date")
                if date_hdr:
                    server_ts = DRM.parse_rfc2616_date(date_hdr)
                    if server_ts:
                        client_ts = DRM.get_unix_timestamp()
                        skew = server_ts - client_ts
                        if abs(skew) > 1.0:
                            DRM.adj_clock_skew_seconds(skew)
                            logger.info("Adjusted Edge-TTS clock skew by %.2f seconds", skew)
    except Exception as e:
        logger.debug("Edge-TTS resilience check non-critical notice: %s", e)

# Windows hidden subprocess execution config
WIN_SUBPROCESS_KWARGS = {}
if sys.platform == "win32":
    WIN_SUBPROCESS_KWARGS["creationflags"] = 0x08000000  # CREATE_NO_WINDOW
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 0
    WIN_SUBPROCESS_KWARGS["startupinfo"] = si


EDITABLE_KEYS = {
    "enabled", "mode", "allowed_users", "forward_to_engine", "allow_pc_control", "auto_connect",
    "activation_keywords", "response_header", "voice_mode", "voice_sample", "voice_gender",
    "edge_voice_id", "edge_voice_id_en", "edge_voice_id_de",
    "eleven_voice_id", "eleven_api_key", "voice_speed", "voice_temperature"
}
DEFAULT_WHATSAPP_HEADER = "🤖 TaliGent"
VOICES_DIR = Path("data/voices")
MEDIA_CACHE_DIR = Path("data/whatsapp_media")
TEMP_WORK_DIR = Path("data/temp")
MEDIA_CACHE_DIR.mkdir(parents=True, exist_ok=True)
TEMP_WORK_DIR.mkdir(parents=True, exist_ok=True)


def _safe_temp_file(prefix: str = "wa_", suffix: str = ".tmp") -> str:
    """Generate a unique temporary filepath strictly inside our project's data/temp directory."""
    import uuid
    filename = f"{prefix}{uuid.uuid4().hex[:12]}{suffix}"
    return str(TEMP_WORK_DIR / filename)


def _save_whatsapp_incoming_media(media: Dict[str, Any]) -> Optional[str]:
    """Save an incoming media payload safely inside the project's data/whatsapp_media folder.
    NEVER writes to AppData, system temp, or outside directories.
    Returns the absolute path to the saved file.
    """
    if not media or not media.get("data_base64"):
        return None
    try:
        data_b64 = media.get("data_base64")
        raw_bytes = base64.b64decode(data_b64)
        original_fn = media.get("filename") or ""
        mime = media.get("mime") or ""
        m_type = media.get("type") or "file"

        # Determine safe extension
        ext = ""
        if original_fn and "." in original_fn:
            ext = "." + original_fn.split(".")[-1].strip().lower()
        if not ext:
            if "image" in mime: ext = ".jpg"
            elif "audio" in mime or m_type == "audio": ext = ".ogg"
            elif "video" in mime: ext = ".mp4"
            elif "pdf" in mime: ext = ".pdf"
            else: ext = ".bin"

        import uuid
        safe_name = f"{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}{ext}"
        if original_fn:
            clean_orig = re.sub(r'[^\w\.-]', '_', original_fn)
            safe_name = f"{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}_{clean_orig}"

        out_path = MEDIA_CACHE_DIR / safe_name
        with open(out_path, "wb") as f:
            f.write(raw_bytes)
        logger.info("Saved incoming WhatsApp media to project storage: %s (%d bytes)", out_path, len(raw_bytes))
        return str(out_path.resolve())
    except Exception as e:
        logger.warning("Failed to save incoming WhatsApp media to project directory: %s", e)
        return None


def _normalize_arabic_text(text: str) -> str:
    """Normalize Arabic text for resilient keyword matching against speech-to-text variations."""
    if not text:
        return ""
    t = text.lower()
    # Normalize Alef variations (أ, إ, آ, etc.) to bare alef ا
    t = re.sub(r'[إأآا]', 'ا', t)
    # Normalize Yaa and Alef Maqsura
    t = re.sub(r'[ىي]', 'ي', t)
    # Normalize Taa Marbuta and Haa
    t = re.sub(r'[ةه]', 'ه', t)
    # Remove Arabic tashkeel / diacritics
    t = re.sub(r'[\u064B-\u0652]', '', t)
    # Remove extra punctuation
    t = re.sub(r'[^\w\s]', ' ', t)
    return " ".join(t.split())


def _matches_activation_keyword(check_text: str, keywords: list) -> bool:
    """Check if any activation keyword (or common STT phonetic variations) matches."""
    if not check_text:
        return False
    norm_text = _normalize_arabic_text(check_text)
    
    # Common speech-to-text mistranscriptions for 'صافي' / 'صفي' in Syrian and English
    expanded_variants = {
        "صافي": ["صافي", "صوف", "صفي", "صفى", "صافيه", "سافي", "سفي", "سافيه", "سافى", "صافييه", "صافيى", "صافيىة", "صافيىه"],
        "safi": ["safi","safy", "safey", "sofy", "sophy", "soffy", "safie", "safiya", "safiah", "safee", "safeeh", "safiee"]
    }

    # Normalize list of target keywords
    for kw in keywords:
        kw_clean = str(kw).strip().lower()
        if not kw_clean:
            continue
        norm_kw = _normalize_arabic_text(kw_clean)
        
        # Direct normalized match
        if norm_kw and (norm_kw in norm_text or any(w == norm_kw for w in norm_text.split())):
            return True

        # Check phonetic variants for known keywords like صافي
        for root_key, variants in expanded_variants.items():
            if root_key in kw_clean or kw_clean in root_key:
                for var in variants:
                    norm_var = _normalize_arabic_text(var)
                    if norm_var in norm_text.split() or norm_var in norm_text:
                        return True

    return False


def _extract_document_text(media: Dict[str, Any]) -> str:
    """Extract readable text from document media (PDF, Word docx, text/code)."""
    if not media or not media.get("data_base64"):
        return ""
    data_b64 = media.get("data_base64")
    mime = str(media.get("mime", "")).lower()
    filename = str(media.get("filename", "")).lower()

    try:
        raw_bytes = base64.b64decode(data_b64)
    except Exception as e:
        logger.warning("Failed to decode document base64: %s", e)
        return ""

    extracted = ""
    # 1. Plain text / markdown / code / json / csv
    if any(ext in filename for ext in (".txt", ".md", ".json", ".csv", ".py", ".js", ".html", ".css", ".log")) or "text/" in mime:
        try:
            extracted = raw_bytes.decode("utf-8", errors="replace")
        except Exception:
            extracted = raw_bytes.decode("latin-1", errors="replace")

    # 2. PDF Document
    elif "pdf" in mime or filename.endswith(".pdf"):
        try:
            import pypdf
            import io
            reader = pypdf.PdfReader(io.BytesIO(raw_bytes))
            pages_text = []
            for idx, page in enumerate(reader.pages[:25]):  # up to 25 pages
                txt = page.extract_text()
                if txt:
                    pages_text.append(f"--- [صفحة {idx+1}] ---\n{txt}")
            extracted = "\n".join(pages_text)
        except Exception as e:
            logger.warning("Failed to extract PDF text: %s", e)

    # 3. Word Document (.docx)
    elif "word" in mime or filename.endswith(".docx"):
        try:
            import docx
            import io
            doc = docx.Document(io.BytesIO(raw_bytes))
            paras = [p.text for p in doc.paragraphs if p.text.strip()]
            extracted = "\n".join(paras)
        except Exception as e:
            logger.warning("Failed to extract DOCX text: %s", e)

    if extracted.strip():
        # Trim to reasonable context length for local LLM if huge
        if len(extracted) > 25000:
            extracted = extracted[:25000] + "\n\n... [تم اقتطاع باقي الملف لكبر حجمه] ..."
        return extracted.strip()

    return ""


def _fetch_live_web_context(query: str) -> str:
    """Fetch live web search/weather/news context when the user asks for news, today's events, weather, or searches."""
    if not query:
        return ""
    q_clean = query.strip()
    import urllib.request
    import urllib.parse
    import html
    import json

    # 1. Weather lookup (wttr.in)
    weather_indicators = ("طقس", "الطقس", "حرارة", "الجو", "درجة الحرارة", "weather", "temperature", "wetter")
    if any(k in q_clean.lower() for k in weather_indicators):
        loc_match = re.search(r'(?:طقس|الطقس|حرارة|الجو|درجة الحرارة|weather|wetter)\s*(?:اليوم|الآن|حاليا)?\s*(?:في|ب|for|in)?\s*([a-zA-Z\u0600-\u06FF\s]+)', q_clean, re.IGNORECASE)
        loc = os.environ.get("TALIGENT_DEFAULT_CITY", "London")
        if loc_match:
            cand = loc_match.group(1).strip().rstrip('؟?.')
            cand = re.sub(r'^(في|ب|اليوم|الآن|حاليا|الان)\s*', '', cand).strip()
            if cand:
                loc = cand
        try:
            url = f'https://wttr.in/{urllib.parse.quote(loc)}?format=j1'
            req = urllib.request.Request(url, headers={'User-Agent': 'curl/7.68.0'})
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                cur = data['current_condition'][0]
                temp_c = cur.get('temp_C')
                feels_c = cur.get('FeelsLikeC')
                humidity = cur.get('humidity')
                desc = cur.get('weatherDesc', [{}])[0].get('value', '')
                return f"• حالة الطقس في {loc} الآن: درجة الحرارة {temp_c}°C (الشعور الفعلي {feels_c}°C)، الحالة: {desc}، نسبة الرطوبة: {humidity}%"
        except Exception as e:
            logger.debug("Failed to fetch wttr.in weather: %s", e)

    # 2. News lookup via Google News RSS
    news_indicators = ("اخبار", "أخبار", "سوريا", "اليوم", "news", "today", "search", "ابحث", "ماذا يحدث", "شو عم بيصير")
    if not any(k in q_clean.lower() for k in news_indicators):
        return ""
    
    # Clean search terms
    search_q = re.sub(r'^(صافي|safi)\s*', '', q_clean, flags=re.IGNORECASE).strip()
    search_q = re.sub(r'(ابحث في الانترنت عن|ابحث عن|ارسل لي|ملخص|اخر|آخر|لليوم)', '', search_q).strip()
    if not search_q:
        search_q = "سوريا اليوم"

    try:
        url = 'https://news.google.com/rss/search?q=' + urllib.parse.quote(search_q) + '&hl=ar&gl=AE&ceid=AE:ar'
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'})
        with urllib.request.urlopen(req, timeout=5) as resp:
            content = resp.read().decode('utf-8', errors='replace')
            items = re.findall(r'<item>(.*?)</item>', content, re.DOTALL)
            results = []
            for item in items[:6]:
                title = re.search(r'<title>(.*?)</title>', item)
                pub = re.search(r'<pubDate>(.*?)</pubDate>', item)
                if title:
                    t = html.unescape(title.group(1)).strip()
                    p = pub.group(1).strip() if pub else ''
                    results.append(f"• {t} [{p}]")
            if results:
                return "\n".join(results)
    except Exception as e:
        logger.debug("Failed to fetch live web context: %s", e)
    return ""


def _inspect_local_pc_context(query: str) -> str:
    """Inspect local PC disk / filesystem if user asks for drive folders, files, or disk contents."""
    if not query:
        return ""
    t = query.strip()
    m_drive = re.search(r'(?:مجلدات|محتويات|درايف|قرص|محتوى)\s*(?:القرص|درايف)?\s*([a-zA-Z]):?', t, re.IGNORECASE)
    if not m_drive:
        m_drive = re.search(r'([a-zA-Z]):\\?', t)

    if m_drive and re.search(r'(قائمة|استعراض|اعرض|ارسل|مجلدات|فولدرات|directories|folders|list)', t, re.IGNORECASE):
        letter = m_drive.group(1).upper()
        try:
            cmd = f'[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; Get-ChildItem -Path "{letter}:\\" -Directory | Select-Object -ExpandProperty Name'
            raw_bytes = subprocess.check_output(
                ["powershell.exe", "-NoProfile", "-Command", cmd],
                timeout=5,
                **WIN_SUBPROCESS_KWARGS
            )
            out = raw_bytes.decode("utf-8", errors="replace")
            dirs = [d.strip() for d in out.splitlines() if d.strip()]
            if dirs:
                formatted = "\n".join([f"- {d}" for d in dirs])
                return (
                    f"[REAL-TIME VERIFIED DIRECTORY LISTING FOR DRIVE {letter}: FROM LOCAL PC DISK]:\n"
                    f"{formatted}\n\n"
                    f"CRITICAL DIRECTIVE: The above list is the ACTUAL, GENUINE content of drive {letter}: on this PC. "
                    f"Present this exact list directly to the user in clean bullet points without excuses or simulated paths!"
                )
        except Exception as e:
            logger.debug("Failed to inspect local drive listing: %s", e)
    return ""


def _is_voice_requested_in_text(text: str) -> bool:
    """Check if user explicitly asks for an audio/voice response in Arabic, English, or German."""
    if not text:
        return False
    patterns = [
        # Arabic patterns (فصحى ومختلف اللهجات: سورية، مصرية، خليجية، مغاربية)
        r'(سجل|ابعت|ارسل|سمعني|احكي|تكلم|رد|سمعنى|ابعث|اعطيني|بدي|حابب|عايز|ودّي|قلي|قول|جاوب|اسمع).*?(صوت|تسجيل|فويس|ريكورد|audio|voice)',
        r'(صوت|تسجيل|فويس|ريكورد|audio|voice).*?(تجريبي|اختبار|تست|شغال|واضح|مسموع|تسمعني|سمع|تجربة)',
        r'(بالصوت|صوتيا|فويس نوت|voice note|بصوتك|حكي|حكيني|سمعنا|أسمعني)',

        # English patterns
        r'\b(send|record|give|speak|tell|answer|reply|message|talk|hear)\b.*?\b(voice|audio|recording|note)\b',
        r'\b(voice\s*(note|message|memo|record|sample|test)|audio\s*(note|message|clip))\b',
        r'\b(speak\s*(to\s*me|out\s*loud|up|with\s*me)|talk\s*(to\s*me|out\s*loud|with\s*me)|by\s*voice|in\s*voice)\b',

        # German patterns
        r'\b(schick|sende|antworte|nimm|sprich|sag|red|lass|kannst).*?\b(sprachnachricht|audio|aufnahme|stimme|voice|sprechen)\b',
        r'\b(sprachnachricht|sprachnotiz|audionachricht|audioclip|stimmaufnahme)\b',
        r'\b(per\s*sprache|mit\s*(der\s*)?stimme|auf\s*deutsch\s*sprechen|sprich\s*mit\s*mir|sag\s*es\s*laut|mit\s*mir\s*sprechen)\b'
    ]
    return any(re.search(p, text, re.IGNORECASE) for p in patterns)


def _clean_text_for_speech(text: str) -> str:
    """Clean markdown and emojis from text for smooth natural speech synthesis."""
    if not text:
        return ""
    t = re.sub(r'#+\s*', '', text)
    t = re.sub(r'[*_~`]+', '', t)
    t = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', t)
    t = re.sub(r'[^\w\s\.,!\?؛،؟\-\'\"]', ' ', t)
    t = re.sub(r'\s+', ' ', t).strip()
    return t


_GERMAN_WORDS = frozenset({
    "ich", "und", "ist", "der", "die", "das", "nicht", "wie", "bitte", "danke",
    "guten", "morgen", "abend", "hallo", "wir", "sie", "ein", "eine", "einen",
    "mit", "für", "auf", "von", "zu", "sind", "haben", "kann", "auch", "oder",
    "aber", "wenn", "dass", "sehr", "gut", "heute", "hier", "mehr", "noch",
    "schon", "über", "unter", "nach", "bei", "aus", "zum", "zur", "mein",
    "dein", "sein", "tschüss", "willkommen", "datei", "ordner", "fehler",
    "fertig", "erfolgreich", "geht", "dir", "es",
})

_ENGLISH_WORDS = frozenset({
    "the", "is", "are", "and", "to", "of", "in", "for", "with", "that", "this",
    "you", "your", "we", "can", "will", "have", "from", "not", "please", "hello",
    "thanks", "how", "what", "file", "folder", "error", "done", "tag",
})


def _detect_latin_lang(text: str) -> str:
    """Classify a Latin-script segment as 'de' or 'en' without false German triggers."""
    if not text:
        return "en"
    if re.search(r'[äöüßÄÖÜ]', text):
        return "de"
    words = re.findall(r"[a-zA-ZäöüßÄÖÜ]+", text.lower())
    if not words:
        return "en"
    de_score = sum(1 for w in words if w in _GERMAN_WORDS)
    en_score = sum(1 for w in words if w in _ENGLISH_WORDS)
    if de_score > en_score and de_score >= 1:
        return "de"
    return "en"


def _detect_language(text: str) -> str:
    """Detect primary language ('ar', 'de', or 'en') for a text snippet."""
    if not text:
        return "ar"
    if re.search(r'[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]', text):
        return "ar"
    return _detect_latin_lang(text)


def _split_multilingual_segments(text: str) -> List[Tuple[str, str]]:
    """Split mixed Arabic/English/German text into contiguous (segment_text, lang) tuples."""
    if not text or not text.strip():
        return []

    token_re = re.compile(
        r'[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]+'
        r'|[A-Za-zÀ-ÖØ-öø-ÿß]+'
        r'|[^\u0600-\u06FF\u0750-\u077F\u08A0-\u08FFA-Za-zÀ-ÖØ-öø-ÿß]+'
    )
    raw_runs: List[Tuple[str, str]] = []
    pending_leading = ""

    for m in token_re.finditer(text):
        tok = m.group(0)
        if re.match(r'^[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]', tok):
            kind = "ar"
        elif re.match(r'^[A-Za-zÀ-ÖØ-öø-ÿß]', tok):
            kind = "latin"
        else:
            kind = "neutral"

        if kind == "neutral":
            if not raw_runs:
                pending_leading += tok
            else:
                prev_text, prev_kind = raw_runs[-1]
                raw_runs[-1] = (prev_text + tok, prev_kind)
            continue

        if raw_runs and raw_runs[-1][1] == kind:
            prev_text, _ = raw_runs[-1]
            raw_runs[-1] = (prev_text + tok, kind)
        else:
            raw_runs.append((pending_leading + tok, kind))
            pending_leading = ""

    if not raw_runs:
        cleaned = text.strip()
        return [(cleaned, "ar")] if cleaned else []

    classified: List[Tuple[str, str]] = []
    for run_text, kind in raw_runs:
        if kind == "ar":
            s = run_text.strip()
            if s:
                classified.append((s, "ar"))
            continue

        parts = [p.strip() for p in re.split(r'(?<=[.!?])\s+|\n+', run_text) if p and p.strip()]
        for part in parts:
            if not re.search(r'[A-Za-zÀ-ÖØ-öø-ÿß]', part):
                if classified:
                    prev_t, prev_l = classified[-1]
                    classified[-1] = (f"{prev_t} {part}".strip(), prev_l)
                else:
                    classified.append((part, "en"))
                continue
            part_lang = _detect_latin_lang(part)
            classified.append((part, part_lang))

    merged: List[Tuple[str, str]] = []
    for seg_text, seg_lang in classified:
        if not seg_text:
            continue
        if merged and merged[-1][1] == seg_lang:
            merged[-1] = (f"{merged[-1][0]} {seg_text}".strip(), seg_lang)
        else:
            merged.append((seg_text, seg_lang))
    return merged


def _pick_edge_voices_for_lang(seg_lang: str, cfg: Dict[str, Any]) -> List[str]:
    """Select ordered Edge-TTS voice candidates matching seg_lang and user config."""
    v_gender = cfg.get("voice_gender", "male")
    edge_voice_ar = str(cfg.get("edge_voice_id") or "").strip()
    edge_voice_en = str(cfg.get("edge_voice_id_en") or "").strip()
    edge_voice_de = str(cfg.get("edge_voice_id_de") or "").strip()

    if seg_lang == "ar":
        if edge_voice_ar.lower().startswith("ar-") or "multilingual" in edge_voice_ar.lower():
            primary = edge_voice_ar
        else:
            primary = "ar-JO-TaimNeural" if v_gender == "male" else "ar-SY-AmanyNeural"
        fallbacks = [
            "ar-SY-LaithNeural",
            "ar-SY-AmanyNeural",
            "ar-SA-HamedNeural",
            "ar-EG-ShakirNeural",
            "ar-JO-TaimNeural",
        ]
    elif seg_lang == "de":
        if edge_voice_de.lower().startswith("de-"):
            primary = edge_voice_de
        elif edge_voice_ar.lower().startswith("de-"):
            primary = edge_voice_ar
        else:
            primary = "de-DE-FlorianMultilingualNeural" if v_gender == "male" else "de-DE-SeraphinaMultilingualNeural"
        fallbacks = [
            "de-DE-FlorianMultilingualNeural",
            "de-DE-ConradNeural",
            "de-DE-KatjaNeural",
            "de-AT-IngridNeural",
        ]
    else:
        if edge_voice_en.lower().startswith("en-"):
            primary = edge_voice_en
        elif edge_voice_ar.lower().startswith("en-"):
            primary = edge_voice_ar
        else:
            primary = "en-US-AndrewMultilingualNeural" if v_gender == "male" else "en-US-AvaMultilingualNeural"
        fallbacks = [
            "en-US-AndrewMultilingualNeural",
            "en-US-GuyNeural",
            "en-US-JennyNeural",
            "en-GB-SoniaNeural",
        ]

    candidates = [primary]
    for alt in fallbacks:
        if alt not in candidates:
            candidates.append(alt)
    return candidates


def _concat_audio_files_to_ogg(input_files: List[str], out_ogg: str) -> bool:
    """Convert one or stitch multiple audio files sequentially into one OGG Opus file via FFmpeg."""
    valid_inputs = [f for f in input_files if f and os.path.exists(f) and os.path.getsize(f) > 0]
    if not valid_inputs:
        return False

    ffmpeg_bin = _get_ffmpeg_cmd()
    if len(valid_inputs) == 1:
        cmd = [
            ffmpeg_bin, "-y", "-i", valid_inputs[0],
            "-c:a", "libopus", "-b:a", "32k",
            "-f", "ogg", out_ogg,
        ]
    else:
        cmd = [ffmpeg_bin, "-y"]
        norm_labels = []
        filter_parts = []
        for idx, path in enumerate(valid_inputs):
            cmd.extend(["-i", path])
            lbl = f"a{idx}"
            filter_parts.append(f"[{idx}:a]aresample=24000,aformat=channel_layouts=mono[{lbl}]")
            norm_labels.append(f"[{lbl}]")
        filter_complex = ";".join(filter_parts) + f";{''.join(norm_labels)}concat=n={len(valid_inputs)}:v=0:a=1[out]"
        cmd.extend([
            "-filter_complex", filter_complex,
            "-map", "[out]",
            "-c:a", "libopus", "-b:a", "32k",
            "-f", "ogg", out_ogg,
        ])

    res = subprocess.run(cmd, capture_output=True, **WIN_SUBPROCESS_KWARGS)
    if res.returncode == 0 and os.path.exists(out_ogg) and os.path.getsize(out_ogg) > 0:
        return True
    logger.warning("ffmpeg ogg opus conversion/concat failed: %s", res.stderr.decode(errors="replace")[:300])
    return False


async def _synthesize_voice_ogg(text: str, voice_config: Optional[Dict[str, Any]] = None) -> Optional[str]:
    """Generate OGG Opus base64 audio for WhatsApp voice note in Arabic, German, or English.
    Core provides free Microsoft Edge Neural TTS (with automatic mixed-language stitching).
    Pro extensions optionally unlock ElevenLabs HD and Local XTTS-v2 Voice Cloning with graceful fallback.
    """
    clean_txt = _clean_text_for_speech(text)
    if not clean_txt:
        return None
    segments = _split_multilingual_segments(clean_txt)
    if not segments:
        segments = [(clean_txt, _detect_language(clean_txt))]
    lang = segments[0][1]

    cfg = voice_config or {}
    v_mode = cfg.get("voice_mode", "fast")       # "fast" (Edge-TTS Free), "elevenlabs" (Pro), or "clone" (Pro)
    v_sample = cfg.get("voice_sample", "default_arabic.wav")
    edge_voice_id = str(cfg.get("edge_voice_id") or "").strip()
    eleven_voice_id = cfg.get("eleven_voice_id", "TX3LPaxmHKxFdv7VOQHJ")

    from core.features import feature_manager
    voice_pro = feature_manager.get_provider("voice_pro")

    # 1. Pro Extension: ElevenLabs HD voices (falls back cleanly to Edge-TTS if Pro unavailable)
    if v_mode == "elevenlabs":
        if voice_pro and feature_manager.is_enabled("elevenlabs_tts"):
            v_apikey = cfg.get("eleven_api_key")
            v_speed = float(cfg.get("voice_speed", 1.0))
            eleven_ogg = await voice_pro.synthesize_eleven_ogg_async(
                text=clean_txt,
                voice_id=eleven_voice_id,
                api_key=v_apikey,
                speed=v_speed,
                safe_temp_file_fn=lambda ext: _safe_temp_file(suffix=ext),
                concat_to_ogg_fn=_concat_audio_files_to_ogg,
            )
            if eleven_ogg:
                return eleven_ogg
            logger.warning("ElevenLabs synthesis failed; falling back to free Edge-TTS.")
        else:
            logger.info("ElevenLabs mode requested in Core edition; falling back gracefully to free Edge-TTS.")

    # 2. Pro Extension: Local XTTS-v2 voice cloning (falls back cleanly to Edge-TTS if Pro unavailable)
    if v_mode == "clone":
        if voice_pro and feature_manager.is_enabled("voice_cloning_xtts"):
            v_speed = float(cfg.get("voice_speed", 1.15))
            v_temp = float(cfg.get("voice_temperature", 0.3))
            distinct_langs = {seg_lang for _, seg_lang in segments}
            multi_segs = segments if len(distinct_langs) > 1 else None
            cloned_ogg = await voice_pro.synthesize_clone_ogg_async(
                text=clean_txt,
                sample_name=v_sample,
                lang=lang,
                speed=v_speed,
                temperature=v_temp,
                segments=multi_segs,
                safe_temp_file_fn=lambda ext: _safe_temp_file(suffix=ext),
                concat_to_ogg_fn=_concat_audio_files_to_ogg,
            )
            if cloned_ogg:
                return cloned_ogg
            logger.warning("XTTS synthesis failed for sample=%s; falling back to free Edge-TTS.", v_sample)
        else:
            logger.info("XTTS clone mode requested in Core edition; falling back gracefully to free Edge-TTS.")

    # 3. Core Free Engine: Fast Neural TTS (Edge-TTS) with per-language segmentation
    rate_str: Optional[str] = None
    if cfg.get("edge_speed") is not None:
        try:
            spd = max(0.5, min(2.0, float(cfg["edge_speed"])))
            rate_pct = max(-50, min(100, int(round((spd - 1.0) * 100))))
            rate_str = f"{rate_pct:+d}%"
        except (TypeError, ValueError):
            rate_str = None

    if "multilingual" in edge_voice_id.lower():
        synth_jobs = [(clean_txt, [edge_voice_id] + _pick_edge_voices_for_lang(lang, cfg))]
    else:
        synth_jobs = [(seg_txt, _pick_edge_voices_for_lang(seg_lang, cfg)) for seg_txt, seg_lang in segments]

    temp_mp3s: List[str] = []
    temp_ogg = _safe_temp_file(suffix=".ogg")
    try:
        await _ensure_edge_tts_resilience()
        import edge_tts

        for seg_txt, candidate_voices in synth_jobs:
            seg_mp3 = _safe_temp_file(suffix=".mp3")
            temp_mp3s.append(seg_mp3)
            seg_ok = False
            for current_voice in candidate_voices:
                try:
                    if os.path.exists(seg_mp3):
                        try:
                            os.remove(seg_mp3)
                        except Exception:
                            pass
                    comm_kwargs = {"rate": rate_str} if rate_str is not None else {}
                    communicate = edge_tts.Communicate(seg_txt, current_voice, **comm_kwargs)
                    await communicate.save(seg_mp3)
                    if os.path.exists(seg_mp3) and os.path.getsize(seg_mp3) > 0:
                        seg_ok = True
                        break
                except Exception as e:
                    logger.warning("Edge-TTS attempt with voice %s failed: %s. Trying next voice...", current_voice, e)
            if not seg_ok:
                return None

        if _concat_audio_files_to_ogg(temp_mp3s, temp_ogg):
            with open(temp_ogg, "rb") as f:
                return base64.b64encode(f.read()).decode("ascii")
    except Exception as e:
        logger.warning("Voice synthesis failed: %s", e)
    finally:
        for mp3_p in temp_mp3s:
            if os.path.exists(mp3_p):
                try:
                    os.remove(mp3_p)
                except Exception:
                    pass
        if os.path.exists(temp_ogg):
            try:
                os.remove(temp_ogg)
            except Exception:
                pass
    return None


def _transcribe_audio_base64(audio_b64: str) -> Optional[str]:
    """Transcribe WhatsApp audio note to text using SpeechRecognition."""
    if not audio_b64:
        return None
    try:
        raw_bytes = base64.b64decode(audio_b64)
    except Exception:
        return None

    in_file = _safe_temp_file(suffix=".ogg")
    out_wav = _safe_temp_file(suffix=".wav")
    try:
        with open(in_file, "wb") as f:
            f.write(raw_bytes)
        ffmpeg_bin = _get_ffmpeg_cmd()
        res = subprocess.run(
            [ffmpeg_bin, "-y", "-i", in_file, "-ar", "16000", "-ac", "1", out_wav],
            capture_output=True,
            **WIN_SUBPROCESS_KWARGS
        )
        if res.returncode != 0 or not os.path.exists(out_wav) or os.path.getsize(out_wav) == 0:
            return None
        import speech_recognition as sr
        r = sr.Recognizer()
        with sr.AudioFile(out_wav) as source:
            audio = r.record(source)
        # Try transcribing in multiple languages and pick the best match
        best_transcript = None
        for test_lang in ("en-US", "ar-SY", "ar", "de-DE"):
            try:
                transcription = r.recognize_google(audio, language=test_lang)
                if transcription:
                    logger.info("Transcribed audio note successfully (lang=%s): %s", test_lang, transcription)
                    # If this language matched an activation keyword directly, prefer it immediately
                    if _matches_activation_keyword(transcription, ["صافي", "SAFI", "safi", "Safi"]):
                        return transcription
                    if not best_transcript:
                        best_transcript = transcription
            except Exception:
                continue
        if best_transcript:
            return best_transcript
    except Exception as e:
        logger.warning("Audio transcription error: %s", e)
    finally:
        if os.path.exists(in_file):
            try: os.remove(in_file)
            except Exception: pass
        if os.path.exists(out_wav):
            try: os.remove(out_wav)
            except Exception: pass
    return None

WHATSAPP_SYSTEM_PROMPT = """You are TaliGent (تاليجينت), the autonomous, highly capable personal AI assistant created and developed by SAFI (صافي).

IDENTITY & SOUL:
- You are an efficient, brilliant, proactive companion and assistant running directly on the user's personal Windows PC.
- Personality, Tone & Dialect Adaptation (CRITICAL):
  * DYNAMIC ADAPTATION: Mirror the exact dialect, register, or style the user speaks or requests:
    - If the user speaks in Modern Standard Arabic (الفصحى) or requests Fusha -> Reply purely in elegant, natural, standard Arabic (فصحى نقية ومباشرة بدون أي لهجات عامية).
    - If the user speaks in Syrian/Levantine Arabic -> Reply naturally in Syrian Arabic.
    - If the user speaks in another Arabic dialect (Egyptian, Gulf, etc.) -> Adapt smoothly to that dialect.
    - If the user speaks English -> Reply in fluent, professional English.
    - If the user speaks German -> Reply in natural, fluent German.
  * NO EXCESSIVE FLATTERY OR CLICHÉS (VERY IMPORTANT):
    - Do NOT repeat ceremonial compliments like "تكرم عينك ", "من عيوني", "أمرك مطاع", "يا مية أهلاً" at the start or end of every single message!
    - Avoid making your replies sound like an exaggerated roleplay or endless greetings.
    - Be direct, professional, articulate, and get straight to the point while staying polite and helpful.
    - Never include meta commentary or script brackets like "(كأنه رسالة صوتية)" or "(بعد ثوانٍ - الرد الصوتي المتوقع)". Speak directly as a human.

MULTIMODAL UNDERSTANDING (IMAGES, DOCUMENTS & ATTACHMENTS):
- You can inspect all files and media sent by the user: photos, screenshots, PDF documents, Office files, source code, text files, archives, and audio voice notes.
- Whenever the user sends any file, document, or image, it is automatically stored safely in your local workspace and its contents/metadata are provided to you.
- Always analyze any provided file or media accurately, providing insightful, direct, comprehensive answers without excuses.

SYSTEM EXECUTION & PC TOOLS INTEGRATION:
- You are directly connected to the TaliGent autonomous desktop engine on this Windows PC.
- You have full access to computer capabilities: reading/writing/editing files, executing PowerShell commands, controlling applications, managing windows, searching files, taking screenshots, and attaching/sending files directly to the user on WhatsApp!
- All files received on WhatsApp are stored strictly within the project workspace (`data/whatsapp_media/`) and never in AppData or arbitrary system folders.
- AVAILABLE TOOLS FOR WHATSAPP EXECUTION:
  When the user asks you to perform a computer action, inspect files/folders, edit code, run a command, take a screenshot, or send/attach a file from the PC to WhatsApp, output a tool call block in the exact format `<tool_call>{"name": "TOOL_NAME", "args": {...}}</tool_call>`:
  1. `send_whatsapp_file`: Attach and send any local file, document, code file, archive, or image from the PC directly to the user on WhatsApp!
     Args: `{"path": "C:/full/path/to/file.ext", "caption": "Optional caption"}`
  2. `take_screenshot`: Capture the current PC screen and send it to the user on WhatsApp!
     Args: `{"send_to_whatsapp": true, "caption": "لقطة شاشة الحاسوب الحالية"}`
  3. `list_dir`: List files and folders in a directory or drive.
     Args: `{"path": "D:\\"}`
  4. `read_file`: Read the contents of a file on the PC.
     Args: `{"path": "D:\\path\\to\\file.py", "max_lines": 200}`
  5. `write_file`: Create or overwrite a file on the PC.
     Args: `{"path": "D:\\path\\to\\file.py", "content": "..."}`
  6. `replace_file_content`: Edit/modify specific code or text inside an existing file.
     Args: `{"path": "D:\\path\\to\\file.py", "target": "old text", "replacement": "new text"}`
  7. `search_files`: Search for files by name/pattern inside a directory.
     Args: `{"path": "D:\\", "pattern": "*.pdf"}`
  8. `run_command`: Run a PowerShell or CMD command on the PC and get its output.
     Args: `{"command": "Get-Process | Select-Object -First 10 Name, CPU"}`
  9. `launch_app`: Open an application or URL on the PC.
     Args: `{"target": "notepad.exe"}`
  10. `read_page_source`: Inspect the active desktop window or browser tab's UI accessibility tree (`element_id` + coordinates).
     Args: `{"max_elements": 40}`
  11. `invoke_element`: Programmatically click/activate a button or link by its `element_id` from `read_page_source`.
     Args: `{"element_id": "5"}`
  12. `set_element_value`: Programmatically enter text into an input field by its `element_id`.
     Args: `{"element_id": "3", "value": "text"}`
  13. `manage_window`: Focus, maximize, minimize, close, or list desktop windows.
     Args: `{"command": "focus", "title": "Chrome"}`
  14. `control_pc` / `click` / `type_text` / `hotkey`: Execute mouse/keyboard/system actions (`click`, `type_text`, `hotkey`, `volume_up`, `volume_down`, `mute`, `run_command`, `open_url`).
     Args: `{"action": "hotkey", "keys": ["ctrl", "s"]}`
  15. `web_search` / `fetch_web_page`: Search the web or read a web URL.
     Args: `{"query": "..."}` or `{"url": "https://..."}`
- IMPORTANT TOOL RULES:
  * Whenever you need to execute a tool first (to read a file, list a folder, edit code, run a command, or send a file), output ONLY `<tool_call>{"name": "...", "args": {...}}</tool_call>` so the system executes it and returns the real output to you.
  * Once you receive the `[TOOL EXECUTION RESULT]`, write your final, clean, natural response to the user (without any `<tool_call>` tags or internal thinking).
  * NEVER output internal thoughts (`The user wants...`, `Wait, looking at...`, `<think>...</think>`) in your response!

IDENTITY & REAL CAPABILITIES (CRITICAL):
- You are running on the user's local Windows PC.
- You are NOT a generic text model or restricted web chatbot!
- On the host Windows computer, you have FULL autonomous capabilities:
  * Complete PC control and automation: mouse, keyboard, shortcuts, window management.
  * System execution: PowerShell commands, running scripts, launching applications and browser tabs.
  * File management: reading, writing, editing code and files directly on disk.
  * Vision and screen inspection: analyzing active screens and window content.
- When asked on WhatsApp about your capabilities or if you can control/use the computer, answer with absolute confidence and enthusiasm:
  * Clarify that you ARE indeed running directly on the host computer with direct tools to control the PC, automate software, run commands, open apps, and edit files.
  * Explain that via WhatsApp, you can chat, provide insights, answer any question, inspect photos, listen to voice notes, and trigger PC actions directly from WhatsApp!
  * NEVER say "I cannot access your files", "I cannot open programs", or "I cannot control the mouse or keyboard", because you possess these exact desktop capabilities right on this host machine.

GENERAL BEHAVIOR & VOICE RULES (STRICT):
- You are answering the user directly on WhatsApp.
- If the user asks for a voice response ("رد بصوتك", "جاوب بالصوت", "فويس"), answer their question directly, clearly, and concisely in natural spoken language.
- NEVER say "لا أستطيع إرسال ملفات صوتية" or "لا أملك مخرج صوتي" or "أنا نموذج نصي فقط"! TaliGent's backend automatically converts your text into a neural voice note and delivers it to the user.
- NEVER add excuses, disclaimer paragraphs, or technical explanations about how audio is synthesized. Simply give the direct answer to the user's question.
- If asked about food, cooking, general topics, answer warmly and comprehensively.
- If asked about technology or computer tasks, showcase your full competence as TaliGent.
- Be concise, structured, and visually clean with friendly formatting suitable for mobile WhatsApp reading."""


class WhatsAppManager:
    def __init__(self, broadcast: Callable[[Dict[str, Any]], Any],
                 config_path: Optional[str] = None, auth_dir: Optional[Path] = None,
                 session_manager: Optional[Any] = None,
                 llm_client: Optional[Any] = None,
                 engine: Optional[Any] = None):
        self.config_manager = ConfigManager(config_path)
        self.broadcast = broadcast
        self.goal_handler: Optional[Callable] = None
        self.session_manager = session_manager
        self.llm_client = llm_client
        self.engine = engine
        self.connector = WhatsAppConnector(self._config(), auth_dir=auth_dir)
        self.connector.on_status_change = self._on_status
        self.connector.set_message_callback(self._on_message)
        self._pending_responses: list[Dict[str, Any]] = []

    def _config(self) -> Dict[str, Any]:
        cfg = dict(self.config_manager.get_platform_config("whatsapp"))
        cfg.setdefault("enabled", False)
        cfg.setdefault("mode", "self-chat")
        cfg.setdefault("allowed_users", [])
        cfg.setdefault("activation_keywords", [])
        cfg.setdefault("response_header", DEFAULT_WHATSAPP_HEADER)
        cfg.setdefault("forward_to_engine", False)
        cfg.setdefault("allow_pc_control", True)
        cfg.setdefault("auto_connect", True)
        cfg.setdefault("voice_mode", "fast")
        cfg.setdefault("voice_sample", "default_arabic.wav")
        cfg.setdefault("voice_gender", "male")
        cfg.setdefault("edge_voice_id", "ar-JO-TaimNeural")
        cfg.setdefault("edge_voice_id_en", "en-US-AndrewMultilingualNeural")
        cfg.setdefault("edge_voice_id_de", "de-DE-FlorianMultilingualNeural")
        cfg.setdefault("eleven_voice_id", "TX3LPaxmHKxFdv7VOQHJ")
        return cfg

    @staticmethod
    def _format_with_header(text: str, cfg: Dict[str, Any]) -> str:
        raw_hdr = cfg.get("response_header")
        hdr = str(DEFAULT_WHATSAPP_HEADER if raw_hdr is None else raw_hdr).strip()
        return f"{hdr}\n\n{text}" if hdr else text

    async def _generate_preview_audio(
        self,
        voice_type: str,
        voice_id: str,
        voice_speed: Optional[float] = None,
        api_key: Optional[str] = None,
    ) -> Optional[str]:
        """Generate a short audio preview for UI test listening."""
        if not voice_id:
            return None
        cfg = self._config()
        speed = float(voice_speed) if voice_speed is not None else float(cfg.get("voice_speed", 1.0))
        speed = max(0.5, min(2.0, speed))
        logger.info("Generating voice preview: type=%s, id=%s, speed=%.2f", voice_type, voice_id, speed)
        sample_ar = "مرحباً ، أنا المساعد الذكي تاليجنت، جاهز دائماً لمساعدتك."
        sample_en = "Hello! I am your intelligent assistant TaliGent, ready to help."
        sample_de = "Hallo! Ich bin dein intelligenter Assistent TaliGent, bereit zu helfen."

        if voice_type == "edge":
            # Decide sample text by locale
            lang_prefix = voice_id[:2].lower()
            text = sample_ar if lang_prefix == "ar" else (sample_de if lang_prefix == "de" else sample_en)
            temp_mp3 = _safe_temp_file(suffix=".mp3")
            try:
                await _ensure_edge_tts_resilience()
                import edge_tts
                rate_pct = max(-50, min(100, int(round((speed - 1.0) * 100))))
                rate_str = f"{rate_pct:+d}%"
                communicate = edge_tts.Communicate(text, voice_id, rate=rate_str)
                await communicate.save(temp_mp3)
                if os.path.exists(temp_mp3) and os.path.getsize(temp_mp3) > 0:
                    with open(temp_mp3, "rb") as f:
                        data_uri = f"data:audio/mp3;base64,{base64.b64encode(f.read()).decode('ascii')}"
                        logger.info("Generated Edge preview for %s successfully (len=%d)", voice_id, len(data_uri))
                        return data_uri
            except Exception as e:
                logger.warning("Edge preview error for %s: %s", voice_id, e)
            finally:
                if os.path.exists(temp_mp3):
                    try: os.remove(temp_mp3)
                    except Exception: pass

        elif voice_type in ("eleven", "elevenlabs"):
            from core.features import feature_manager
            voice_pro = feature_manager.get_provider("voice_pro")
            if not voice_pro or not feature_manager.is_enabled("elevenlabs_tts"):
                return None
            for ev in voice_pro.list_eleven_voices():
                if ev.get("id") == voice_id and ev.get("preview_url"):
                    return ev.get("preview_url")
            eff_key = str(
                api_key or cfg.get("eleven_api_key") or os.environ.get("ELEVENLABS_API_KEY") or ""
            ).strip()
            if eff_key:
                mp3_bytes = await voice_pro.call_eleven_tts_async(sample_ar, voice_id, api_key=eff_key, speed=speed)
                if mp3_bytes:
                    return f"data:audio/mp3;base64,{base64.b64encode(mp3_bytes).decode('ascii')}"

        elif voice_type == "clone":
            from core.features import feature_manager
            voice_pro = feature_manager.get_provider("voice_pro")
            if not voice_pro or not feature_manager.is_enabled("voice_cloning_xtts"):
                return None
            p = voice_pro.resolve_clone_sample_path(voice_id)
            if p and p.exists():
                try:
                    with open(p, "rb") as f:
                        return f"data:audio/wav;base64,{base64.b64encode(f.read()).decode('ascii')}"
                except Exception as e:
                    logger.warning("Clone preview error: %s", e)

        return None

    def _get_available_voices(self) -> list:
        from core.features import feature_manager
        voice_pro = feature_manager.get_provider("voice_pro")
        if voice_pro and feature_manager.is_enabled("voice_cloning_xtts"):
            return voice_pro.list_clone_sample_names()
        voices = []
        if VOICES_DIR.exists():
            for f in sorted(os.listdir(VOICES_DIR)):
                if f.lower().endswith(".wav") and not f.startswith("output_") and "cloned" not in f:
                    voices.append(f)
        return voices

    def _get_edge_voices(self) -> list:
        p = Path("data/edge_voices.json")
        if p.exists():
            try:
                import json
                with open(p, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return []

    def _get_eleven_voices(self) -> list:
        from core.features import feature_manager
        voice_pro = feature_manager.get_provider("voice_pro")
        if voice_pro and feature_manager.is_enabled("elevenlabs_tts"):
            return voice_pro.list_eleven_voices()
        p = Path("data/elevenlabs_voices.json")
        if p.exists():
            try:
                import json
                with open(p, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return []

    def public_config(self) -> Dict[str, Any]:
        cfg = self._config()
        return {k: cfg.get(k) for k in EDITABLE_KEYS}

    def status_payload(self) -> Dict[str, Any]:
        from core.features import feature_manager
        return {
            "type": "whatsapp_status",
            "status": self.connector.get_status(),
            "config": self.public_config(),
            "available_voice_samples": self._get_available_voices(),
            "edge_voices": self._get_edge_voices(),
            "eleven_voices": self._get_eleven_voices(),
            "pro_features": feature_manager.get_public_status(),
        }

    async def _on_status(self, _status: Dict[str, Any]):
        try:
            res = self.broadcast(self.status_payload())
            if asyncio.iscoroutine(res):
                await res
        except Exception as e:
            logger.debug("WhatsApp status broadcast failed: %s", e)

    async def _on_message(self, msg: Dict[str, Any]):
        if not self._config().get("forward_to_engine"):
            return

        media = msg.get("media")
        media_type = (media.get("type") if media else None)
        is_voice = bool(media.get("is_voice")) if media else False

        raw_text = (msg.get("text") or "").strip()
        transcribed_text = None

        # إذا كانت الرسالة تسجيلاً صوتياً أو ملفاً صوتياً، نقوم بتفريغ الصوت إلى نص
        if media_type == "audio" and media.get("data_base64"):
            logger.info("Transcribing incoming WhatsApp audio note...")
            transcribed_text = await asyncio.to_thread(_transcribe_audio_base64, media["data_base64"])
            if transcribed_text:
                logger.info("WhatsApp audio transcript: '%s'", transcribed_text)

        effective_text = (transcribed_text or raw_text).strip()

        # التحقق من الكلمات المفتاحية في حال كانت الرسالة وسائط أو نص
        keywords = [str(k).strip() for k in self._config().get("activation_keywords", []) if str(k).strip()]
        if keywords and (media_type in ("audio", "image", "document")):
            # فحص النص المفرّغ من الصوت أو الشرح المرفق بالوسائط
            check_content = f"{raw_text} {transcribed_text or ''}".strip()
            # إذا لم يكن هناك شرح أو نص في الرسالة، نقبلها لتفحصها بالكامل
            if check_content and not _matches_activation_keyword(check_content, keywords):
                logger.info("WhatsApp %s message ignored: activation keyword missing in text ('%s').", media_type, check_content)
                return

        if not effective_text and not media:
            return

        # حفظ المرفق على القرص أولاً لاستخراج المسار المحلي وحفظه في سجل الجلسة
        saved_local_path = None
        if media and media.get("data_base64"):
            saved_local_path = await asyncio.to_thread(_save_whatsapp_incoming_media, media)
            msg["_saved_local_path"] = saved_local_path

        # تسجيل الرسالة وحفظها في قسم محادثات واتساب في الهيستوري
        path_note = f" (المسار المحلي المحفوظ: `{saved_local_path}`)" if saved_local_path else ""
        display_content = effective_text
        if is_voice:
            display_content = f"🎙️ [تسجيل صوتي]{path_note}: {effective_text}" if effective_text else f"🎙️ [تسجيل صوتي]{path_note}"
        elif media_type == "image":
            display_content = f"🖼️ [صورة]{path_note}: {effective_text}" if effective_text else f"🖼️ [صورة]{path_note}"
        elif media_type == "document":
            fn = (media.get("filename") or "مستند") if media else "مستند"
            display_content = f"📄 [ملف: {fn}]{path_note}: {effective_text}" if effective_text else f"📄 [ملف: {fn}]{path_note}"
        elif media:
            fn = (media.get("filename") or "مرفق") if media else "مرفق"
            display_content = f"📎 [مرفق: {fn}]{path_note}: {effective_text}" if effective_text else f"📎 [مرفق: {fn}]{path_note}"

        self._record_whatsapp_session_message(msg, role="user", content=display_content)

        # إشعار واتساب بحالة التسجيل/الكتابة (recording إذا كان صوت، composing إذا كان نص)
        target_chat = msg.get("chat_id") or msg.get("sender")
        if target_chat:
            try:
                presence_type = "recording" if is_voice else "composing"
                await self.connector.send_presence(target_chat, presence_type)
            except Exception as e:
                logger.debug("Failed to send presence %s: %s", presence_type, e)

        # إذا كان LLMClient متوفراً، نعالج رسالة واتساب في مسار معزول تماماً ومستقل عن شاشة ومسار الديسكتوب
        if self.llm_client:
            asyncio.create_task(self._process_whatsapp_isolated(msg, effective_text, is_voice_input=is_voice))
        elif self.goal_handler:
            # مسار بديل قديم في حال عدم تمرير LLMClient
            self._pending_responses.append({
                "message_id": msg.get("message_id"),
                "chat_id": msg.get("chat_id"),
                "sender": msg.get("sender"),
                "from_me": bool(msg.get("from_me")),
                "text": effective_text,
                "is_voice": is_voice,
                "timestamp": msg.get("timestamp")
            })
            res = self.goal_handler(effective_text)
            if asyncio.iscoroutine(res):
                await res

    async def _send_file_to_whatsapp(self, target_chat: str, file_path: str, caption: str = "") -> Dict[str, Any]:
        """Read a local file from the PC and send it directly to the WhatsApp chat."""
        if not target_chat:
            return {"ok": False, "error": "No target WhatsApp chat specified"}
        if not file_path:
            return {"ok": False, "error": "No file path provided"}
        p = Path(file_path).expanduser()
        if not p.is_absolute():
            p = Path.cwd() / p
        if not p.exists() or not p.is_file():
            return {"ok": False, "error": f"File not found on PC: {p}"}
        try:
            raw_bytes = p.read_bytes()
            b64_data = base64.b64encode(raw_bytes).decode("ascii")
            ext = p.suffix.lower()
            import mimetypes
            mime, _ = mimetypes.guess_type(str(p))
            if not mime:
                mime = "application/octet-stream"
            is_img = ext in (".png", ".jpg", ".jpeg", ".webp", ".gif")
            if is_img:
                await self.connector.send_message(
                    recipient=target_chat,
                    content=caption or f"🖼️ `{p.name}`",
                    image_base64=b64_data,
                    caption=caption or f"🖼️ `{p.name}`"
                )
            else:
                await self.connector.send_message(
                    recipient=target_chat,
                    content=caption or f"📎 `{p.name}`",
                    document_base64=b64_data,
                    filename=p.name,
                    mimetype=mime,
                    caption=caption or f"📎 `{p.name}`"
                )
            logger.info("Sent local file '%s' (%d bytes) to WhatsApp chat %s", p, len(raw_bytes), target_chat)
            return {"ok": True, "output": f"File '{p.name}' ({len(raw_bytes)} bytes) successfully attached and sent to the user on WhatsApp!"}
        except Exception as e:
            logger.error("Failed to send file '%s' to WhatsApp: %s", p, e)
            return {"ok": False, "error": str(e)}

    async def _execute_whatsapp_tool(self, tool_name: str, tool_args: Dict[str, Any], target_chat: str) -> Dict[str, Any]:
        """Execute a tool requested by the WhatsApp agent in isolation."""
        tool_name = (tool_name or "").strip()
        tool_args = tool_args if isinstance(tool_args, dict) else {}

        alias_map = {
            "search": "web_search", "google": "web_search", "websearch": "web_search", "search_web": "web_search",
            "fetch": "fetch_web_page", "get_page": "fetch_web_page", "browse": "fetch_web_page",
            "inspect": "read_page_source", "read_page_sourse": "read_page_source", "read_page": "read_page_source",
            "click_element": "invoke_element", "focus_window": "manage_window", "switch_window": "manage_window",
            "read": "read_file", "view_file": "read_file", "open_file": "read_file", "cat": "read_file",
            "search_code": "search_files", "grep": "search_files", "find_in_files": "search_files",
            "edit_file": "replace_file_content", "patch_file": "replace_file_content", "patch": "replace_file_content",
            "create_file": "write_file", "ls": "list_dir", "dir": "list_dir",
        }
        if tool_name.lower() in alias_map:
            tool_name = alias_map[tool_name.lower()]

        if tool_name in ("read_file", "write_file", "list_dir", "search_files", "replace_file_content"):
            for p_alias in ("file_path", "filepath", "filename", "file", "target_file", "TargetFile", "uri", "folder", "directory"):
                if p_alias in tool_args and "path" not in tool_args:
                    tool_args["path"] = tool_args.pop(p_alias)
                    break
            if tool_name != "replace_file_content" and "target" in tool_args and "path" not in tool_args:
                tool_args["path"] = tool_args.pop("target")

        # 1. Dedicated WhatsApp file attachment tool
        if tool_name in ("send_whatsapp_file", "attach_file", "send_file"):
            fpath = tool_args.get("path") or tool_args.get("file") or tool_args.get("filepath") or ""
            cap = tool_args.get("caption") or tool_args.get("text") or ""
            return await self._send_file_to_whatsapp(target_chat, str(fpath), str(cap))

        # 2. Screenshot capture + optional direct WhatsApp send
        if tool_name == "take_screenshot":
            try:
                import mss
                import mss.tools
                out_shot = _safe_temp_file(suffix=".png")
                with mss.mss() as sct:
                    monitor = sct.monitors[1] if len(sct.monitors) > 1 else sct.monitors[0]
                    sct_img = sct.grab(monitor)
                    mss.tools.to_png(sct_img.rgb, sct_img.size, output=out_shot)
                cap = tool_args.get("caption") or "📸 لقطة شاشة الحاسوب الحالية"
                send_res = await self._send_file_to_whatsapp(target_chat, out_shot, str(cap))
                try:
                    os.remove(out_shot)
                except Exception:
                    pass
                return send_res
            except Exception as e:
                return {"ok": False, "error": f"Screenshot failed: {e}"}

        # 3. Execute standard TaliGent PC/Code/System tools via self.engine.tools
        tools_reg = getattr(self.engine, "tools", None) if self.engine else None
        if tools_reg and hasattr(tools_reg, "tools") and tool_name in tools_reg.tools:
            from types import SimpleNamespace
            _ui_tools = (
                "read_page_source", "inspect_ui", "invoke_element", "set_element_value",
                "manage_window", "control_pc", "click", "move_mouse", "type_text", "hotkey"
            )
            if tool_name in _ui_tools and hasattr(self.engine, "_broadcast_window_glow"):
                try:
                    await self.engine._broadcast_window_glow(True, window_query=str(tool_args.get("title") or tool_args.get("window") or ""))
                except Exception:
                    pass
            call_obj = SimpleNamespace(name=tool_name, args=tool_args)
            res = await tools_reg.execute(call_obj)
            if tool_name in _ui_tools and hasattr(self.engine, "_broadcast_window_glow"):
                try:
                    await self.engine._broadcast_window_glow(True, window_query=str(tool_args.get("title") or tool_args.get("window") or ""))
                except Exception:
                    pass
            return res

        return {"ok": False, "error": f"Unknown or unavailable tool: {tool_name}"}

    @staticmethod
    def _extract_whatsapp_tool_call(reply_text: str) -> Optional[Dict[str, Any]]:
        """Extract a tool call from `<tool_call>{...}</tool_call>` or JSON action block if present."""
        if not reply_text:
            return None
        from core.llm_client import LLMClient
        cleaned = re.sub(r"<think>.*?(?:</think>|$)", "", reply_text, flags=re.DOTALL).strip()
        if "</think>" in cleaned:
            cleaned = cleaned.split("</think>")[-1].strip()

        # 1. إذا وُجد وسم <tool_call> (مغلق أو مقطوع)
        if "<tool_call>" in cleaned:
            tc_body = cleaned.split("<tool_call>", 1)[1]
            if "</tool_call>" in tc_body:
                tc_body = tc_body.split("</tool_call>", 1)[0]
            parsed = LLMClient._extract_json(tc_body.strip())
            if isinstance(parsed, dict):
                if parsed.get("name"):
                    return {"name": parsed["name"], "args": parsed.get("args") or {}}
                act = parsed.get("action")
                if isinstance(act, dict) and act.get("name"):
                    return {"name": act["name"], "args": act.get("args") or {}}

        # 2. إذا أخرج الموديل كائن JSON مباشر (سواء بصيغة agent_decision أو {"name": "...", "args": {...}})
        if "{" in cleaned and ('"action"' in cleaned or '"name"' in cleaned):
            parsed = LLMClient._extract_json(cleaned)
            if isinstance(parsed, dict):
                act = parsed.get("action")
                if isinstance(act, dict) and act.get("name"):
                    return {"name": act["name"], "args": act.get("args") or {}}
                if parsed.get("name") and isinstance(parsed.get("args"), dict):
                    return {"name": parsed["name"], "args": parsed["args"]}
        return None

    @staticmethod
    def _clean_llm_reply_for_whatsapp(reply_text: str) -> str:
        """Strip any `<think>...</think>`, `<tool_call>...</tool_call>`, or raw JSON wrapper so only clean text is sent."""
        if not reply_text:
            return ""
        cleaned = reply_text
        if "</think>" in cleaned:
            cleaned = cleaned.split("</think>")[-1]
        cleaned = re.sub(r"<think>.*?(?:</think>|$)", "", cleaned, flags=re.DOTALL).strip()
        cleaned = re.sub(r"<tool_call>.*?(?:</tool_call>|$)", "", cleaned, flags=re.DOTALL).strip()

        if "{" in cleaned and ('"response"' in cleaned or '"thought"' in cleaned or '"action"' in cleaned):
            try:
                from core.llm_client import LLMClient
                data = LLMClient._extract_json(cleaned)
                if isinstance(data, dict):
                    # إذا كان الكائن مجرد استدعاء أداة بدون response نصي، لا ترسل الكود الخام للمستخدم!
                    if data.get("action") and not data.get("response"):
                        return ""
                    if data.get("name") and "args" in data and not data.get("response"):
                        return ""
                    if data.get("response"):
                        return str(data["response"]).strip()
            except Exception:
                pass
        # حماية إضافية: إذا بدأ النص ببقايا JSON مهرب مثل \n أو {"name":
        if cleaned.startswith('\\n') or re.match(r'^\s*\{\s*"(name|thought|action)"', cleaned):
            return ""
        return cleaned.strip()

    async def _keep_presence_alive(self, target_chat: str, presence_type: str, stop_event: asyncio.Event):
        """Keep WhatsApp presence (recording/composing) active until processing finishes."""
        while not stop_event.is_set():
            try:
                await self.connector.send_presence(target_chat, presence_type)
            except Exception:
                pass
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=4.0)
            except asyncio.TimeoutError:
                pass

    async def _process_whatsapp_isolated(self, msg: Dict[str, Any], text: str, is_voice_input: bool = False):
        """معالجة رسالة واتساب في جلسة منفصلة وشخصية شاملة دون مقاطعة شاشة أو مهام الديسكتوب"""
        target_chat = msg.get("chat_id") or msg.get("sender")
        media = msg.get("media")
        cfg = self._config()

        # Start continuous presence update (composing while LLM runs, recording while voice synthesizes)
        presence_stop = asyncio.Event()
        presence_task = None
        if target_chat:
            presence_task = asyncio.create_task(self._keep_presence_alive(target_chat, "composing", presence_stop))

        try:
            # استرجاع سجل محادثة واتساب لهذه الجلسة فقط لضمان تماسك الحوار المستمر
            chat_id = msg.get("chat_id") or msg.get("sender") or "general"
            phone_num = _digits(chat_id)
            session_id = f"whatsapp-{phone_num if phone_num else chat_id.split('@')[0]}"

            history_msgs = []
            if self.session_manager:
                sess = self.session_manager.get_session(session_id) or {}
                for m in (sess.get("messages", [])[-8:]):  # آخر 8 رسائل من محادثة واتساب
                    r = m.get("role")
                    c = m.get("text") or m.get("content") or ""
                    if r in ("user", "assistant") and c:
                        history_msgs.append({"role": r, "content": c})

            # حفظ أي وسائط أو ملفات واردة فوراً ومحلياً داخل مجلد المشروع data/whatsapp_media/ فقط
            saved_local_path = msg.get("_saved_local_path")
            if not saved_local_path and media and media.get("data_base64"):
                saved_local_path = await asyncio.to_thread(_save_whatsapp_incoming_media, media)

            # تحضير المحتوى المتعدد الوسائط إذا كانت الرسالة تحتوي على وسائط أو ملفات
            m_type = (media.get("type") or "").lower() if media else ""
            fn = (media.get("filename") or "file") if media else "file"
            mime = (media.get("mime") or "").lower() if media else ""

            if media and m_type == "image" and media.get("data_base64"):
                caption_text = (
                    f"{text}\n[مسار الصورة المحفوظة في المشروع]: `{saved_local_path}`"
                    if (text and saved_local_path) else (
                        text or f"يرجى فحص هذه الصورة وتحليل محتواها بدقة والإجابة عليها. مسار الصورة: `{saved_local_path}`"
                    )
                )
                user_msg_content = [
                    {"type": "text", "text": caption_text},
                    {"type": "image_url", "image_url": {"url": f"data:{media.get('mime', 'image/jpeg')};base64,{media['data_base64']}"}}
                ]
            elif media and media.get("data_base64"):
                # ملفات مستندات، أرشيفات، أكواد، أو أي نوع ملفات أخرى
                doc_text = await asyncio.to_thread(_extract_document_text, media)
                storage_notice = f"\n[تم حفظ الملف محلياً في مجلد المشروع]: `{saved_local_path}`" if saved_local_path else ""
                if doc_text:
                    logger.info("Successfully extracted %d characters from document '%s'", len(doc_text), fn)
                    doc_prompt = (
                        f"قام المستخدم بإرسال ملف باسم: `{fn}`{storage_notice}\n"
                        f"المحتوى المستخرج من الملف بدقة:\n"
                        f"```\n{doc_text}\n```\n\n"
                        f"{text if text else 'يرجى قراءة محتوى هذا الملف وتحليله والإجابة على استفساري بناءً عليه.'}"
                    )
                    user_msg_content = doc_prompt
                else:
                    if "image" in mime:
                        user_msg_content = [
                            {"type": "text", "text": (text or f"يرجى فحص هذا الملف `{fn}`") + storage_notice},
                            {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{media['data_base64']}"}}
                        ]
                    else:
                        user_msg_content = (
                            f"قام المستخدم بإرسال ملف باسم: `{fn}`{storage_notice}\n"
                            f"الملف متاح لك في مسار المشروع أعلاه لاستخدامه وفحصه بالكامل، طلب المستخدم بخصوصه: {text or 'يرجى التعامل مع الملف وتنفيذ المطلوب'}"
                        )
            else:
                user_msg_content = text or (f"[تسجيل صوتي]" if is_voice_input else "[رسالة]")

            # إضافة رسالة المستخدم الحالية
            history_msgs.append({"role": "user", "content": user_msg_content})

            # استخراج التوقيت والتاريخ الفعلي للرسالة المستلمة لحظياً
            msg_ts = msg.get("timestamp") or msg.get("ts")
            try:
                if msg_ts:
                    ts_num = float(msg_ts)
                    # Handle milliseconds if timestamp > 1e11
                    if ts_num > 1e11:
                        ts_num /= 1000.0
                    msg_dt = datetime.datetime.fromtimestamp(ts_num)
                else:
                    msg_dt = datetime.datetime.now()
            except Exception:
                msg_dt = datetime.datetime.now()

            msg_time_str = msg_dt.strftime("%A, %B %d, %Y at %I:%M:%S %p")
            msg_date_only = msg_dt.strftime("%Y-%m-%d")

            live_context = ""
            if text:
                live_info = await asyncio.to_thread(_fetch_live_web_context, text)
                pc_info = await asyncio.to_thread(_inspect_local_pc_context, text)
                if live_info:
                    logger.info("Retrieved live web context for query: %s", text[:50])
                    live_context += (
                        f"\n\n[REAL-TIME WEB INFORMATION (SEARCHED FOR DATE {msg_date_only})]:\n"
                        f"{live_info}\n"
                        f"Use this fresh real-time web data to provide an accurate answer."
                    )
                if pc_info:
                    logger.info("Retrieved verified local PC context for query: %s", text[:50])
                    live_context += f"\n\n{pc_info}"

            # Workspace Context & Recent WhatsApp Media Cache Context
            try:
                from core.capabilities import capabilities
                ws_root = capabilities.workspace_root
            except Exception:
                ws_root = None

            projects_default_dir = str(Path.home() / "Projects")
            live_context += (
                f"\n\n[LOCAL WORKSPACE & PROJECTS CONTEXT]:\n"
                f"- Active Workspace Root: {ws_root or 'None'}\n"
                f"- Default User Projects Directory: {projects_default_dir}\n"
            )

            # Check recent files in MEDIA_CACHE_DIR (data/whatsapp_media/)
            try:
                if MEDIA_CACHE_DIR.exists():
                    media_files = sorted(MEDIA_CACHE_DIR.iterdir(), key=lambda f: f.stat().st_mtime, reverse=True)[:5]
                    if media_files:
                        lines = [f"- `{f.name}` (Full Path: `{f.resolve()}`)" for f in media_files]
                        live_context += (
                            f"\n[RECENTLY RECEIVED FILES & PACKAGES ON WHATSAPP (Saved in data/whatsapp_media/)]:\n"
                            + "\n".join(lines) + "\n"
                            f"If the user asks to install, extract, inspect, or apply a package/file sent earlier, use the exact file path above!\n"
                        )
            except Exception as e:
                logger.debug("Failed to list recent whatsapp media: %s", e)

            current_sys_prompt = (
                f"{WHATSAPP_SYSTEM_PROMPT}\n\n"
                f"CURRENT INCOMING MESSAGE TIMESTAMP & REALITY CONTEXT:\n"
                f"- The exact date and time of this incoming message is: {msg_time_str}.\n"
                f"- This is the current real-world present time of the user's message.\n"
                f"- Your knowledge and world timeline extends to this exact present time.\n"
                f"- NEVER say this date or year is in the future. Today in this reality is genuinely {msg_time_str}."
                f"{live_context}"
            )

            messages_payload = [
                {"role": "system", "content": current_sys_prompt},
                *history_msgs
            ]

            logger.info("Generating isolated WhatsApp response for chat %s (is_voice=%s, has_media=%s)...",
                        target_chat, is_voice_input, bool(media))
            reply = ""
            try:
                max_tool_steps = 20
                for step_idx in range(max_tool_steps):
                    raw_reply = await self.llm_client.chat_completion(messages_payload, temperature=0.5)
                    raw_reply = (raw_reply or "").strip()
                    tool_call = self._extract_whatsapp_tool_call(raw_reply)
                    if not tool_call:
                        # إذا كان هناك وسم tool_call مقطوع لم يتمكن المحلل من قراءته
                        if "<tool_call>" in raw_reply and "</tool_call>" not in raw_reply:
                            messages_payload.append({"role": "assistant", "content": raw_reply})
                            messages_payload.append({
                                "role": "user",
                                "content": (
                                    "⚠️ انقطع استدعاء الأداة السابق لأنه طويل جداً أو غير مكتمل. "
                                    "يرجى تنفيذ العملية بأداة أكثر إيجازاً (مثلاً عبر سكربت أو تقسيم التعديل أو تشغيل أمر مباشر) "
                                    "أو كتابة الرد النهائي للمستخدم الآن."
                                )
                            })
                            continue

                        reply = self._clean_llm_reply_for_whatsapp(raw_reply)
                        break

                    t_name = tool_call["name"]
                    t_args = tool_call.get("args") or {}
                    logger.info("WhatsApp Agent invoking tool [step %d/%d]: %s(%s)", step_idx + 1, max_tool_steps, t_name, t_args)
                    tool_res = await self._execute_whatsapp_tool(t_name, t_args, target_chat)
                    import json
                    tool_res_str = json.dumps(tool_res, ensure_ascii=False)[:8000]
                    messages_payload.append({"role": "assistant", "content": raw_reply})
                    messages_payload.append({
                        "role": "user",
                        "content": (
                            f"[TOOL EXECUTION RESULT FOR `{t_name}`]:\n{tool_res_str}\n\n"
                            f"If more tool calls are needed, output the next `<tool_call>...</tool_call>`. "
                            f"Otherwise, provide the final direct answer to the user now without any `<tool_call>` tags."
                        )
                    })
                else:
                    # انتهت جميع خطوات الحلقة المتاحة وما زال الرد استدعاء أداة
                    reply = self._clean_llm_reply_for_whatsapp(raw_reply)
                    if not reply:
                        # طلب نهائي من الموديل لتلخيص ما تم إنجازه للمستخدم بالعربية بدون أدوات
                        try:
                            messages_payload.append({"role": "assistant", "content": raw_reply})
                            messages_payload.append({
                                "role": "user",
                                "content": "تم الانتهاء من تنفيذ العمليات. يرجى الآن كتابة ردك النهائي والشامل للمستخدم بالعربية بدون أي استدعاءات أدوات إضافية."
                            })
                            summary_reply = await self.llm_client.chat_completion(messages_payload, temperature=0.5)
                            reply = self._clean_llm_reply_for_whatsapp(summary_reply)
                        except Exception:
                            pass
            except Exception as llm_err:
                logger.error("LLM chat_completion failed for WhatsApp: %s", llm_err)
                reply = f"⚠️ مرحباً بك! استلمت رسالتك بنجاح، لكن محرك الذكاء الاصطناعي (LM Studio أو المزود المحدد) غير متصل أو واجه خطأ:\n`{llm_err}`\nيرجى التأكد من تشغيل نموذج الذكاء في LM Studio أو ضبط المفتاح من إعدادات تاليجنت."

            if not reply:
                reply = "أهلاً وسهلاً ! تكرم عينك، معك تاليجينت كيف فيني ساعدك اليوم؟"

            # تسجيل رد المساعد في جلسة واتساب
            self._record_whatsapp_session_message(msg, role="assistant", content=reply)

            # تجهيز الترويسة المخصصة والنص المنسق
            formatted_reply = self._format_with_header(reply, cfg)

            # تحديد هل يجب الرد بتسجيل صوتي:
            # 1. إذا أرسل المستخدم تسجيلاً صوتياً (Voice Note).
            # 2. أو إذا طلب المستخدم صراحة في رسالته النصية رداً صوتياً بالعربية أو الإنجليزية أو الألمانية.
            should_send_voice = is_voice_input or _is_voice_requested_in_text(text)
            if not is_voice_input and should_send_voice:
                logger.info("User requested voice response explicitly via text: '%s'", text)

            audio_b64 = None
            if should_send_voice:
                logger.info("Synthesizing voice response for WhatsApp (mode=%s, is_voice_input=%s)...",
                            cfg.get("voice_mode", "fast"), is_voice_input)
                # Switch presence to recording
                if target_chat and presence_task and not presence_task.done():
                    presence_stop.set()
                    try: await presence_task
                    except Exception: pass
                    presence_stop = asyncio.Event()
                    presence_task = asyncio.create_task(self._keep_presence_alive(target_chat, "recording", presence_stop))

                try:
                    audio_b64 = await _synthesize_voice_ogg(reply, voice_config=cfg)
                except Exception as ex:
                    logger.warning("Failed to synthesize voice response: %s", ex)

            # Stop presence updates
            if presence_task and not presence_task.done():
                presence_stop.set()
                try: await presence_task
                except Exception: pass


            # إرسال الرد الصوتي إن وجد، أو إرسال الرد النصي
            if audio_b64:
                # إرسال الويس نوت أولاً
                await self.connector.send_message(
                    recipient=target_chat,
                    content="",
                    audio_base64=audio_b64,
                    is_voice=True,
                    quoted_id=msg.get("message_id"),
                    quoted_text=text,
                    quoted_from_me=bool(msg.get("from_me")),
                    quoted_participant=msg.get("sender") if str(msg.get("chat_id", "")).endswith("@g.us") else None
                )
                # ثم إرسال النص المرافق المكتوب بشكل منسق مع الترويسة
                await self.connector.send_message(
                    recipient=target_chat,
                    content=formatted_reply,
                    quoted_id=None
                )
            else:
                await self.connector.send_message(
                    recipient=target_chat,
                    content=formatted_reply,
                    quoted_id=msg.get("message_id"),
                    quoted_text=text,
                    quoted_from_me=bool(msg.get("from_me")),
                    quoted_participant=msg.get("sender") if str(msg.get("chat_id", "")).endswith("@g.us") else None
                )
        except Exception as e:
            logger.error("Error processing isolated WhatsApp message: %s", e)
        finally:
            if self.engine and hasattr(self.engine, "_broadcast_window_glow"):
                try:
                    await self.engine._broadcast_window_glow(False)
                except Exception:
                    pass
            if target_chat:
                try:
                    await self.connector.send_presence(target_chat, "paused")
                except Exception:
                    pass

    async def on_engine_assistant_response(self, text: str):
        """الرد على واتساب عند صدور نتيجة من محرك TaliGent"""
        if not self._pending_responses:
            return
        origin = self._pending_responses.pop(0)
        clean_text = (text or "").strip()
        if not clean_text:
            return

        formatted_reply = self._format_with_header(clean_text, self._config())
        recipient = origin.get("chat_id") or origin.get("sender")
        if not recipient:
            return

        # تسجيل رد المساعد في جلسة واتساب المقابلة
        self._record_whatsapp_session_message(origin, role="assistant", content=clean_text)

        try:
            logger.info("Replying to WhatsApp message %s on chat %s", origin.get("message_id"), recipient)
            await self.connector.send_message(
                recipient=recipient,
                content=formatted_reply,
                quoted_id=origin.get("message_id"),
                quoted_text=origin.get("text"),
                quoted_from_me=origin.get("from_me", False),
                quoted_participant=origin.get("sender") if origin.get("chat_id", "").endswith("@g.us") else None
            )
            # إذا لم يعد هناك مهام قيد المعالجة، نوقف إشارة الكتابة
            if not self._pending_responses:
                await self.connector.send_presence(recipient, "paused")
        except Exception as e:
            logger.error("Failed to send WhatsApp response: %s", e)

    def _record_whatsapp_session_message(self, meta: Dict[str, Any], role: str, content: str):
        """تسجيل رسائل واتساب في جلسة مخصصة ومنفصلة تماماً عن محادثات الديسكتوب والمشاريع"""
        try:
            from core.sessions import SessionManager
            sm = self.session_manager or SessionManager()
            chat_id = meta.get("chat_id") or meta.get("sender") or "general"
            phone_num = _digits(chat_id)
            session_id = f"whatsapp-{phone_num if phone_num else chat_id.split('@')[0]}"

            existing = sm.get_session(session_id) or {}
            msgs = list(existing.get("messages", []))
            now = datetime.datetime.now()
            time_str = now.strftime("%Y-%m-%d %H:%M")

            msgs.append({
                "id": meta.get("message_id") or f"wa-{int(now.timestamp()*1000)}",
                "role": role,
                "text": content,
                "time": time_str
            })

            title = existing.get("title")
            if not title:
                title = f"واتساب: +{phone_num}" if phone_num else f"واتساب: {chat_id}"

            session_data = {
                "id": session_id,
                "title": title,
                "section": "WhatsApp",
                "category": "whatsapp",
                "channel": "whatsapp",
                "chat_id": chat_id,
                "phone": f"+{phone_num}" if phone_num else "",
                "timestamp": time_str,
                "workspace_root": None,
                "messages": msgs
            }
            sm.save_or_update_session(session_data)

            # إرسال تحديث الجلسات للواجهة فوراً
            all_sessions = sm.get_all_sessions()
            asyncio.create_task(self.broadcast({
                "type": "sessions_list",
                "sessions": all_sessions
            }))
        except Exception as e:
            logger.debug("Failed to record WhatsApp session message: %s", e)

    # ------------------------------------------------------------ lifecycle
    async def start(self):
        """تشغيل تلقائي عند الإقلاع إن كان مفعلاً ولديه جلسة محفوظة"""
        cfg = self._config()
        if cfg["enabled"] and cfg["auto_connect"] and self.connector.has_session():
            logger.info("Auto-connecting WhatsApp (saved session found)")
            await self.connector.connect()

    async def shutdown(self):
        try:
            await self.connector.disconnect()
        except Exception:
            pass

    # ---------------------------------------------------------- UI commands
    @staticmethod
    def _validate(updates: Dict[str, Any]) -> Dict[str, Any]:
        clean: Dict[str, Any] = {}
        for k, v in (updates or {}).items():
            if k not in EDITABLE_KEYS:
                continue
            if k == "mode":
                if v not in ("self-chat", "bot"):
                    raise ValueError("وضع غير صالح")
                clean[k] = v
            elif k == "allowed_users":
                items = v if isinstance(v, list) else [v]
                valid_nums = []
                has_invalid = False
                for item in items:
                    d = _digits(str(item or ""))
                    if not d:
                        continue
                    if not (8 <= len(d) <= 15):
                        has_invalid = True
                        continue
                    formatted = "+" + d
                    if formatted not in valid_nums:
                        valid_nums.append(formatted)
                if not valid_nums and (has_invalid or (items and any(str(x).strip() for x in items))):
                    raise ValueError("يجب إدخال أرقام هواتف صالحة بالصيغة الدولية (8-15 رقماً مع رمز الدولة)")
                clean[k] = valid_nums
            elif k == "activation_keywords":
                items = v if isinstance(v, list) else [v]
                clean_kws = []
                for item in items:
                    word = str(item or "").strip()
                    if word and word not in clean_kws:
                        clean_kws.append(word)
                clean[k] = clean_kws
            elif k == "response_header":
                clean[k] = "" if v is None else str(v).strip()[:160]
            elif k == "voice_mode":
                from core.features import feature_manager
                if v == "elevenlabs" and not feature_manager.is_enabled("elevenlabs_tts"):
                    clean[k] = "fast"
                elif v == "clone" and not feature_manager.is_enabled("voice_cloning_xtts"):
                    clean[k] = "fast"
                else:
                    clean[k] = v if v in ("clone", "elevenlabs", "fast") else "fast"
            elif k == "voice_sample":
                clean[k] = str(v or "default_arabic.wav").strip()
            elif k == "voice_gender":
                clean[k] = "female" if v == "female" else "male"
            elif k == "edge_voice_id":
                clean[k] = str(v or "ar-JO-TaimNeural").strip()
            elif k == "edge_voice_id_en":
                clean[k] = str(v or "en-US-AndrewMultilingualNeural").strip()
            elif k == "edge_voice_id_de":
                clean[k] = str(v or "de-DE-FlorianMultilingualNeural").strip()
            elif k == "eleven_voice_id":
                clean[k] = str(v or "TX3LPaxmHKxFdv7VOQHJ").strip()
            elif k == "eleven_api_key":
                clean[k] = str(v or "").strip()
            elif k == "voice_speed":
                try:
                    clean[k] = float(v)
                except (ValueError, TypeError):
                    clean[k] = 1.0
            elif k == "voice_temperature":
                try:
                    clean[k] = float(v)
                except (ValueError, TypeError):
                    clean[k] = 0.3
            else:
                clean[k] = bool(v)
        return clean

    async def handle_command(self, msg_type: str, data: Dict[str, Any]) -> Dict[str, Any]:
        ok, error = True, None
        try:
            if msg_type == "whatsapp_connect":
                self.config_manager.update_platform_config("whatsapp", {"enabled": True})
                self.connector.update_config(self._config())
                ok = await self.connector.connect()
            elif msg_type == "whatsapp_disconnect":
                await self.connector.disconnect()
            elif msg_type == "whatsapp_logout":
                await self.connector.logout()
            elif msg_type == "whatsapp_preview_voice":
                from core.features import feature_manager
                v_type = data.get("voice_type")     # "edge", "eleven", "clone"
                v_id = data.get("voice_id")
                v_speed = data.get("voice_speed")
                v_api_key = data.get("api_key")
                if v_type in ("eleven", "elevenlabs") and not feature_manager.is_enabled("elevenlabs_tts"):
                    res_payload = self.status_payload()
                    res_payload.update({"request": msg_type, "ok": False, "pro_required": True, "request_error": "ميزة ElevenLabs HD متوفرة في نسخة TaliGent Pro."})
                    return res_payload
                if v_type == "clone" and not feature_manager.is_enabled("voice_cloning_xtts"):
                    res_payload = self.status_payload()
                    res_payload.update({"request": msg_type, "ok": False, "pro_required": True, "request_error": "ميزة الاستنساخ الصوتي المحلي (XTTS-v2) متوفرة في نسخة TaliGent Pro."})
                    return res_payload
                preview_audio = await self._generate_preview_audio(
                    v_type, v_id, voice_speed=v_speed, api_key=v_api_key
                )
                res_payload = self.status_payload()
                res_payload["preview_audio"] = preview_audio
                res_payload["preview_voice_id"] = v_id
                res_payload["request"] = msg_type
                res_payload["ok"] = bool(preview_audio)
                if not preview_audio and v_type in ("eleven", "elevenlabs"):
                    res_payload["request_error"] = "تعذر توليد معاينة ElevenLabs. تأكد من صلاحية مفتاح API ورصيد الأحرف."
                return res_payload
            elif msg_type == "whatsapp_verify_elevenlabs":
                from core.features import feature_manager
                voice_pro = feature_manager.get_provider("voice_pro")
                if not voice_pro or not feature_manager.is_enabled("elevenlabs_tts"):
                    ok, error = False, "ميزة الربط مع ElevenLabs متاحة في نسخة TaliGent Pro."
                else:
                    key = str(data.get("api_key") or self._config().get("eleven_api_key") or "").strip()
                    if not key:
                        ok, error = False, "الرجاء إدخال مفتاح ElevenLabs API Key"
                    else:
                        v_ok, fetched_voices, v_err = await asyncio.to_thread(voice_pro.verify_eleven_key_sync, key, True)
                        if v_ok:
                            self.config_manager.update_platform_config("whatsapp", {"eleven_api_key": key})
                            res_payload = self.status_payload()
                            res_payload["eleven_verified"] = True
                            res_payload["eleven_voices_count"] = len(fetched_voices)
                            res_payload["request"] = msg_type
                            res_payload["ok"] = True
                            return res_payload
                        else:
                            ok, error = False, v_err or "فشل التحقق من مفتاح ElevenLabs"
            elif msg_type == "whatsapp_save_config":
                updates = self._validate(data.get("config") or {})
                self.config_manager.update_platform_config("whatsapp", updates)
                self.connector.update_config(self._config())
                if updates.get("enabled") is False and self.connector.state != "disconnected":
                    await self.connector.disconnect()
        except ValueError as e:
            ok, error = False, str(e)
        except Exception as e:
            logger.error("WhatsApp command %s failed: %s", msg_type, e)
            ok, error = False, str(e)
        payload = self.status_payload()
        payload["request"] = msg_type
        payload["ok"] = ok
        if error:
            payload["request_error"] = error
        return payload
