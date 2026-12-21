"""
TaliGent-NextGen — Native Media Studio & LTXDesktop Bridge.
Provides reliable Windows-safe FFmpeg + Pillow post-production:
- Full video inspection & labeled storyboard contact sheet (so LLMs actually see what happened)
- Silence/pause detection & frame-synced A/V silence trimming
- 10 varied non-repeating cinematic camera motion presets for image animation (Ken Burns)
- Pure Pillow Arabic-RTL/English subtitle & title overlay burning (zero Windows drawtext escaping bugs)
- Normalized multi-clip stitching & varied xfade transitions (safe for mixed silent/voiced clips)
- Smart audio/lip-sync duration alignment & narration/BGM ducking mix
- Dedicated LTXDesktop discovery, health probe, launch, API request, and LTX workflow scanner
"""

from __future__ import annotations

import asyncio
import json
import logging
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("MediaStudio")

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if sys.platform == "win32" else 0

# Module-level history so consecutive animate_images calls avoid repeating the exact same camera move
_LAST_MOTIONS: List[str] = []

CAMERA_MOTIONS: Tuple[str, ...] = (
    "push_in_center",
    "pan_left_to_right",
    "pull_out_reveal",
    "tilt_up_hero",
    "diagonal_push_tr",
    "pan_right_to_left",
    "tilt_down_establish",
    "diagonal_pull_bl",
    "gentle_drift_orbit",
    "punch_in_focus",
)

TRANSITION_CYCLE: Tuple[str, ...] = (
    "fade",
    "smoothleft",
    "dissolve",
    "smoothright",
    "wipeleft",
    "circleopen",
)

# ---------------------------------------------------------------------------
# Pure-Python Arabic Contextual Shaping & RTL Reordering (Pillow fallback)
# ---------------------------------------------------------------------------
_AR_FORMS: Dict[int, Tuple[int, int, int, int]] = {
    # codepoint: (isolated, final, initial, medial)
    0x0621: (0xFE80, 0xFE80, 0xFE80, 0xFE80),  # ء
    0x0622: (0xFE81, 0xFE82, 0xFE81, 0xFE82),  # آ
    0x0623: (0xFE83, 0xFE84, 0xFE83, 0xFE84),  # أ
    0x0624: (0xFE85, 0xFE86, 0xFE85, 0xFE86),  # ؤ
    0x0625: (0xFE87, 0xFE88, 0xFE87, 0xFE88),  # إ
    0x0626: (0xFE89, 0xFE8A, 0xFE8B, 0xFE8C),  # ئ
    0x0627: (0xFE8D, 0xFE8E, 0xFE8D, 0xFE8E),  # ا
    0x0628: (0xFE8F, 0xFE90, 0xFE91, 0xFE92),  # ب
    0x0629: (0xFE93, 0xFE94, 0xFE93, 0xFE94),  # ة
    0x062A: (0xFE95, 0xFE96, 0xFE97, 0xFE98),  # ت
    0x062B: (0xFE99, 0xFE9A, 0xFE9B, 0xFE9C),  # ث
    0x062C: (0xFE9D, 0xFE9E, 0xFE9F, 0xFEA0),  # ج
    0x062D: (0xFEA1, 0xFEA2, 0xFEA3, 0xFEA4),  # ح
    0x062E: (0xFEA5, 0xFEA6, 0xFEA7, 0xFEA8),  # خ
    0x062F: (0xFEA9, 0xFEAA, 0xFEA9, 0xFEAA),  # د
    0x0630: (0xFEAB, 0xFEAC, 0xFEAB, 0xFEAC),  # ذ
    0x0631: (0xFEAD, 0xFEAE, 0xFEAD, 0xFEAE),  # ر
    0x0632: (0xFEAF, 0xFEB0, 0xFEAF, 0xFEB0),  # ز
    0x0633: (0xFEB1, 0xFEB2, 0xFEB3, 0xFEB4),  # س
    0x0634: (0xFEB5, 0xFEB6, 0xFEB7, 0xFEB8),  # ش
    0x0635: (0xFEB9, 0xFEBA, 0xFEBB, 0xFEBC),  # ص
    0x0636: (0xFEBD, 0xFEBE, 0xFEBF, 0xFEC0),  # ض
    0x0637: (0xFEC1, 0xFEC2, 0xFEC3, 0xFEC4),  # ط
    0x0638: (0xFEC5, 0xFEC6, 0xFEC7, 0xFEC8),  # ظ
    0x0639: (0xFEC9, 0xFECA, 0xFECB, 0xFECC),  # ع
    0x063A: (0xFECD, 0xFECE, 0xFECF, 0xFED0),  # غ
    0x0640: (0x0640, 0x0640, 0x0640, 0x0640),  # ـ tatweel
    0x0641: (0xFED1, 0xFED2, 0xFED3, 0xFED4),  # ف
    0x0642: (0xFED5, 0xFED6, 0xFED7, 0xFED8),  # ق
    0x0643: (0xFED9, 0xFEDA, 0xFEDB, 0xFEDC),  # ك
    0x0644: (0xFEDD, 0xFEDE, 0xFEDF, 0xFEE0),  # ل
    0x0645: (0xFEE1, 0xFEE2, 0xFEE3, 0xFEE4),  # م
    0x0646: (0xFEE5, 0xFEE6, 0xFEE7, 0xFEE8),  # ن
    0x0647: (0xFEE9, 0xFEEA, 0xFEEB, 0xFEEC),  # ه
    0x0648: (0xFEED, 0xFEEE, 0xFEED, 0xFEEE),  # و
    0x0649: (0xFEEF, 0xFEF0, 0xFEEF, 0xFEF0),  # ى
    0x064A: (0xFEF1, 0xFEF2, 0xFEF3, 0xFEF4),  # ي
    0x067E: (0xFB56, 0xFB57, 0xFB58, 0xFB59),  # پ
    0x0686: (0xFB7A, 0xFB7B, 0xFB7C, 0xFB7D),  # چ
    0x0698: (0xFB8A, 0xFB8B, 0xFB8A, 0xFB8B),  # ژ
    0x06AF: (0xFB92, 0xFB93, 0xFB94, 0xFB95),  # گ
    0x06CC: (0xFBFC, 0xFBFD, 0xFBFE, 0xFBFF),  # ی
    0x06A9: (0xFB8E, 0xFB8F, 0xFB90, 0xFB91),  # ک
}
_RIGHT_ONLY = {0x0621, 0x0622, 0x0623, 0x0624, 0x0625, 0x0627, 0x0629, 0x062F, 0x0630, 0x0631, 0x0632, 0x0648, 0x0649, 0x0698}
_LAM_ALEF = {
    0x0622: (0xFEF5, 0xFEF6),
    0x0623: (0xFEF7, 0xFEF8),
    0x0625: (0xFEF9, 0xFEFA),
    0x0627: (0xFEFB, 0xFEFC),
}


def _has_arabic(text: str) -> bool:
    return any("\u0600" <= ch <= "\u06FF" or "\uFE70" <= ch <= "\uFEFF" for ch in (text or ""))


def _shape_arabic_line_fallback(text: str) -> str:
    """Shape Arabic letters into contextual forms and reorder mixed RTL/LTR runs visually."""
    chars = [ch for ch in text if not ("\u064B" <= ch <= "\u065F" or ch == "\u0670")]
    out: List[str] = []
    n = len(chars)
    i = 0
    while i < n:
        c = chars[i]
        cp = ord(c)
        if cp not in _AR_FORMS:
            out.append(c)
            i += 1
            continue
        prev_cp = ord(chars[i - 1]) if i > 0 else 0
        next_cp = ord(chars[i + 1]) if i + 1 < n else 0
        connects_prev = prev_cp in _AR_FORMS and prev_cp not in _RIGHT_ONLY and prev_cp != 0x0621
        if cp == 0x0644 and next_cp in _LAM_ALEF:
            iso_f, fin_f = _LAM_ALEF[next_cp]
            out.append(chr(fin_f if connects_prev else iso_f))
            i += 2
            continue
        connects_next = cp not in _RIGHT_ONLY and next_cp in _AR_FORMS and next_cp != 0x0621
        iso_f, fin_f, ini_f, med_f = _AR_FORMS[cp]
        if connects_prev and connects_next:
            out.append(chr(med_f))
        elif connects_prev:
            out.append(chr(fin_f))
        elif connects_next:
            out.append(chr(ini_f))
        else:
            out.append(chr(iso_f))
        i += 1

    # Visual RTL ordering: reverse line while keeping contiguous Latin/digit runs LTR
    shaped = "".join(out)
    tokens = re.findall(r"[A-Za-z0-9][A-Za-z0-9._:/+\-%]*|[^A-Za-z0-9]+", shaped)
    visual_parts: List[str] = []
    for tok in reversed(tokens):
        if re.match(r"^[A-Za-z0-9]", tok):
            visual_parts.append(tok)
        else:
            visual_parts.append(tok[::-1])
    return "".join(visual_parts)


def shape_text_for_pillow(text: str) -> str:
    """Shape Arabic RTL text cleanly for Pillow (uses arabic_reshaper+bidi if installed, else built-in shaper)."""
    if not _has_arabic(text):
        return text
    try:
        import arabic_reshaper  # type: ignore
        from bidi.algorithm import get_display  # type: ignore
        return "\n".join(get_display(arabic_reshaper.reshape(ln)) for ln in text.splitlines())
    except Exception:
        return "\n".join(_shape_arabic_line_fallback(ln) if _has_arabic(ln) else ln for ln in text.splitlines())


def _find_font(font_size: int = 44, bold: bool = True):
    from PIL import ImageFont
    candidates = [
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\tahomabd.ttf" if bold else r"C:\Windows\Fonts\tahoma.ttf",
        r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\DejaVuSans-Bold.ttf",
    ]
    for fp in candidates:
        if os.path.isfile(fp):
            try:
                return ImageFont.truetype(fp, font_size)
            except Exception:
                pass
    return ImageFont.load_default()


# ---------------------------------------------------------------------------
# Workspace & FFmpeg helpers
# ---------------------------------------------------------------------------
def _ffmpeg_bin() -> str:
    b = shutil.which("ffmpeg")
    if not b:
        raise RuntimeError("ffmpeg binary not found in PATH.")
    return b


def _ffprobe_bin() -> str:
    b = shutil.which("ffprobe")
    if not b:
        raise RuntimeError("ffprobe binary not found in PATH.")
    return b


def _resolve_path(raw: str, must_exist: bool = False) -> Path:
    from core.capabilities import capabilities
    p = Path(str(raw or "").strip().strip('"').strip("'"))
    if not p.is_absolute() and getattr(capabilities, "workspace_root", None):
        p = Path(capabilities.workspace_root) / p
    p = p.resolve()
    if must_exist and not p.exists():
        raise FileNotFoundError(f"Media file not found: {p}")
    return p


def _default_output(src: Optional[Path], suffix: str, ext: str = ".mp4") -> Path:
    from core.capabilities import capabilities
    if src and src.parent.exists():
        base_dir = src.parent
        stem = src.stem
    elif getattr(capabilities, "workspace_root", None):
        base_dir = Path(capabilities.workspace_root) / "outputs"
        stem = "media"
    else:
        base_dir = Path.cwd() / "outputs"
        stem = "media"
    base_dir.mkdir(parents=True, exist_ok=True)
    ts = int(time.time()) % 100000
    return (base_dir / f"{stem}_{suffix}_{ts}{ext}").resolve()


def _run_cmd(args: List[str], timeout: int = 300) -> subprocess.CompletedProcess:
    return subprocess.run(
        args,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        creationflags=_NO_WINDOW,
    )


def _fmt_ts(sec: float) -> str:
    s = max(0.0, float(sec))
    m = int(s // 60)
    r = s - m * 60
    return f"{m:02d}:{r:04.1f}"


def _parse_time_to_sec(val: Any) -> float:
    if isinstance(val, (int, float)):
        return max(0.0, float(val))
    s = str(val or "0").strip().replace(",", ".")
    parts = s.split(":")
    try:
        if len(parts) == 3:
            return float(parts[0]) * 3600 + float(parts[1]) * 60 + float(parts[2])
        if len(parts) == 2:
            return float(parts[0]) * 60 + float(parts[1])
        return max(0.0, float(parts[0]))
    except Exception:
        return 0.0


def probe_media(video_path: str) -> Dict[str, Any]:
    """Return structured technical metadata for a video or audio file via ffprobe."""
    fp = _resolve_path(video_path, must_exist=True)
    proc = _run_cmd([
        _ffprobe_bin(), "-v", "quiet", "-print_format", "json",
        "-show_format", "-show_streams", str(fp),
    ], timeout=30)
    if proc.returncode != 0:
        raise RuntimeError(f"ffprobe failed on {fp}: {proc.stderr[:400]}")
    data = json.loads(proc.stdout or "{}")
    fmt = data.get("format") or {}
    streams = data.get("streams") or []
    v_stream = next((s for s in streams if s.get("codec_type") == "video" and s.get("codec_name") != "mjpeg"), None)
    if v_stream is None:
        v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    fps = 0.0
    if v_stream:
        fr = str(v_stream.get("r_frame_rate") or v_stream.get("avg_frame_rate") or "0/1")
        if "/" in fr:
            num, den = fr.split("/", 1)
            try:
                if float(den) > 0:
                    fps = round(float(num) / float(den), 3)
            except Exception:
                pass
        else:
            try:
                fps = round(float(fr), 3)
            except Exception:
                pass

    dur = float(fmt.get("duration") or (v_stream or {}).get("duration") or (a_stream or {}).get("duration") or 0.0)
    return {
        "ok": True,
        "path": str(fp),
        "duration": round(dur, 3),
        "size_bytes": int(fmt.get("size") or fp.stat().st_size),
        "has_video": v_stream is not None,
        "has_audio": a_stream is not None,
        "width": int((v_stream or {}).get("width") or 0),
        "height": int((v_stream or {}).get("height") or 0),
        "fps": fps,
        "video_codec": (v_stream or {}).get("codec_name") or "",
        "pix_fmt": (v_stream or {}).get("pix_fmt") or "",
        "audio_codec": (a_stream or {}).get("codec_name") or "",
        "sample_rate": int((a_stream or {}).get("sample_rate") or 0),
        "channels": int((a_stream or {}).get("channels") or 0),
    }


def detect_silence(
    video_path: str,
    silence_threshold: str = "-35dB",
    silence_duration: float = 0.45,
) -> Dict[str, Any]:
    """Detect all silent gaps/pauses via FFmpeg silencedetect and return a structured QA report."""
    meta = probe_media(video_path)
    if not meta.get("has_audio"):
        return {
            "ok": True,
            "path": meta["path"],
            "has_audio": False,
            "duration": meta["duration"],
            "silences": [],
            "total_silence_sec": 0.0,
            "silence_ratio_pct": 0.0,
            "note": "File has no audio stream.",
        }
    proc = _run_cmd([
        _ffmpeg_bin(), "-hide_banner", "-i", meta["path"],
        "-af", f"silencedetect=noise={silence_threshold}:d={float(silence_duration)}",
        "-f", "null", "-",
    ], timeout=120)
    log_txt = (proc.stderr or "") + "\n" + (proc.stdout or "")
    silences: List[Dict[str, float]] = []
    cur_start: Optional[float] = None
    for line in log_txt.splitlines():
        ms = re.search(r"silence_start:\s*([0-9.eE+-]+)", line)
        if ms:
            cur_start = max(0.0, float(ms.group(1)))
            continue
        me = re.search(r"silence_end:\s*([0-9.eE+-]+)(?:\s*\|\s*silence_duration:\s*([0-9.eE+-]+))?", line)
        if me:
            end_t = float(me.group(1))
            start_t = cur_start if cur_start is not None else max(0.0, end_t - float(me.group(2) or 0.0))
            dur_t = float(me.group(2)) if me.group(2) else max(0.0, end_t - start_t)
            silences.append({
                "start": round(start_t, 3),
                "end": round(end_t, 3),
                "duration": round(dur_t, 3),
            })
            cur_start = None
    if cur_start is not None and meta["duration"] > cur_start:
        silences.append({
            "start": round(cur_start, 3),
            "end": round(meta["duration"], 3),
            "duration": round(meta["duration"] - cur_start, 3),
        })

    total_sil = round(sum(s["duration"] for s in silences), 3)
    ratio = round((total_sil / meta["duration"]) * 100.0, 1) if meta["duration"] > 0 else 0.0
    leading_dead_air = silences[0]["duration"] if silences and silences[0]["start"] <= 0.1 else 0.0
    trailing_dead_air = silences[-1]["duration"] if silences and meta["duration"] > 0 and (meta["duration"] - silences[-1]["end"]) <= 0.15 else 0.0
    return {
        "ok": True,
        "path": meta["path"],
        "has_audio": True,
        "duration": meta["duration"],
        "threshold": silence_threshold,
        "min_silence_duration": float(silence_duration),
        "silences": silences,
        "silence_count": len(silences),
        "total_silence_sec": total_sil,
        "silence_ratio_pct": ratio,
        "leading_dead_air_sec": round(leading_dead_air, 3),
        "trailing_dead_air_sec": round(trailing_dead_air, 3),
    }


def remove_silence(
    video_path: str,
    output_path: str = "",
    silence_threshold: str = "-35dB",
    silence_duration: float = 0.5,
    pad_sec: float = 0.12,
) -> Dict[str, Any]:
    """Frame-synced A/V jump-cut silence removal so audio and lips never drift."""
    report = detect_silence(video_path, silence_threshold, silence_duration)
    src = Path(report["path"])
    if not report.get("has_audio"):
        return {"ok": False, "error": "Input video has no audio stream for silence removal."}
    dur = float(report["duration"])
    silences = report.get("silences") or []
    if not silences or dur <= 0.2:
        return {
            "ok": True,
            "output_path": str(src),
            "trimmed": False,
            "removed_sec": 0.0,
            "output": f"No silence gaps >= {silence_duration}s found at {silence_threshold}. Original file unchanged.",
        }

    # Invert silences into kept speech windows with padding
    kept: List[Tuple[float, float]] = []
    cursor = 0.0
    pad = max(0.0, min(0.5, float(pad_sec)))
    for s in silences:
        seg_end = min(dur, s["start"] + pad)
        if seg_end - cursor >= 0.15:
            kept.append((cursor, seg_end))
        cursor = max(cursor, s["end"] - pad)
    if dur - cursor >= 0.15:
        kept.append((cursor, dur))

    # Merge overlapping intervals
    merged: List[Tuple[float, float]] = []
    for st, en in kept:
        if merged and st <= merged[-1][1] + 0.05:
            merged[-1] = (merged[-1][0], max(merged[-1][1], en))
        else:
            merged.append((st, en))
    if not merged:
        return {"ok": False, "error": "All audio appears silent at this threshold; try a lower silence_threshold like '-45dB'."}

    out_fp = _resolve_path(output_path) if output_path else _default_output(src, "nosilence", ".mp4")
    out_fp.parent.mkdir(parents=True, exist_ok=True)
    meta = probe_media(str(src))

    filter_parts: List[str] = []
    concat_in: List[str] = []
    for idx, (st, en) in enumerate(merged):
        if meta["has_video"]:
            filter_parts.append(f"[0:v]trim=start={st:.3f}:end={en:.3f},setpts=PTS-STARTPTS[v{idx}]")
            concat_in.append(f"[v{idx}]")
        filter_parts.append(f"[0:a]atrim=start={st:.3f}:end={en:.3f},asetpts=PTS-STARTPTS[a{idx}]")
        concat_in.append(f"[a{idx}]")

    n = len(merged)
    if meta["has_video"]:
        filter_parts.append("".join(concat_in) + f"concat=n={n}:v=1:a=1[outv][outa]")
        maps = ["-map", "[outv]", "-map", "[outa]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k"]
    else:
        filter_parts.append("".join(concat_in) + f"concat=n={n}:v=0:a=1[outa]")
        maps = ["-map", "[outa]", "-c:a", "aac", "-b:a", "192k"]

    with tempfile.NamedTemporaryFile("w", suffix=".ffscript", delete=False, encoding="utf-8") as tf:
        tf.write(";\n".join(filter_parts))
        script_p = tf.name
    try:
        proc = _run_cmd([_ffmpeg_bin(), "-y", "-i", str(src), "-filter_complex_script", script_p, *maps, str(out_fp)], timeout=300)
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr[-800:])
    finally:
        try:
            os.remove(script_p)
        except OSError:
            pass

    new_meta = probe_media(str(out_fp))
    removed = round(max(0.0, dur - new_meta["duration"]), 3)
    return {
        "ok": True,
        "output_path": str(out_fp),
        "trimmed": True,
        "segments_kept": n,
        "original_duration": dur,
        "new_duration": new_meta["duration"],
        "removed_sec": removed,
        "output": (
            f"Silence removed with frame-synced A/V trim: {dur:.2f}s -> {new_meta['duration']:.2f}s "
            f"(removed {removed:.2f}s across {n} kept speech segments). Saved: [{out_fp.name}](file:///{out_fp.as_posix()})"
        ),
    }


def inspect_video(
    video_path: str,
    output_dir: str = "",
    grid_cols: int = 4,
    grid_rows: int = 2,
    silence_threshold: str = "-35dB",
    silence_duration: float = 0.45,
) -> Dict[str, Any]:
    """Build a labeled timestamped storyboard contact sheet + silence & anomaly QA report."""
    from PIL import Image, ImageDraw, ImageStat

    meta = probe_media(video_path)
    src = Path(meta["path"])
    dur = float(meta["duration"] or 0.0)
    if not meta.get("has_video") or dur <= 0.0:
        return {"ok": False, "error": "Target file has no valid video stream to inspect."}

    sil_report = detect_silence(str(src), silence_threshold, silence_duration) if meta.get("has_audio") else {"silences": [], "total_silence_sec": 0.0}
    cols = max(2, min(6, int(grid_cols or 4)))
    rows = max(1, min(5, int(grid_rows or 2)))
    total_tiles = cols * rows
    start_t = min(0.15, dur * 0.03) if dur > 1.0 else 0.0
    end_t = max(start_t + 0.05, dur * 0.97)
    step = (end_t - start_t) / max(1, total_tiles - 1) if total_tiles > 1 else 0.0

    tmp_dir = Path(tempfile.mkdtemp(prefix="taligent_vidqa_"))
    tiles: List[Tuple[float, Image.Image, float]] = []
    black_frames: List[float] = []
    try:
        for idx in range(total_tiles):
            t_sec = round(min(max(0.0, start_t + idx * step), max(0.0, dur - 0.05)), 2)
            frame_p = tmp_dir / f"f_{idx:02d}.png"
            _run_cmd([_ffmpeg_bin(), "-y", "-ss", f"{t_sec:.2f}", "-i", str(src), "-frames:v", "1", "-q:v", "2", str(frame_p)], timeout=30)
            if frame_p.exists() and frame_p.stat().st_size > 0:
                img = Image.open(frame_p).convert("RGB")
                mean_luma = sum(ImageStat.Stat(img).mean[:3]) / 3.0
                if mean_luma < 10.0:
                    black_frames.append(t_sec)
                tiles.append((t_sec, img, mean_luma))

        if not tiles:
            return {"ok": False, "error": "Failed to extract video frames for inspection."}

        # Measure basic motion/change across sampled frames (detects frozen/static clips)
        diffs: List[float] = []
        for i in range(1, len(tiles)):
            a = tiles[i - 1][1].resize((96, 54)).tobytes()
            b = tiles[i][1].resize((96, 54)).tobytes()
            avg_diff = sum(abs(x - y) for x, y in zip(a, b)) / max(1, len(a))
            diffs.append(avg_diff)
        avg_motion = round(sum(diffs) / len(diffs), 2) if diffs else 0.0
        is_likely_static = avg_motion < 1.8

        tile_w = 384
        tile_h = max(160, int(round(tile_w * (meta["height"] / max(1, meta["width"]))))) if meta["width"] > 0 else 216
        header_h = 38
        canvas = Image.new("RGB", (cols * tile_w, header_h + rows * tile_h), (14, 18, 28))
        draw = ImageDraw.Draw(canvas)
        hdr_font = _find_font(18, bold=True)
        lbl_font = _find_font(16, bold=True)
        hdr_txt = f"{src.name}  |  {meta['width']}x{meta['height']}  |  {dur:.2f}s  |  {meta['fps']}fps  |  Audio: {'YES' if meta['has_audio'] else 'NO'}  |  Motion: {avg_motion}"
        draw.text((12, 9), hdr_txt[:130], fill=(226, 232, 240), font=hdr_font)

        for idx, (t_sec, img, luma) in enumerate(tiles):
            r = idx // cols
            c = idx % cols
            x0, y0 = c * tile_w, header_h + r * tile_h
            resized = img.resize((tile_w, tile_h), Image.Resampling.LANCZOS)
            canvas.paste(resized, (x0, y0))
            badge_bg = (185, 28, 28) if luma < 10.0 else (15, 23, 42)
            draw.rectangle([x0 + 6, y0 + 6, x0 + 104, y0 + 30], fill=badge_bg)
            draw.text((x0 + 12, y0 + 9), _fmt_ts(t_sec), fill=(255, 255, 255), font=lbl_font)

        out_base = _resolve_path(output_dir) if output_dir else src.parent
        out_base.mkdir(parents=True, exist_ok=True)
        sheet_p = (out_base / f"{src.stem}_storyboard_{int(time.time()) % 100000}.png").resolve()
        canvas.save(sheet_p, "PNG")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    anomalies: List[str] = []
    if black_frames:
        anomalies.append(f"Black/near-black frames detected at: {black_frames}")
    if is_likely_static:
        anomalies.append(f"Very low visual change across frames (avg_motion={avg_motion}) — clip may look frozen/static.")
    if sil_report.get("total_silence_sec", 0) >= 1.5:
        anomalies.append(f"Long total silence detected: {sil_report['total_silence_sec']}s ({sil_report.get('silence_ratio_pct', 0)}%).")

    return {
        "ok": True,
        "storyboard_path": str(sheet_p),
        "metadata": meta,
        "silence_qa": {
            "silence_count": sil_report.get("silence_count", 0),
            "total_silence_sec": sil_report.get("total_silence_sec", 0.0),
            "silence_ratio_pct": sil_report.get("silence_ratio_pct", 0.0),
            "silences": (sil_report.get("silences") or [])[:12],
        },
        "avg_motion_score": avg_motion,
        "is_likely_static": is_likely_static,
        "black_frames": black_frames,
        "anomalies": anomalies,
        "output": (
            f"Video inspection complete for `{src.name}` ({meta['width']}x{meta['height']}, {dur:.2f}s, {meta['fps']}fps, audio={meta['has_audio']}).\n"
            f"- Storyboard contact sheet: [{sheet_p.name}](file:///{sheet_p.as_posix()}) — call `inspect_image(path='{sheet_p.as_posix()}')` to visually understand every scene!\n"
            f"- Visual motion score: {avg_motion} ({'STATIC/FROZEN' if is_likely_static else 'DYNAMIC'})\n"
            f"- Silence QA: {sil_report.get('silence_count', 0)} pauses, {sil_report.get('total_silence_sec', 0.0)}s total.\n"
            + (f"- Anomalies: {'; '.join(anomalies)}" if anomalies else "- Anomalies: None detected.")
        ),
    }


# ---------------------------------------------------------------------------
# Varied Cinematic Camera Motion Generator (Zero-Repetition Ken Burns)
# ---------------------------------------------------------------------------
def _choose_motions(count: int, motion: str = "auto", motions: Optional[List[str]] = None) -> List[str]:
    global _LAST_MOTIONS
    if isinstance(motions, list) and motions:
        chosen = [m if m in CAMERA_MOTIONS else "push_in_center" for m in motions]
        while len(chosen) < count:
            next_m = next((c for c in CAMERA_MOTIONS if c != chosen[-1]), "pan_left_to_right")
            chosen.append(next_m)
        _LAST_MOTIONS = (chosen[-4:])
        return chosen[:count]

    m_req = str(motion or "auto").strip().lower()
    if m_req and m_req != "auto" and m_req in CAMERA_MOTIONS:
        return [m_req] * count

    # Choreographed non-repeating cycle starting after the last used motion
    start_idx = 0
    if _LAST_MOTIONS:
        last = _LAST_MOTIONS[-1]
        if last in CAMERA_MOTIONS:
            start_idx = (CAMERA_MOTIONS.index(last) + 1) % len(CAMERA_MOTIONS)
    chosen = [CAMERA_MOTIONS[(start_idx + i) % len(CAMERA_MOTIONS)] for i in range(count)]
    _LAST_MOTIONS = (chosen[-4:])
    return chosen


def _zoompan_expr(preset: str, frames: int, tw: int, th: int, fps: int) -> str:
    f = max(2, int(frames))
    p = f"(on/{f})"
    if preset == "push_in_center":
        return f"zoompan=z='1.0+0.18*{p}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={f}:s={tw}x{th}:fps={fps}"
    if preset == "pull_out_reveal":
        return f"zoompan=z='1.22-0.20*{p}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={f}:s={tw}x{th}:fps={fps}"
    if preset == "pan_left_to_right":
        return f"zoompan=z='1.18':x='(iw-iw/zoom)*{p}':y='ih/2-(ih/zoom/2)':d={f}:s={tw}x{th}:fps={fps}"
    if preset == "pan_right_to_left":
        return f"zoompan=z='1.18':x='(iw-iw/zoom)*(1-{p})':y='ih/2-(ih/zoom/2)':d={f}:s={tw}x{th}:fps={fps}"
    if preset == "tilt_up_hero":
        return f"zoompan=z='1.18':x='iw/2-(iw/zoom/2)':y='(ih-ih/zoom)*(1-{p})':d={f}:s={tw}x{th}:fps={fps}"
    if preset == "tilt_down_establish":
        return f"zoompan=z='1.18':x='iw/2-(iw/zoom/2)':y='(ih-ih/zoom)*{p}':d={f}:s={tw}x{th}:fps={fps}"
    if preset == "diagonal_push_tr":
        return f"zoompan=z='1.06+0.18*{p}':x='(iw-iw/zoom)*{p}':y='(ih-ih/zoom)*(1-{p})':d={f}:s={tw}x{th}:fps={fps}"
    if preset == "diagonal_pull_bl":
        return f"zoompan=z='1.24-0.18*{p}':x='(iw-iw/zoom)*(1-{p})':y='(ih-ih/zoom)*{p}':d={f}:s={tw}x{th}:fps={fps}"
    if preset == "gentle_drift_orbit":
        return f"zoompan=z='1.14+0.06*sin(3.14159*{p})':x='(iw-iw/zoom)*(0.5+0.35*sin(3.14159*{p}))':y='(ih-ih/zoom)*(0.5-0.25*cos(3.14159*{p}))':d={f}:s={tw}x{th}:fps={fps}"
    # punch_in_focus
    return f"zoompan=z='1.02+0.26*pow({p},0.65)':x='iw/2-(iw/zoom/2)':y='ih*0.42-(ih/zoom/2)':d={f}:s={tw}x{th}:fps={fps}"


def animate_images(
    inputs: Optional[List[str]] = None,
    image_path: str = "",
    output_path: str = "",
    duration_sec: float = 4.0,
    width: int = 1920,
    height: int = 1080,
    fps: int = 30,
    motion: str = "auto",
    motions: Optional[List[str]] = None,
    transition: str = "auto",
    transition_duration: float = 0.6,
) -> Dict[str, Any]:
    """Animate 1 or more still images using distinct non-repeating cinematic camera motions & transitions."""
    raw_list = list(inputs or [])
    if image_path and not raw_list:
        raw_list = [image_path]
    elif image_path and image_path not in raw_list:
        raw_list.insert(0, image_path)
    img_files = [_resolve_path(x, must_exist=True) for x in raw_list if str(x or "").strip()]
    if not img_files:
        return {"ok": False, "error": "Provide 'image_path' or 'inputs' list of image files."}

    tw = max(256, (int(width or 1920) // 2) * 2)
    th = max(256, (int(height or 1080) // 2) * 2)
    fps_i = max(15, min(60, int(fps or 30)))
    dur_f = max(1.0, float(duration_sec or 4.0))
    frames = max(15, int(round(dur_f * fps_i)))
    chosen_motions = _choose_motions(len(img_files), motion=motion, motions=motions)

    out_fp = _resolve_path(output_path) if output_path else _default_output(img_files[0], "animated", ".mp4")
    out_fp.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = Path(tempfile.mkdtemp(prefix="taligent_anim_"))
    clip_paths: List[Path] = []
    try:
        # Supersample at 2x width for silky anti-jitter zoompan
        ss_w, ss_h = tw * 2, th * 2
        for idx, (img_p, m_name) in enumerate(zip(img_files, chosen_motions)):
            cp = tmp_dir / f"clip_{idx:02d}.mp4"
            zp = _zoompan_expr(m_name, frames, tw, th, fps_i)
            vf = (
                f"scale={ss_w}:{ss_h}:force_original_aspect_ratio=increase,"
                f"crop={ss_w}:{ss_h},setsar=1,{zp},format=yuv420p"
            )
            proc = _run_cmd([
                _ffmpeg_bin(), "-y", "-loop", "1", "-t", f"{dur_f:.2f}",
                "-i", str(img_p),
                "-f", "lavfi", "-t", f"{dur_f:.2f}", "-i", "anullsrc=r=48000:cl=stereo",
                "-vf", vf,
                "-shortest", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(cp),
            ], timeout=180)
            if proc.returncode != 0:
                raise RuntimeError(f"Failed animating {img_p.name} ({m_name}): {proc.stderr[-500:]}")
            clip_paths.append(cp)

        if len(clip_paths) == 1:
            shutil.move(str(clip_paths[0]), str(out_fp))
            used_transitions: List[str] = []
        else:
            st_res = stitch_videos(
                inputs=[str(p) for p in clip_paths],
                output_path=str(out_fp),
                transition=transition,
                transition_duration=transition_duration,
                width=tw,
                height=th,
                fps=fps_i,
            )
            if not st_res.get("ok"):
                return st_res
            used_transitions = st_res.get("transitions_used") or []
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    return {
        "ok": True,
        "output_path": str(out_fp),
        "motions_used": chosen_motions,
        "transitions_used": used_transitions,
        "width": tw,
        "height": th,
        "fps": fps_i,
        "output": (
            f"Animated {len(img_files)} image(s) with distinct camera motions {chosen_motions}"
            + (f" and transitions {used_transitions}" if used_transitions else "")
            + f". Saved: [{out_fp.name}](file:///{out_fp.as_posix()})"
        ),
    }


# ---------------------------------------------------------------------------
# Normalized Multi-Clip Stitch & Varied Transitions
# ---------------------------------------------------------------------------
def stitch_videos(
    inputs: Optional[List[str]] = None,
    output_path: str = "",
    transition: str = "none",
    transition_duration: float = 0.5,
    width: int = 0,
    height: int = 0,
    fps: int = 30,
) -> Dict[str, Any]:
    """Safely stitch or xfade-transition clips (normalizes size/fps/yuv420p and silent audio!)."""
    files = [_resolve_path(x, must_exist=True) for x in (inputs or []) if str(x or "").strip()]
    if len(files) < 2:
        return {"ok": False, "error": "Provide at least 2 video files in 'inputs' to stitch."}

    metas = [probe_media(str(f)) for f in files]
    tw = max(256, ((int(width) if width else int(metas[0].get("width") or 1280)) // 2) * 2)
    th = max(256, ((int(height) if height else int(metas[0].get("height") or 720)) // 2) * 2)
    fps_i = max(15, min(60, int(fps or 30)))
    out_fp = _resolve_path(output_path) if output_path else _default_output(files[0], "stitched", ".mp4")
    out_fp.parent.mkdir(parents=True, exist_ok=True)

    cmd: List[str] = [_ffmpeg_bin(), "-y"]
    filter_lines: List[str] = []
    input_idx = 0
    v_labels: List[str] = []
    a_labels: List[str] = []

    for i, (fp, m) in enumerate(zip(files, metas)):
        cmd.extend(["-i", str(fp)])
        vi = input_idx
        input_idx += 1
        filter_lines.append(
            f"[{vi}:v]scale={tw}:{th}:force_original_aspect_ratio=decrease,"
            f"pad={tw}:{th}:(ow-iw)/2:(oh-ih)/2,fps={fps_i},setsar=1,format=yuv420p,settb=AVTB[v{i}]"
        )
        v_labels.append(f"[v{i}]")
        if m.get("has_audio"):
            filter_lines.append(
                f"[{vi}:a]aformat=sample_rates=48000:channel_layouts=stereo,asetpts=PTS-STARTPTS[a{i}]"
            )
        else:
            dur_s = max(0.2, float(m.get("duration") or 1.0))
            cmd.extend(["-f", "lavfi", "-t", f"{dur_s:.3f}", "-i", "anullsrc=r=48000:cl=stereo"])
            ai = input_idx
            input_idx += 1
            filter_lines.append(f"[{ai}:a]aformat=sample_rates=48000:channel_layouts=stereo,asetpts=PTS-STARTPTS[a{i}]")
        a_labels.append(f"[a{i}]")

    trans_req = str(transition or "none").strip().lower()
    use_xfade = trans_req not in ("", "none", "cut")
    transitions_used: List[str] = []

    if not use_xfade:
        interleaved = "".join(f"{vl}{al}" for vl, al in zip(v_labels, a_labels))
        filter_lines.append(f"{interleaved}concat=n={len(files)}:v=1:a=1[outv][outa]")
    else:
        td = max(0.15, min(1.5, float(transition_duration or 0.5)))
        cur_v = v_labels[0]
        cur_a = a_labels[0]
        running_dur = float(metas[0]["duration"] or 1.0)
        for i in range(1, len(files)):
            next_dur = float(metas[i]["duration"] or 1.0)
            eff_td = min(td, running_dur * 0.4, next_dur * 0.4)
            eff_td = max(0.1, eff_td)
            offset = max(0.05, running_dur - eff_td)
            t_name = TRANSITION_CYCLE[(i - 1) % len(TRANSITION_CYCLE)] if trans_req == "auto" else trans_req
            transitions_used.append(t_name)
            nv = f"[vx{i}]"
            na = f"[ax{i}]"
            filter_lines.append(f"{cur_v}{v_labels[i]}xfade=transition={t_name}:duration={eff_td:.3f}:offset={offset:.3f}{nv}")
            filter_lines.append(f"{cur_a}{a_labels[i]}acrossfade=d={eff_td:.3f}:c1=tri:c2=tri{na}")
            cur_v, cur_a = nv, na
            running_dur = running_dur + next_dur - eff_td
        filter_lines.append(f"{cur_v}format=yuv420p[outv]")
        filter_lines.append(f"{cur_a}anull[outa]")

    with tempfile.NamedTemporaryFile("w", suffix=".ffscript", delete=False, encoding="utf-8") as tf:
        tf.write(";\n".join(filter_lines))
        script_p = tf.name
    try:
        cmd.extend([
            "-filter_complex_script", script_p,
            "-map", "[outv]", "-map", "[outa]",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out_fp),
        ])
        proc = _run_cmd(cmd, timeout=360)
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr[-800:])
    finally:
        try:
            os.remove(script_p)
        except OSError:
            pass

    return {
        "ok": True,
        "output_path": str(out_fp),
        "clip_count": len(files),
        "transitions_used": transitions_used,
        "output": f"Stitched {len(files)} clips cleanly -> [{out_fp.name}](file:///{out_fp.as_posix()})",
    }


# ---------------------------------------------------------------------------
# Pure Pillow + FFmpeg Arabic-RTL-Safe Subtitles & Text Overlays
# ---------------------------------------------------------------------------
def _parse_srt(srt_path: Path) -> List[Dict[str, Any]]:
    raw = srt_path.read_text(encoding="utf-8-sig", errors="replace")
    blocks = re.split(r"\r?\n\s*\r?\n", raw.strip())
    cues: List[Dict[str, Any]] = []
    for blk in blocks:
        lines = [ln.strip() for ln in blk.splitlines() if ln.strip()]
        if not lines:
            continue
        ts_idx = next((idx for idx, ln in enumerate(lines) if "-->" in ln), None)
        if ts_idx is None:
            continue
        st_s, en_s = lines[ts_idx].split("-->", 1)
        txt = "\n".join(lines[ts_idx + 1:]).strip()
        if not txt:
            continue
        cues.append({
            "start": _parse_time_to_sec(st_s.strip()),
            "end": _parse_time_to_sec(en_s.strip()),
            "text": txt,
        })
    return cues


def _render_caption_png(
    text: str,
    video_w: int,
    video_h: int,
    out_png: Path,
    position: str = "bottom",
    font_size: int = 0,
) -> None:
    from PIL import Image, ImageDraw

    auto_fs = max(24, min(68, int(round(video_h * 0.052))))
    fs = int(font_size) if font_size and int(font_size) >= 14 else auto_fs
    font = _find_font(fs, bold=True)

    # Wrap long lines safely before Arabic shaping so lines stay balanced
    max_chars = max(18, int((video_w * 0.82) / max(10, fs * 0.56)))
    wrapped_lines: List[str] = []
    for raw_ln in str(text).splitlines():
        raw_ln = raw_ln.strip()
        if not raw_ln:
            continue
        wrapped_lines.extend(textwrap.wrap(raw_ln, width=max_chars) or [raw_ln])
    if not wrapped_lines:
        wrapped_lines = [str(text).strip()]

    shaped_lines = [shape_text_for_pillow(ln) for ln in wrapped_lines]
    dummy = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    ddraw = ImageDraw.Draw(dummy)
    line_sizes: List[Tuple[int, int]] = []
    for sln in shaped_lines:
        bb = ddraw.textbbox((0, 0), sln, font=font)
        line_sizes.append((max(10, bb[2] - bb[0]), max(fs, bb[3] - bb[1])))

    pad_x = int(fs * 0.8)
    pad_y = int(fs * 0.45)
    line_gap = int(fs * 0.25)
    box_w = min(video_w - 40, max(w for w, _ in line_sizes) + pad_x * 2)
    box_h = sum(h for _, h in line_sizes) + line_gap * max(0, len(line_sizes) - 1) + pad_y * 2

    canvas = Image.new("RGBA", (video_w, video_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    pos_low = str(position or "bottom").strip().lower()
    x0 = (video_w - box_w) // 2
    if pos_low == "top":
        y0 = max(24, int(video_h * 0.06))
    elif pos_low == "center":
        y0 = (video_h - box_h) // 2
    elif pos_low == "lower_third":
        y0 = max(24, int(video_h * 0.72) - box_h // 2)
    else:
        y0 = max(24, video_h - box_h - int(video_h * 0.06))

    draw.rounded_rectangle(
        [x0, y0, x0 + box_w, y0 + box_h],
        radius=max(12, int(fs * 0.35)),
        fill=(10, 14, 24, 198),
        outline=(255, 255, 255, 60),
        width=2,
    )
    cy = y0 + pad_y
    for sln, (lw, lh) in zip(shaped_lines, line_sizes):
        lx = (video_w - lw) // 2
        draw.text((lx + 2, cy + 2), sln, font=font, fill=(0, 0, 0, 210))
        draw.text((lx, cy), sln, font=font, fill=(255, 255, 255, 255))
        cy += lh + line_gap

    canvas.save(out_png, "PNG")


def burn_subtitles_or_overlay(
    video_path: str,
    subtitles_path: str = "",
    captions: Optional[List[Dict[str, Any]]] = None,
    text: str = "",
    output_path: str = "",
    position: str = "bottom",
    font_size: int = 0,
    start_sec: float = 0.0,
    end_sec: float = 0.0,
) -> Dict[str, Any]:
    """Burn Arabic RTL / English captions or title cards via Pillow RGBA PNG overlays (100% Windows-safe)."""
    meta = probe_media(video_path)
    src = Path(meta["path"])
    if not meta.get("has_video"):
        return {"ok": False, "error": "Input file has no video stream."}
    vw, vh = int(meta["width"] or 1280), int(meta["height"] or 720)
    dur = float(meta["duration"] or 5.0)

    cues: List[Dict[str, Any]] = []
    if subtitles_path:
        srt_fp = _resolve_path(subtitles_path, must_exist=True)
        cues = _parse_srt(srt_fp)
    elif isinstance(captions, list) and captions:
        for item in captions:
            if isinstance(item, dict) and str(item.get("text") or "").strip():
                cues.append({
                    "start": _parse_time_to_sec(item.get("start", 0)),
                    "end": _parse_time_to_sec(item.get("end", dur)),
                    "text": str(item["text"]).strip(),
                })
    elif str(text or "").strip():
        cues = [{
            "start": max(0.0, float(start_sec or 0.0)),
            "end": float(end_sec) if (end_sec and float(end_sec) > float(start_sec or 0.0)) else dur,
            "text": str(text).strip(),
        }]

    if not cues:
        return {"ok": False, "error": "Provide 'subtitles_path' (.srt), 'captions' list, or 'text'."}

    out_fp = _resolve_path(output_path) if output_path else _default_output(src, "captioned", ".mp4")
    out_fp.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = Path(tempfile.mkdtemp(prefix="taligent_sub_"))
    try:
        # Process in chunks of 20 overlays so filter_complex stays fast & under OS handle limits
        chunk_size = 20
        current_in = src
        for c_idx in range(0, len(cues), chunk_size):
            batch = cues[c_idx:c_idx + chunk_size]
            is_last = (c_idx + chunk_size >= len(cues))
            batch_out = out_fp if is_last else (tmp_dir / f"pass_{c_idx}.mp4")

            cmd = [_ffmpeg_bin(), "-y", "-i", str(current_in)]
            filter_lines: List[str] = []
            prev_lbl = "[0:v]"
            for j, cue in enumerate(batch, 1):
                png_p = tmp_dir / f"cap_{c_idx}_{j}.png"
                _render_caption_png(cue["text"], vw, vh, png_p, position=position, font_size=font_size)
                cmd.extend(["-i", str(png_p)])
                nxt_lbl = "[outv]" if j == len(batch) else f"[v{j}]"
                st_v = max(0.0, float(cue["start"]))
                en_v = max(st_v + 0.05, float(cue["end"]))
                filter_lines.append(f"{prev_lbl}[{j}:v]overlay=0:0:enable='between(t,{st_v:.3f},{en_v:.3f})'{nxt_lbl}")
                prev_lbl = nxt_lbl

            with tempfile.NamedTemporaryFile("w", suffix=".ffscript", delete=False, encoding="utf-8") as tf:
                tf.write(";\n".join(filter_lines))
                script_p = tf.name
            try:
                cmd.extend([
                    "-filter_complex_script", script_p,
                    "-map", "[outv]", "-map", "0:a?",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                    "-c:a", "copy", "-movflags", "+faststart", str(batch_out),
                ])
                proc = _run_cmd(cmd, timeout=300)
                if proc.returncode != 0:
                    raise RuntimeError(proc.stderr[-800:])
            finally:
                try:
                    os.remove(script_p)
                except OSError:
                    pass
            current_in = batch_out
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    return {
        "ok": True,
        "output_path": str(out_fp),
        "cues_burned": len(cues),
        "position": position,
        "output": f"Burned {len(cues)} RTL-safe caption/title overlay(s) via Pillow+FFmpeg -> [{out_fp.name}](file:///{out_fp.as_posix()})",
    }


# ---------------------------------------------------------------------------
# Audio Mixing (Ducking) & Smart Lip-Sync / Duration Alignment
# ---------------------------------------------------------------------------
def mix_audio(
    video_path: str,
    audio_path: str = "",
    bgm_path: str = "",
    output_path: str = "",
    bgm_volume: float = 0.18,
    ducking: bool = True,
) -> Dict[str, Any]:
    """Mix narration voiceover and optional ducked BGM cleanly onto a video."""
    meta = probe_media(video_path)
    src = Path(meta["path"])
    out_fp = _resolve_path(output_path) if output_path else _default_output(src, "mixed", ".mp4")
    out_fp.parent.mkdir(parents=True, exist_ok=True)
    vol = max(0.02, min(1.5, float(bgm_volume or 0.18)))

    has_vo = bool(str(audio_path or "").strip())
    has_bgm = bool(str(bgm_path or "").strip())
    if not has_vo and not has_bgm:
        return {"ok": False, "error": "Provide 'audio_path' (voiceover) and/or 'bgm_path' (music)."}

    cmd = [_ffmpeg_bin(), "-y", "-i", str(src)]
    idx = 1
    vo_idx = None
    bgm_idx = None
    if has_vo:
        cmd.extend(["-i", str(_resolve_path(audio_path, must_exist=True))])
        vo_idx = idx
        idx += 1
    if has_bgm:
        cmd.extend(["-stream_loop", "-1", "-i", str(_resolve_path(bgm_path, must_exist=True))])
        bgm_idx = idx
        idx += 1

    if vo_idx is not None and bgm_idx is not None:
        if ducking:
            fc = (
                f"[{vo_idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,asplit=2[vo_sc][vo_mix];"
                f"[{bgm_idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={vol:.3f}[bgm_raw];"
                f"[bgm_raw][vo_sc]sidechaincompress=threshold=0.04:ratio=6:attack=20:release=250[bgm_duck];"
                f"[vo_mix][bgm_duck]amix=inputs=2:duration=first:dropout_transition=2:normalize=0[outa]"
            )
        else:
            fc = (
                f"[{vo_idx}:a]aformat=sample_rates=48000:channel_layouts=stereo[vo_mix];"
                f"[{bgm_idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={vol:.3f}[bgm_mix];"
                f"[vo_mix][bgm_mix]amix=inputs=2:duration=first:normalize=0[outa]"
            )
    elif vo_idx is not None:
        fc = f"[{vo_idx}:a]aformat=sample_rates=48000:channel_layouts=stereo[outa]"
    else:
        fc = f"[{bgm_idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={vol:.3f}[outa]"

    cmd.extend([
        "-filter_complex", fc,
        "-map", "0:v", "-map", "[outa]",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out_fp),
    ])
    proc = _run_cmd(cmd, timeout=240)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr[-800:])
    return {
        "ok": True,
        "output_path": str(out_fp),
        "output": f"Mixed audio cleanly -> [{out_fp.name}](file:///{out_fp.as_posix()})",
    }


def lipsync_align(
    video_path: str,
    audio_path: str,
    output_path: str = "",
    mode: str = "smart_fit",
) -> Dict[str, Any]:
    """Align video & audio track durations cleanly without distorting voice pitch."""
    v_meta = probe_media(video_path)
    a_meta = probe_media(audio_path)
    v_fp = Path(v_meta["path"])
    a_fp = Path(a_meta["path"])
    v_dur = float(v_meta.get("duration") or 0.0)
    a_dur = float(a_meta.get("duration") or 0.0)
    if v_dur <= 0 or a_dur <= 0:
        return {"ok": False, "error": f"Invalid durations (video={v_dur}s, audio={a_dur}s)."}

    drift_ms = round((v_dur - a_dur) * 1000.0, 1)
    ratio = a_dur / v_dur
    out_fp = _resolve_path(output_path) if output_path else _default_output(v_fp, "synced", ".mp4")
    out_fp.parent.mkdir(parents=True, exist_ok=True)
    m = str(mode or "smart_fit").strip().lower()

    if m == "smart_fit" and 0.82 <= ratio <= 1.18:
        strategy = f"video_tempo_fit (setpts={ratio:.4f}*PTS)"
        cmd = [
            _ffmpeg_bin(), "-y", "-i", str(v_fp), "-i", str(a_fp),
            "-filter_complex", f"[0:v]setpts={ratio:.4f}*PTS,format=yuv420p[outv];[1:a]aformat=sample_rates=48000:channel_layouts=stereo[outa]",
            "-map", "[outv]", "-map", "[outa]",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "192k", "-shortest", str(out_fp),
        ]
    elif a_dur > v_dur:
        pad_d = a_dur - v_dur
        strategy = f"freeze_last_frame_pad (+{pad_d:.2f}s)"
        cmd = [
            _ffmpeg_bin(), "-y", "-i", str(v_fp), "-i", str(a_fp),
            "-filter_complex", f"[0:v]tpad=stop_mode=clone:stop_duration={pad_d:.3f},format=yuv420p[outv];[1:a]aformat=sample_rates=48000:channel_layouts=stereo[outa]",
            "-map", "[outv]", "-map", "[outa]",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "192k", "-shortest", str(out_fp),
        ]
    else:
        strategy = f"trim_video_to_audio ({a_dur:.2f}s)"
        cmd = [
            _ffmpeg_bin(), "-y", "-i", str(v_fp), "-i", str(a_fp),
            "-map", "0:v", "-map", "1:a", "-t", f"{a_dur:.3f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", str(out_fp),
        ]

    proc = _run_cmd(cmd, timeout=240)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr[-800:])
    return {
        "ok": True,
        "output_path": str(out_fp),
        "video_duration": v_dur,
        "audio_duration": a_dur,
        "initial_drift_ms": drift_ms,
        "strategy": strategy,
        "note": "For true facial phoneme re-animation, pass both image/video and audio_path to a ComfyUI lip-sync workflow via comfyui_studio_run(workflow_path=..., audio_path=...).",
        "output": f"Aligned A/V ({strategy}, initial drift={drift_ms}ms) -> [{out_fp.name}](file:///{out_fp.as_posix()})",
    }


def _trim_video(video_path: str, start_sec: float = 0.0, end_sec: float = 0.0, output_path: str = "") -> Dict[str, Any]:
    meta = probe_media(video_path)
    src = Path(meta["path"])
    out_fp = _resolve_path(output_path) if output_path else _default_output(src, "trim", ".mp4")
    out_fp.parent.mkdir(parents=True, exist_ok=True)
    cmd = [_ffmpeg_bin(), "-y", "-ss", f"{max(0.0, float(start_sec)):.3f}", "-i", str(src)]
    if end_sec and float(end_sec) > float(start_sec):
        cmd.extend(["-t", f"{float(end_sec) - float(start_sec):.3f}"])
    cmd.extend(["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", str(out_fp)])
    proc = _run_cmd(cmd, timeout=180)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr[-600:])
    return {"ok": True, "output_path": str(out_fp), "output": f"Trimmed video -> [{out_fp.name}](file:///{out_fp.as_posix()})"}


def _reframe_vertical(video_path: str, output_path: str = "", width: int = 1080, height: int = 1920) -> Dict[str, Any]:
    meta = probe_media(video_path)
    src = Path(meta["path"])
    out_fp = _resolve_path(output_path) if output_path else _default_output(src, "vertical", ".mp4")
    out_fp.parent.mkdir(parents=True, exist_ok=True)
    tw, th = max(360, (int(width or 1080) // 2) * 2), max(640, (int(height or 1920) // 2) * 2)
    fc = (
        f"[0:v]split=2[bg][fg];"
        f"[bg]scale={tw}:{th}:force_original_aspect_ratio=increase,crop={tw}:{th},boxblur=20:10[bgb];"
        f"[fg]scale={tw}:-2:force_original_aspect_ratio=decrease[fgb];"
        f"[bgb][fgb]overlay=(W-w)/2:(H-h)/2,format=yuv420p[outv]"
    )
    proc = _run_cmd([
        _ffmpeg_bin(), "-y", "-i", str(src), "-filter_complex", fc,
        "-map", "[outv]", "-map", "0:a?", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-c:a", "copy", "-movflags", "+faststart", str(out_fp),
    ], timeout=240)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr[-600:])
    return {"ok": True, "output_path": str(out_fp), "output": f"Reframed to {tw}x{th} vertical -> [{out_fp.name}](file:///{out_fp.as_posix()})"}


def _extract_frame(video_path: str, timestamp: str = "00:00:01", output_path: str = "") -> Dict[str, Any]:
    meta = probe_media(video_path)
    src = Path(meta["path"])
    out_fp = _resolve_path(output_path) if output_path else _default_output(src, "frame", ".png")
    out_fp.parent.mkdir(parents=True, exist_ok=True)
    t_s = _parse_time_to_sec(timestamp)
    proc = _run_cmd([_ffmpeg_bin(), "-y", "-ss", f"{t_s:.2f}", "-i", str(src), "-frames:v", "1", str(out_fp)], timeout=30)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr[-400:])
    return {"ok": True, "output_path": str(out_fp), "output": f"Extracted frame at {t_s:.2f}s -> [{out_fp.name}](file:///{out_fp.as_posix()})"}


# ---------------------------------------------------------------------------
# Deep Video Style Analysis & Style Transfer (5-Layer Blueprint)
# ---------------------------------------------------------------------------
def _detect_scene_cuts(src: Path, dur: float, scene_threshold: float = 0.28, max_scenes: int = 10) -> List[Dict[str, float]]:
    """Detect real scene cuts via FFmpeg scdet/scene select filter and build shot segments."""
    thr = max(0.08, min(0.85, float(scene_threshold or 0.28)))
    proc = _run_cmd([
        _ffmpeg_bin(), "-hide_banner", "-i", str(src),
        "-vf", f"select='gt(scene,{thr:.2f})',showinfo",
        "-f", "null", "-",
    ], timeout=120)
    log_txt = (proc.stderr or "") + "\n" + (proc.stdout or "")
    cut_times: List[float] = []
    for m in re.finditer(r"pts_time:\s*([0-9.]+)", log_txt):
        t = round(float(m.group(1)), 3)
        if 0.35 < t < max(0.5, dur - 0.35):
            if not cut_times or (t - cut_times[-1]) >= 0.45:
                cut_times.append(t)

    # Single-take clip (0 cuts): subdivide evenly into 4-6 beats for temporal analysis
    if not cut_times:
        beats = max(2, min(6, int(round(dur / 3.0)) if dur >= 6.0 else 3))
        step = dur / beats
        cut_times = [round(i * step, 3) for i in range(1, beats)]

    bounds = [0.0] + cut_times + [round(dur, 3)]
    shots: List[Dict[str, float]] = []
    for idx in range(len(bounds) - 1):
        st, en = bounds[idx], bounds[idx + 1]
        if en - st < 0.25:
            continue
        shots.append({
            "index": len(shots) + 1,
            "start": round(st, 3),
            "end": round(en, 3),
            "duration": round(en - st, 3),
        })
    if len(shots) > max_scenes:
        # Evenly sample max_scenes shots while keeping first (hook) and last (outro)
        idxs = [int(round(i * (len(shots) - 1) / (max_scenes - 1))) for i in range(max_scenes)]
        shots = [shots[i] for i in sorted(set(idxs))]
    return shots


def _img_to_gray_grid(img) -> List[List[float]]:
    small = img.convert("L").resize((48, 27))
    px = list(small.getdata())
    return [px[r * 48:(r + 1) * 48] for r in range(27)]


def _estimate_camera_motion(img_a, img_b) -> Tuple[str, float]:
    """Estimate dominant camera move & motion magnitude between start and end frame (pure Pillow!)."""
    ga = _img_to_gray_grid(img_a)
    gb = _img_to_gray_grid(img_b)
    h, w = 27, 48
    # Mean absolute diff
    mad = sum(abs(ga[y][x] - gb[y][x]) for y in range(h) for x in range(w)) / (h * w)
    if mad < 2.2:
        return "gentle_drift_orbit", round(mad, 2)

    # Search best (dx, dy) translation shift in [-4, 4] x [-3, 3]
    best_err = float("inf")
    best_dx, best_dy = 0, 0
    for dy in range(-3, 4):
        for dx in range(-4, 5):
            err = 0.0
            cnt = 0
            for y in range(4, h - 4):
                yy = y + dy
                for x in range(5, w - 5):
                    err += abs(ga[y][x] - gb[yy][x + dx])
                    cnt += 1
            score = err / max(1, cnt)
            if score < best_err:
                best_err = score
                best_dx, best_dy = dx, dy

    # Check simple zoom-in/zoom-out tendency via center-vs-crop error
    if abs(best_dx) >= 2 and abs(best_dx) >= abs(best_dy):
        return ("pan_right_to_left" if best_dx > 0 else "pan_left_to_right"), round(mad, 2)
    if abs(best_dy) >= 2:
        return ("tilt_down_establish" if best_dy > 0 else "tilt_up_hero"), round(mad, 2)

    # Compare center crop scaled out vs original to distinguish push-in vs pull-out
    try:
        from PIL import Image
        def _crop_diff(src_im, dst_im, frac: float) -> float:
            cw, ch = int(src_im.width * frac), int(src_im.height * frac)
            x0, y0 = (src_im.width - cw) // 2, (src_im.height - ch) // 2
            cr = src_im.crop((x0, y0, x0 + cw, y0 + ch)).resize((48, 27)).convert("L")
            dg = dst_im.resize((48, 27)).convert("L")
            p1, p2 = list(cr.getdata()), list(dg.getdata())
            return sum(abs(a - b) for a, b in zip(p1, p2)) / len(p1)
        d_in = _crop_diff(img_a, img_b, 0.86)
        d_out = _crop_diff(img_b, img_a, 0.86)
        if d_in + 0.6 < d_out:
            return "push_in_center", round(mad, 2)
        if d_out + 0.6 < d_in:
            return "pull_out_reveal", round(mad, 2)
    except Exception:
        pass
    return "gentle_drift_orbit", round(mad, 2)


def _compute_color_grade(frames: List[Any]) -> Dict[str, Any]:
    """Compute color grading fingerprint & reproducible FFmpeg eq/colorbalance filter."""
    from PIL import ImageStat
    rs, gs, bs, lumas, stds, sats = [], [], [], [], [], []
    for im in frames:
        rgb = im.resize((96, 54)).convert("RGB")
        st = ImageStat.Stat(rgb)
        rs.append(st.mean[0])
        gs.append(st.mean[1])
        bs.append(st.mean[2])
        l_st = ImageStat.Stat(rgb.convert("L"))
        lumas.append(l_st.mean[0])
        stds.append(l_st.stddev[0])
        hsv = rgb.convert("HSV")
        sats.append(ImageStat.Stat(hsv).mean[1])
    mr = sum(rs) / max(1, len(rs))
    mg = sum(gs) / max(1, len(gs))
    mb = sum(bs) / max(1, len(bs))
    ml = sum(lumas) / max(1, len(lumas))
    mstd = sum(stds) / max(1, len(stds))
    msat = sum(sats) / max(1, len(sats))
    warmth = round(mr - mb, 1)

    if warmth > 18 and ml < 115:
        look = "warm_cinematic"
    elif warmth > 15:
        look = "warm_golden"
    elif warmth < -16 and mstd > 52:
        look = "teal_orange_cool"
    elif ml < 88:
        look = "moody_dark"
    elif ml > 165:
        look = "bright_clean"
    else:
        look = "neutral_natural"

    # Derive gentle, safe FFmpeg eq/colorbalance filter parameters
    brightness = max(-0.18, min(0.18, round((ml - 122.0) / 360.0, 3)))
    contrast = max(0.86, min(1.24, round(0.88 + (mstd / 240.0), 3)))
    saturation = max(0.65, min(1.38, round(0.72 + (msat / 210.0), 3)))
    rm = max(-0.12, min(0.12, round(warmth / 320.0, 3)))
    bm = max(-0.12, min(0.12, round(-warmth / 320.0, 3)))
    ff_filter = f"eq=brightness={brightness}:contrast={contrast}:saturation={saturation},colorbalance=rm={rm}:bm={bm}"
    return {
        "look": look,
        "mean_rgb": [round(mr, 1), round(mg, 1), round(mb, 1)],
        "brightness_luma": round(ml, 1),
        "contrast_std": round(mstd, 1),
        "saturation_hsv": round(msat, 1),
        "warmth_r_minus_b": warmth,
        "ffmpeg_filter": ff_filter,
    }


def _measure_volume(src: Path) -> Dict[str, Any]:
    proc = _run_cmd([_ffmpeg_bin(), "-hide_banner", "-i", str(src), "-af", "volumedetect", "-f", "null", "-"], timeout=60)
    txt = (proc.stderr or "") + "\n" + (proc.stdout or "")
    mean_v = re.search(r"mean_volume:\s*([-0-9.]+)\s*dB", txt)
    max_v = re.search(r"max_volume:\s*([-0-9.]+)\s*dB", txt)
    return {
        "mean_volume_db": float(mean_v.group(1)) if mean_v else None,
        "max_volume_db": float(max_v.group(1)) if max_v else None,
    }


def analyze_video_style(
    video_path: str,
    output_dir: str = "",
    scene_threshold: float = 0.28,
    max_scenes: int = 10,
    transcribe_audio: bool = True,
) -> Dict[str, Any]:
    """
    Deep 5-layer video understanding & style extraction:
    1. Scene cut detection & shot pacing rhythm
    2. Real inter-frame camera motion classification per scene
    3. Color grading & lighting fingerprint (+ reproducible FFmpeg filter)
    4. Audio loudness, silence QA & optional Whisper transcript
    5. Temporal Scene Filmstrip PNG (Start | Mid | End per scene) + style_blueprint.json
    """
    from PIL import Image, ImageDraw

    meta = probe_media(video_path)
    src = Path(meta["path"])
    dur = float(meta.get("duration") or 0.0)
    if not meta.get("has_video") or dur <= 0.1:
        return {"ok": False, "error": "Input file has no valid video stream."}

    shots = _detect_scene_cuts(src, dur, scene_threshold=scene_threshold, max_scenes=max(2, min(12, int(max_scenes or 10))))
    durs = [s["duration"] for s in shots]
    avg_d = sum(durs) / max(1, len(durs))
    cpm = round((max(1, len(shots) - 1) / dur) * 60.0, 1) if dur > 0 else 0.0
    if avg_d <= 2.2:
        pacing = "hyper_fast_reels"
    elif avg_d <= 3.6:
        pacing = "fast_social"
    elif avg_d <= 6.0:
        pacing = "balanced_youtube"
    else:
        pacing = "cinematic_documentary"

    tmp_dir = Path(tempfile.mkdtemp(prefix="taligent_style_"))
    all_mid_frames: List[Image.Image] = []
    filmstrip_rows: List[Tuple[Dict[str, Any], List[Tuple[str, Image.Image]]]] = []
    motion_seq: List[str] = []
    try:
        for sh in shots:
            st, en = sh["start"], sh["end"]
            sd = max(0.2, en - st)
            ts_points = [
                ("START", round(st + sd * 0.12, 2)),
                ("MID", round(st + sd * 0.50, 2)),
                ("END", round(max(st, min(dur - 0.05, st + sd * 0.88)), 2)),
            ]
            tri: List[Tuple[str, Image.Image]] = []
            for ti, (lbl, t_sec) in enumerate(ts_points):
                fp = tmp_dir / f"s{sh['index']}_{ti}.png"
                _run_cmd([_ffmpeg_bin(), "-y", "-ss", f"{t_sec:.2f}", "-i", str(src), "-frames:v", "1", "-q:v", "2", str(fp)], timeout=25)
                if fp.exists() and fp.stat().st_size > 0:
                    im = Image.open(fp).convert("RGB")
                    tri.append((f"{lbl} {_fmt_ts(t_sec)}", im))
            if len(tri) >= 2:
                mv, mag = _estimate_camera_motion(tri[0][1], tri[-1][1])
                sh["camera_motion"] = mv
                sh["motion_magnitude"] = mag
                motion_seq.append(mv)
                all_mid_frames.append(tri[min(1, len(tri) - 1)][1])
                if len(filmstrip_rows) < 6:
                    filmstrip_rows.append((sh, tri))
            else:
                sh["camera_motion"] = "gentle_drift_orbit"
                sh["motion_magnitude"] = 0.0

        color_grade = _compute_color_grade(all_mid_frames) if all_mid_frames else {"look": "neutral_natural", "ffmpeg_filter": ""}

        # Build Temporal Scene Filmstrip PNG (rows=scenes, cols=START|MID|END)
        out_base = _resolve_path(output_dir) if output_dir else src.parent
        out_base.mkdir(parents=True, exist_ok=True)
        ts_tag = int(time.time()) % 100000
        filmstrip_p = (out_base / f"{src.stem}_filmstrip_{ts_tag}.png").resolve()
        if filmstrip_rows:
            tw_tile = 320
            th_tile = max(130, min(280, int(round(tw_tile * (meta["height"] / max(1, meta["width"])))))) if meta["width"] > 0 else 180
            row_hdr = 28
            hdr_h = 40
            canvas_w = 3 * tw_tile + 16
            canvas_h = hdr_h + len(filmstrip_rows) * (row_hdr + th_tile + 8)
            canvas = Image.new("RGB", (canvas_w, canvas_h), (11, 15, 25))
            draw = ImageDraw.Draw(canvas)
            hdr_font = _find_font(17, bold=True)
            lbl_font = _find_font(13, bold=True)
            draw.text((12, 10), f"STYLE FILMSTRIP: {src.name} | {pacing} | avg={avg_d:.2f}s | look={color_grade['look']}", fill=(226, 232, 240), font=hdr_font)
            cy = hdr_h
            for sh, tri in filmstrip_rows:
                draw.rectangle([4, cy, canvas_w - 4, cy + row_hdr], fill=(24, 34, 52))
                draw.text((10, cy + 6), f"Scene {sh['index']} ({sh['start']:.1f}s - {sh['end']:.1f}s, {sh['duration']:.1f}s) | Motion: {sh['camera_motion']} (mag={sh['motion_magnitude']})", fill=(125, 211, 252), font=lbl_font)
                cy += row_hdr
                for col_i, (tlbl, tim) in enumerate(tri[:3]):
                    x0 = 4 + col_i * (tw_tile + 4)
                    canvas.paste(tim.resize((tw_tile, th_tile), Image.Resampling.LANCZOS), (x0, cy))
                    draw.rectangle([x0 + 4, cy + 4, x0 + 122, cy + 24], fill=(10, 14, 24))
                    draw.text((x0 + 8, cy + 6), tlbl, fill=(255, 255, 255), font=lbl_font)
                cy += th_tile + 8
            canvas.save(filmstrip_p, "PNG")

        # Audio profile + optional Whisper transcript
        audio_profile: Dict[str, Any] = {"has_audio": bool(meta.get("has_audio"))}
        transcript_text = ""
        speech_engine = ""
        if meta.get("has_audio"):
            sil = detect_silence(str(src), "-35dB", 0.45)
            vol = _measure_volume(src)
            audio_profile.update({
                **vol,
                "silence_count": sil.get("silence_count", 0),
                "total_silence_sec": sil.get("total_silence_sec", 0.0),
                "silence_ratio_pct": sil.get("silence_ratio_pct", 0.0),
            })
            if transcribe_audio:
                try:
                    wav_p = tmp_dir / "stt_clip.wav"
                    _run_cmd([_ffmpeg_bin(), "-y", "-i", str(src), "-t", "120", "-ar", "16000", "-ac", "1", str(wav_p)], timeout=30)
                    if wav_p.exists() and wav_p.stat().st_size > 500:
                        from core.stt_whisper import transcribe_wav_sync
                        transcript_text, speech_engine = transcribe_wav_sync(wav_p.read_bytes(), lang_code="auto")
                except Exception as stt_err:
                    logger.debug(f"Optional Whisper transcript skipped: {stt_err}")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    ar_g = math.gcd(max(1, int(meta["width"])), max(1, int(meta["height"])))
    ar_str = f"{int(meta['width']) // ar_g}:{int(meta['height']) // ar_g}"
    recommended_transitions = ["fade", "dissolve"] if pacing == "cinematic_documentary" else ["smoothleft", "fade", "smoothright", "wipeleft"]
    blueprint: Dict[str, Any] = {
        "source_video": str(src),
        "resolution": {"width": meta["width"], "height": meta["height"]},
        "aspect_ratio": ar_str,
        "fps": meta["fps"] or 30,
        "duration": meta["duration"],
        "pacing": {
            "style": pacing,
            "scene_count": len(shots),
            "avg_shot_duration": round(avg_d, 2),
            "min_shot_duration": round(min(durs), 2),
            "max_shot_duration": round(max(durs), 2),
            "cuts_per_minute": cpm,
        },
        "camera_motion_sequence": motion_seq or list(CAMERA_MOTIONS[:4]),
        "transitions": recommended_transitions,
        "color_grade": color_grade,
        "audio_profile": audio_profile,
        "transcript_excerpt": transcript_text[:1500],
        "speech_engine": speech_engine,
        "scenes": shots,
        "filmstrip_path": str(filmstrip_p),
    }

    bp_path = (out_base / f"{src.stem}_style_blueprint.json").resolve()
    bp_path.write_text(json.dumps(blueprint, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "ok": True,
        "style_blueprint_path": str(bp_path),
        "filmstrip_path": str(filmstrip_p),
        "blueprint": blueprint,
        "output": (
            f"Deep video style analysis complete for `{src.name}` ({meta['width']}x{meta['height']}, {dur:.2f}s):\n"
            f"- Blueprint JSON: [{bp_path.name}](file:///{bp_path.as_posix()})\n"
            f"- Temporal Filmstrip (START | MID | END per scene): [{filmstrip_p.name}](file:///{filmstrip_p.as_posix()}) — call `inspect_image(path='{filmstrip_p.as_posix()}')` to see exact motion, transitions & caption style!\n"
            f"- Pacing: `{pacing}` ({len(shots)} shots, avg={avg_d:.2f}s/shot, {cpm} cuts/min)\n"
            f"- Camera moves detected: {motion_seq}\n"
            f"- Color grade: `{color_grade['look']}` (`{color_grade['ffmpeg_filter']}`)\n"
            f"- Audio: mean={audio_profile.get('mean_volume_db')}dB, silence={audio_profile.get('silence_ratio_pct', 0)}%"
            + (f"\n- Transcript ({speech_engine}): {transcript_text[:280]}" if transcript_text else "")
            + f"\nUse `ffmpeg_studio_tool(action='apply_video_style', style_blueprint_path='{bp_path.as_posix()}', ...)` to transfer this style!"
        ),
    }


def apply_video_style(
    style_blueprint_path: str,
    video_path: str = "",
    inputs: Optional[List[str]] = None,
    audio_path: str = "",
    bgm_path: str = "",
    captions: Optional[List[Dict[str, Any]]] = None,
    subtitles_path: str = "",
    output_path: str = "",
) -> Dict[str, Any]:
    """Apply a learned `style_blueprint.json` (pacing, camera motion sequence, transitions, color grade) to images or video."""
    bp_fp = _resolve_path(style_blueprint_path, must_exist=True)
    bp = json.loads(bp_fp.read_text(encoding="utf-8-sig"))
    res = bp.get("resolution") or {}
    tw = max(256, (int(res.get("width") or 1280) // 2) * 2)
    th = max(256, (int(res.get("height") or 720) // 2) * 2)
    fps_i = max(15, min(60, int(round(float(bp.get("fps") or 30)))))
    avg_shot = float((bp.get("pacing") or {}).get("avg_shot_duration") or 3.2)
    shot_dur = max(1.8, min(7.0, avg_shot))
    motions = bp.get("camera_motion_sequence") or list(CAMERA_MOTIONS[:4])
    transitions = bp.get("transitions") or ["fade"]
    color_filter = str((bp.get("color_grade") or {}).get("ffmpeg_filter") or "").strip()

    tmp_dir = Path(tempfile.mkdtemp(prefix="taligent_apply_"))
    try:
        if inputs and isinstance(inputs, list):
            base_mp4 = tmp_dir / "base_anim.mp4"
            an = animate_images(
                inputs=inputs,
                output_path=str(base_mp4),
                duration_sec=shot_dur,
                width=tw,
                height=th,
                fps=fps_i,
                motions=motions,
                transition=transitions[0] if transitions else "auto",
                transition_duration=0.45,
            )
            if not an.get("ok"):
                return an
            work_src = base_mp4
            out_fp = _resolve_path(output_path) if output_path else _default_output(_resolve_path(inputs[0]), "styled", ".mp4")
        elif video_path:
            work_src = _resolve_path(video_path, must_exist=True)
            out_fp = _resolve_path(output_path) if output_path else _default_output(work_src, "styled", ".mp4")
        else:
            return {"ok": False, "error": "Provide either 'inputs' (list of images) or 'video_path' to apply style."}

        out_fp.parent.mkdir(parents=True, exist_ok=True)
        graded_mp4 = tmp_dir / "graded.mp4"
        vf = f"scale={tw}:{th}:force_original_aspect_ratio=decrease,pad={tw}:{th}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={fps_i}"
        if color_filter:
            vf += f",{color_filter}"
        vf += ",format=yuv420p"
        proc = _run_cmd([
            _ffmpeg_bin(), "-y", "-i", str(work_src),
            "-vf", vf,
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(graded_mp4),
        ], timeout=300)
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr[-800:])
        current = graded_mp4

        if audio_path or bgm_path:
            mixed_mp4 = tmp_dir / "mixed.mp4"
            mx = mix_audio(str(current), audio_path=audio_path, bgm_path=bgm_path, output_path=str(mixed_mp4))
            if mx.get("ok"):
                current = mixed_mp4

        if subtitles_path or captions:
            sub_res = burn_subtitles_or_overlay(
                str(current),
                subtitles_path=subtitles_path,
                captions=captions,
                output_path=str(out_fp),
            )
            if not sub_res.get("ok"):
                return sub_res
        else:
            shutil.move(str(current), str(out_fp))
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    return {
        "ok": True,
        "output_path": str(out_fp),
        "applied_style": {
            "resolution": f"{tw}x{th}",
            "fps": fps_i,
            "shot_duration": round(shot_dur, 2),
            "motions": motions[:6],
            "color_filter": color_filter,
        },
        "output": f"Applied video style blueprint `{bp_fp.name}` ({tw}x{th}, look={bp.get('color_grade', {}).get('look')}, shot_dur={shot_dur:.2f}s) -> [{out_fp.name}](file:///{out_fp.as_posix()})",
    }


def _run_media_studio_sync(action: str = "probe", **kwargs: Any) -> Dict[str, Any]:
    act = str(action or "probe").strip().lower()
    v_path = str(kwargs.get("video_path") or kwargs.get("input_path") or kwargs.get("path") or "").strip()
    if act in ("analyze_video_style", "video_style", "learn_style"):
        if not v_path:
            return {"ok": False, "error": "Missing 'video_path' for analyze_video_style."}
        return analyze_video_style(
            v_path,
            output_dir=str(kwargs.get("output_dir") or ""),
            scene_threshold=float(kwargs.get("scene_threshold") or 0.28),
            max_scenes=int(kwargs.get("max_scenes") or 10),
            transcribe_audio=bool(kwargs.get("transcribe_audio", True)),
        )
    if act in ("apply_video_style", "transfer_style"):
        bp_p = str(kwargs.get("style_blueprint_path") or kwargs.get("blueprint_path") or "").strip()
        if not bp_p:
            return {"ok": False, "error": "Missing 'style_blueprint_path' for apply_video_style."}
        return apply_video_style(
            bp_p,
            video_path=v_path,
            inputs=kwargs.get("inputs"),
            audio_path=str(kwargs.get("audio_path") or ""),
            bgm_path=str(kwargs.get("bgm_path") or ""),
            captions=kwargs.get("captions"),
            subtitles_path=str(kwargs.get("subtitles_path") or ""),
            output_path=str(kwargs.get("output_path") or ""),
        )
    if act == "probe":
        if not v_path:
            return {"ok": False, "error": "Missing 'video_path' for probe."}
        m = probe_media(v_path)
        return {**m, "output": json.dumps(m, ensure_ascii=False, indent=2)}
    if act in ("inspect_video", "inspect", "storyboard", "contact_sheet", "thumbnail_grid"):
        if not v_path:
            return {"ok": False, "error": "Missing 'video_path' for inspect_video."}
        return inspect_video(
            v_path,
            output_dir=str(kwargs.get("output_dir") or ""),
            grid_cols=int(kwargs.get("grid_cols") or 4),
            grid_rows=int(kwargs.get("grid_rows") or 2),
            silence_threshold=str(kwargs.get("silence_threshold") or "-35dB"),
            silence_duration=float(kwargs.get("silence_duration") or 0.45),
        )
    if act in ("detect_silence", "silence_qa", "check_silence"):
        if not v_path:
            return {"ok": False, "error": "Missing 'video_path' for detect_silence."}
        rep = detect_silence(
            v_path,
            silence_threshold=str(kwargs.get("silence_threshold") or "-35dB"),
            silence_duration=float(kwargs.get("silence_duration") or 0.45),
        )
        return {**rep, "output": json.dumps(rep, ensure_ascii=False, indent=2)}
    if act in ("remove_silence", "strip_silence", "jumpcut"):
        if not v_path:
            return {"ok": False, "error": "Missing 'video_path' for remove_silence."}
        return remove_silence(
            v_path,
            output_path=str(kwargs.get("output_path") or ""),
            silence_threshold=str(kwargs.get("silence_threshold") or "-35dB"),
            silence_duration=float(kwargs.get("silence_duration") or 0.5),
            pad_sec=float(kwargs.get("pad_sec") if kwargs.get("pad_sec") is not None else 0.12),
        )
    if act in ("animate_images", "zoompan_broll", "ken_burns", "zoompan", "animate_still"):
        return animate_images(
            inputs=kwargs.get("inputs"),
            image_path=str(kwargs.get("image_path") or v_path),
            output_path=str(kwargs.get("output_path") or ""),
            duration_sec=float(kwargs.get("duration_sec") or 4.0),
            width=int(kwargs.get("width") or 1920),
            height=int(kwargs.get("height") or 1080),
            fps=int(kwargs.get("fps") or 30),
            motion=str(kwargs.get("motion") or "auto"),
            motions=kwargs.get("motions"),
            transition=str(kwargs.get("transition") or "auto"),
            transition_duration=float(kwargs.get("transition_duration") or 0.6),
        )
    if act in ("burn_subtitles", "subtitles", "text_overlay", "kinetic_title", "lower_third"):
        if not v_path:
            return {"ok": False, "error": "Missing 'video_path' for subtitle/text overlay."}
        default_pos = "lower_third" if act in ("kinetic_title", "lower_third") else "bottom"
        return burn_subtitles_or_overlay(
            v_path,
            subtitles_path=str(kwargs.get("subtitles_path") or ""),
            captions=kwargs.get("captions"),
            text=str(kwargs.get("text") or ""),
            output_path=str(kwargs.get("output_path") or ""),
            position=str(kwargs.get("position") or default_pos),
            font_size=int(kwargs.get("font_size") or 0),
            start_sec=float(kwargs.get("start_sec") or 0.0),
            end_sec=float(kwargs.get("end_sec") or 0.0),
        )
    if act in ("stitch", "concat", "transitions"):
        tr = str(kwargs.get("transition") or ("auto" if act == "transitions" else "none"))
        return stitch_videos(
            inputs=kwargs.get("inputs"),
            output_path=str(kwargs.get("output_path") or ""),
            transition=tr,
            transition_duration=float(kwargs.get("transition_duration") or 0.5),
            width=int(kwargs.get("width") or 0),
            height=int(kwargs.get("height") or 0),
            fps=int(kwargs.get("fps") or 30),
        )
    if act in ("mix_audio", "mix"):
        if not v_path:
            return {"ok": False, "error": "Missing 'video_path' for mix_audio."}
        return mix_audio(
            v_path,
            audio_path=str(kwargs.get("audio_path") or ""),
            bgm_path=str(kwargs.get("bgm_path") or ""),
            output_path=str(kwargs.get("output_path") or ""),
            bgm_volume=float(kwargs.get("bgm_volume") if kwargs.get("bgm_volume") is not None else 0.18),
            ducking=bool(kwargs.get("ducking", True)),
        )
    if act in ("lipsync_align", "align_audio", "sync_audio"):
        if not v_path or not kwargs.get("audio_path"):
            return {"ok": False, "error": "Provide both 'video_path' and 'audio_path' for lipsync_align."}
        return lipsync_align(
            v_path,
            audio_path=str(kwargs.get("audio_path") or ""),
            output_path=str(kwargs.get("output_path") or ""),
            mode=str(kwargs.get("mode") or "smart_fit"),
        )
    if act == "trim":
        if not v_path:
            return {"ok": False, "error": "Missing 'video_path' for trim."}
        return _trim_video(
            v_path,
            start_sec=float(kwargs.get("start_sec") or 0.0),
            end_sec=float(kwargs.get("end_sec") or 0.0),
            output_path=str(kwargs.get("output_path") or ""),
        )
    if act == "reframe_vertical":
        if not v_path:
            return {"ok": False, "error": "Missing 'video_path' for reframe_vertical."}
        return _reframe_vertical(
            v_path,
            output_path=str(kwargs.get("output_path") or ""),
            width=int(kwargs.get("width") or 1080),
            height=int(kwargs.get("height") or 1920),
        )
    if act == "extract_frame":
        if not v_path:
            return {"ok": False, "error": "Missing 'video_path' for extract_frame."}
        return _extract_frame(
            v_path,
            timestamp=str(kwargs.get("timestamp") or "00:00:01"),
            output_path=str(kwargs.get("output_path") or ""),
        )
    return {
        "ok": False,
        "error": (
            f"Unknown ffmpeg_studio_tool action '{action}'. Available: probe, inspect_video, detect_silence, "
            "remove_silence, animate_images, zoompan_broll, burn_subtitles, text_overlay, stitch, transitions, "
            "mix_audio, lipsync_align, trim, reframe_vertical, extract_frame, contact_sheet."
        ),
    }


async def run_media_studio(action: str = "probe", **kwargs: Any) -> Dict[str, Any]:
    """Async entrypoint for native ffmpeg_studio_tool."""
    try:
        return await asyncio.to_thread(_run_media_studio_sync, action, **kwargs)
    except Exception as exc:
        return {"ok": False, "error": f"Media Studio error ({action}): {exc}"}


# ---------------------------------------------------------------------------
# Dedicated LTXDesktop Bridge (never falls back to MiniMax)
# ---------------------------------------------------------------------------
def _discover_ltx_desktop() -> List[str]:
    found: List[str] = []
    env_p = os.environ.get("LTX_DESKTOP_PATH", "").strip()
    if env_p and os.path.isfile(env_p):
        found.append(env_p)
    roots = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs",
        Path(os.environ.get("LOCALAPPDATA", "")),
        Path(r"C:\Program Files"),
        Path(r"C:\Program Files (x86)"),
    ]
    exe_names = ("LTX Desktop.exe", "LTXDesktop.exe", "ltx-desktop.exe", "LTX-Desktop.exe")
    for r in roots:
        if not r or not r.exists():
            continue
        try:
            for d in r.iterdir():
                if d.is_dir() and "ltx" in d.name.lower():
                    for en in exe_names:
                        cand = d / en
                        if cand.is_file() and str(cand) not in found:
                            found.append(str(cand))
        except Exception:
            pass
    return found


def _probe_ltx_api(base_url: str = "") -> Dict[str, Any]:
    urls = [base_url.rstrip("/")] if base_url else [
        "http://127.0.0.1:8000",
        "http://127.0.0.1:8001",
        "http://127.0.0.1:8189",
        "http://127.0.0.1:7860",
        "http://127.0.0.1:3030",
    ]
    for u in urls:
        for ep in ("/health", "/api/health", "/openapi.json", "/"):
            try:
                req = urllib.request.Request(f"{u}{ep}", headers={"User-Agent": "TaliGent/1.0"})
                with urllib.request.urlopen(req, timeout=1.5) as resp:
                    if 200 <= resp.status < 400:
                        return {"online": True, "base_url": u, "endpoint": ep, "status": resp.status}
            except Exception:
                continue
    return {"online": False, "base_url": base_url or ""}


def _run_ltx_desktop_sync(
    action: str = "status",
    base_url: str = "",
    endpoint: str = "/health",
    method: str = "GET",
    payload: Optional[Dict[str, Any]] = None,
    executable_path: str = "",
    args: Optional[List[str]] = None,
    **kwargs: Any,
) -> Dict[str, Any]:
    from core.capabilities import capabilities

    act = str(action or "status").strip().lower()
    if act == "status":
        exes = _discover_ltx_desktop()
        if executable_path and os.path.isfile(executable_path) and executable_path not in exes:
            exes.insert(0, executable_path)
        api = _probe_ltx_api(base_url)
        running_procs: List[str] = []
        if sys.platform == "win32":
            try:
                p = _run_cmd(["tasklist", "/FO", "CSV", "/NH"], timeout=10)
                for ln in (p.stdout or "").splitlines():
                    if "ltx" in ln.lower():
                        running_procs.append(ln.strip())
            except Exception:
                pass
        res = {
            "ok": True,
            "installed_executables": exes,
            "running_processes": running_procs,
            "api_probe": api,
            "output": (
                f"LTXDesktop Status:\n"
                f"- Executables found: {exes or '(none found — set LTX_DESKTOP_PATH or pass executable_path)'}\n"
                f"- Running processes: {len(running_procs)}\n"
                f"- Local API online: {api.get('online')} ({api.get('base_url') or 'none'})"
            ),
        }
        return res

    if act == "launch":
        exes = [executable_path] if (executable_path and os.path.isfile(executable_path)) else _discover_ltx_desktop()
        if not exes:
            return {
                "ok": False,
                "error": "LTXDesktop executable not found automatically. Pass `executable_path` or set `LTX_DESKTOP_PATH` env var.",
            }
        cmd = [exes[0]] + ([str(a) for a in args] if isinstance(args, list) else [])
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"ok": True, "executable": exes[0], "output": f"Launched LTXDesktop: {exes[0]}"}

    if act == "api_request":
        if not base_url:
            probe = _probe_ltx_api("")
            if not probe.get("online"):
                return {
                    "ok": False,
                    "error": "No running LTXDesktop local API detected. Pass `base_url` explicitly or launch LTXDesktop first. (Refusing to fall back to ComfyUI MiniMax!)",
                }
            base_url = str(probe["base_url"])
        url = base_url.rstrip("/") + "/" + str(endpoint or "").lstrip("/")
        m_upper = str(method or ("POST" if payload is not None else "GET")).upper()
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        headers = {"User-Agent": "TaliGent/1.0"}
        if data is not None:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers, method=m_upper)
        try:
            with urllib.request.urlopen(req, timeout=180.0) as r:
                txt = r.read().decode("utf-8", errors="replace")
                return {"ok": True, "status": r.status, "url": url, "output": txt[:8000]}
        except urllib.error.HTTPError as he:
            body = he.read().decode("utf-8", errors="replace")
            return {"ok": False, "status": he.code, "error": f"LTXDesktop API HTTP {he.code}: {body[:1000]}"}
        except Exception as exc:
            return {"ok": False, "error": f"LTXDesktop API request failed ({url}): {exc}"}

    if act == "list_workflows":
        ws = Path(capabilities.workspace_root) if getattr(capabilities, "workspace_root", None) else None
        found_wfs: List[Dict[str, Any]] = []
        search_dirs: List[Path] = []
        if ws and ws.exists():
            search_dirs.append(ws)
        for sd in search_dirs:
            for p in sd.rglob("*.json"):
                if "ltx" in p.name.lower() and "node_modules" not in str(p):
                    found_wfs.append({"filename": p.name, "path": str(p.resolve())})
        return {
            "ok": True,
            "workflows": found_wfs,
            "output": (
                "Found LTX workflow JSONs:\n" + "\n".join(f"- {w['filename']}: `{w['path']}`" for w in found_wfs)
                if found_wfs
                else "No *ltx*.json workflows found in the active workspace."
            ),
        }

    return {"ok": False, "error": f"Unknown ltx_desktop_tool action '{action}'. Use status, launch, api_request, or list_workflows."}


async def run_ltx_desktop(action: str = "status", **kwargs: Any) -> Dict[str, Any]:
    """Async entrypoint for ltx_desktop_tool."""
    try:
        return await asyncio.to_thread(_run_ltx_desktop_sync, action, **kwargs)
    except Exception as exc:
        return {"ok": False, "error": f"LTXDesktop tool error ({action}): {exc}"}
