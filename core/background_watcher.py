"""
Dedicated Async Background Watcher Subagent (حارس المهام الطويلة) for TaliGent-NextGen.

Watches long-running GPU/ComfyUI jobs concurrently over BOTH:
  1. Real-time ComfyUI WebSocket (`/ws?clientId=...`) for instant step progress & completion wakeup
  2. Resilient HTTP watchdog (`/history/{pid}`, `/queue`, `/system_stats`) so no completion is ever missed

Never blocks the main asyncio event loop, survives transient WS drops, downloads all generated
media outputs (images/videos/audio) reliably, and emits live UI `watcher_status` updates + a
structured completion signal for the reasoning model.
"""

from __future__ import annotations

import asyncio
import copy
import difflib
import json
import logging
import mimetypes
import os
import random
import re
import shlex
import shutil
import signal
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("WatcherSubagent")

_TEMPLATE_CACHE: Optional[Dict[str, Any]] = None
_MANAGED_COMFY_PROC: Optional[subprocess.Popen] = None
_MANAGED_COMFY_DIR: Optional[Path] = None
_NODE_INFO_CACHE: Dict[Tuple[str, str], Tuple[float, bool]] = {}
_NODE_OPTIONS_CACHE: Dict[Tuple[str, str], Tuple[float, Dict[str, List[str]]]] = {}
_NODE_INFO_CACHE_TTL = 60.0
_KNOWN_INVALID_COMFY_NODES: Dict[str, str] = {
    "LoadCheckpoint": "CheckpointLoaderSimple",
    "PrimitiveNodeGraph": "(invalid UI graph wrapper — export API format from ComfyUI)",
}

ASPECT_MAP = {
    "1:1": "1:1 (Square)",
    "2:3": "2:3 (Portrait Photo)",
    "3:2": "3:2 (Photo)",
    "3:4": "3:4 (Portrait Standard)",
    "4:3": "4:3 (Standard)",
    "9:16": "9:16 (Portrait Widescreen)",
    "16:9": "16:9 (Widescreen)",
    "21:9": "21:9 (Ultrawide)",
}


def _http_json(url: str, data: Optional[Dict[str, Any]] = None, timeout: float = 15.0) -> Dict[str, Any]:
    """Perform a synchronous JSON HTTP GET/POST request (executed off-loop via asyncio.to_thread)."""
    if data is not None:
        req = urllib.request.Request(
            url,
            data=json.dumps(data).encode("utf-8"),
            headers={"Content-Type": "application/json", "User-Agent": "TaliGent/1.0"},
            method="POST",
        )
    else:
        req = urllib.request.Request(url, headers={"User-Agent": "TaliGent/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8", errors="replace")
            return json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as he:
        err_body = ""
        try:
            err_body = he.read().decode("utf-8", errors="replace")
        except Exception:
            pass
        raise RuntimeError(f"HTTP {he.code} {he.reason}: {err_body[:900]}") from he


def _download_bytes(url: str, timeout: float = 60.0) -> bytes:
    """Download binary content from a URL synchronously."""
    req = urllib.request.Request(url, headers={"User-Agent": "TaliGent/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _upload_image(base_url: str, img_path: Path) -> str:
    """Upload a local image to ComfyUI's input directory and return its uploaded filename."""
    boundary = f"----TaliGentBoundary{uuid.uuid4().hex}"
    ctype = mimetypes.guess_type(img_path.name)[0] or "image/png"
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="image"; filename="{img_path.name}"\r\n'
        f"Content-Type: {ctype}\r\n\r\n"
    ).encode("utf-8") + img_path.read_bytes() + f"\r\n--{boundary}--\r\n".encode("utf-8")
    req = urllib.request.Request(
        f"{base_url}/upload/image",
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}", "User-Agent": "TaliGent/1.0"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=25.0) as r:
        res = json.loads(r.read().decode("utf-8", errors="replace"))
        return str(res.get("name") or img_path.name)


def _upload_audio(base_url: str, audio_path: Path) -> str:
    """Upload a local audio file to ComfyUI's input directory (via /upload/image endpoint supported by ComfyUI)."""
    boundary = f"----TaliGentAudio{uuid.uuid4().hex}"
    ctype = mimetypes.guess_type(audio_path.name)[0] or "audio/wav"
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="image"; filename="{audio_path.name}"\r\n'
        f"Content-Type: {ctype}\r\n\r\n"
    ).encode("utf-8") + audio_path.read_bytes() + f"\r\n--{boundary}--\r\n".encode("utf-8")
    req = urllib.request.Request(
        f"{base_url}/upload/image",
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}", "User-Agent": "TaliGent/1.0"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30.0) as r:
        res = json.loads(r.read().decode("utf-8", errors="replace"))
        return str(res.get("name") or audio_path.name)


def _resolve_audio_file(raw_val: str, ws_dir: Optional[Path], out_dir: Path) -> Optional[Path]:
    """Resolve an audio file path across workspace, outputs, extra_roots, or absolute path."""
    from core.capabilities import capabilities
    val = str(raw_val or "").strip()
    if not val:
        return None
    p = Path(val)
    if p.exists() and p.is_file():
        return p
    dirs: List[Path] = [out_dir]
    if ws_dir and ws_dir.exists():
        dirs.extend([ws_dir, ws_dir / "outputs", ws_dir / "audio", ws_dir / "assets", ws_dir / "voice", ws_dir / "input"])
    for er in (getattr(capabilities, "extra_roots_display", None) or getattr(capabilities, "extra_roots", None) or []):
        try:
            ep = Path(er)
            if ep.exists() and ep.is_dir():
                dirs.extend([ep, ep / "outputs", ep / "audio", ep / "input"])
        except Exception:
            pass
    for sd in dirs:
        for cand in (sd / val, sd / p.name):
            if cand.exists() and cand.is_file():
                return cand
    return None


def _has_minimax_nodes(base_url: str) -> bool:
    """Check whether ComfyUI actually has MiniMaxH3 video nodes installed before using built-in template."""
    try:
        obj = _http_json(f"{base_url}/object_info/MiniMaxH3ReferenceToVideo", None, 4.0)
        if isinstance(obj, dict) and "MiniMaxH3ReferenceToVideo" in obj:
            return True
        obj2 = _http_json(f"{base_url}/object_info/MiniMaxH3TextToVideo", None, 4.0)
        return isinstance(obj2, dict) and "MiniMaxH3TextToVideo" in obj2
    except Exception:
        return False


def _pick_workspace_workflow(
    ws_dir: Optional[Path],
    base_url: str,
    mode: str,
    engine_hint: str = "",
) -> Tuple[Optional[Path], List[Dict[str, Any]], bool]:
    """
    Find a valid matching workflow in workspace (preferring explicit engine_hint like 'ltx'/'wan'/'hunyuan').
    Returns (selected_path, valid_candidates, unambiguous_hint_match).
    """
    m_low = str(mode or "").strip().lower()
    want_type = "video" if m_low in ("t2v", "i2v", "r2v", "txt2vid", "img2vid", "image2video", "video") else "image"
    eng = str(engine_hint or "").strip().lower()
    caps = discover_comfyui_capabilities(base_url, ws_dir)
    all_wfs = caps.get("workspace_workflows") or []
    valid_same_mod = [
        w for w in all_wfs
        if w.get("valid") is not False and w.get("output_type") == want_type and w.get("path")
    ]
    if eng:
        matched = []
        for w in valid_same_mod:
            hay = " ".join([
                str(w.get("filename") or ""),
                " ".join(str(x) for x in (w.get("models") or [])),
                str(w.get("modality_summary") or ""),
            ]).lower()
            if eng in hay:
                matched.append(w)
        if matched:
            return Path(matched[0]["path"]), valid_same_mod, True
        return None, valid_same_mod, False

    if want_type == "video" and valid_same_mod:
        non_mm = [w for w in valid_same_mod if "minimax" not in str(w.get("filename") or "").lower()]
        # Prefer explicit I2V vs T2V match when available
        if m_low in ("i2v", "r2v", "img2vid", "image2video"):
            i2v_list = [w for w in non_mm if "i2v" in str(w.get("modality_summary") or "").lower() or "i2v" in str(w.get("filename") or "").lower()]
            if i2v_list:
                return Path(i2v_list[0]["path"]), valid_same_mod, False
        elif m_low in ("t2v", "txt2vid"):
            t2v_list = [w for w in non_mm if "t2v" in str(w.get("modality_summary") or "").lower() or "t2v" in str(w.get("filename") or "").lower()]
            if t2v_list:
                return Path(t2v_list[0]["path"]), valid_same_mod, False
        if non_mm:
            return Path(non_mm[0]["path"]), valid_same_mod, False
    return None, valid_same_mod, False


def _resolve_image_file(raw_val: str, ws_dir: Optional[Path], out_dir: Path) -> Optional[Path]:
    """Resolve an image filename or path across workspace, asset subfolders, outputs/, extra_roots, or bounded walk."""
    from core.capabilities import capabilities

    val = str(raw_val or "").strip()
    extra_dirs: List[Path] = []
    for er in (getattr(capabilities, "extra_roots_display", None) or getattr(capabilities, "extra_roots", None) or []):
        try:
            ep = Path(er)
            if ep.exists() and ep.is_dir():
                extra_dirs.extend([ep, ep / "outputs", ep / "input", ep / "assets", ep / "images"])
        except Exception:
            pass
    ws_subdirs: List[Path] = []
    if ws_dir and ws_dir.exists():
        for rel_sub in (
            "", "outputs", "assets", "images", "images/character", "characters",
            "refs", "input", "dist", "dist/images", "dist/images/character", "dist/assets",
        ):
            ws_subdirs.append(ws_dir / rel_sub if rel_sub else ws_dir)
    raw_dirs: List[Optional[Path]] = [
        *ws_subdirs,
        out_dir,
        *extra_dirs,
    ]
    search_dirs: List[Path] = []
    seen_dirs = set()
    for d in raw_dirs:
        if d and d.exists() and d.is_dir():
            key = os.path.normcase(str(d.resolve()))
            if key not in seen_dirs:
                seen_dirs.add(key)
                search_dirs.append(d)

    if val:
        p = Path(val)
        if p.exists() and p.is_file():
            return p
        for sd in search_dirs:
            for cand in (sd / val, sd / p.name):
                if cand.exists() and cand.is_file():
                    return cand

    exts = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
    candidates: List[Path] = []
    seen_files = set()

    def _add_cand(fp: Path) -> None:
        fk = os.path.normcase(str(fp))
        if fk not in seen_files:
            seen_files.add(fk)
            candidates.append(fp)

    for sd in search_dirs:
        for f in sd.iterdir():
            if f.is_file() and f.suffix.lower() in exts:
                _add_cand(f)

    # Bounded 2-level subdirectory walk under workspace when not found in top asset dirs
    if val and ws_dir and ws_dir.exists():
        target_name_low = Path(val).name.lower()
        walked = 0
        skip_d = {".git", "node_modules", "__pycache__", "venv", ".venv", ".taligent", "dist_release"}
        for cur, dnames, fnames in os.walk(ws_dir):
            rel_p = Path(cur).relative_to(ws_dir)
            dnames[:] = [d for d in dnames if d not in skip_d and not d.startswith(".")]
            if len(rel_p.parts) >= 2:
                dnames[:] = []
            for fn in fnames:
                walked += 1
                if walked > 250:
                    break
                fp = Path(cur) / fn
                if fp.suffix.lower() in exts:
                    if fn.lower() == target_name_low:
                        return fp
                    _add_cand(fp)
            if walked > 250:
                break

    if val and candidates:
        names = [c.name for c in candidates]
        matches = difflib.get_close_matches(Path(val).name, names, n=1, cutoff=0.35)
        if matches:
            return next(c for c in candidates if c.name == matches[0])
    if not val and len(candidates) == 1:
        return candidates[0]
    return None


def _resolve_workflow_file(workflow_path: str, ws_dir: Optional[Path]) -> Optional[Path]:
    """Resolve a ComfyUI workflow JSON path cleanly across workspace and shallow subfolders."""
    val = str(workflow_path or "").strip().strip('"').strip("'")
    if not val:
        return None
    p = Path(val)
    if p.exists() and p.is_file():
        return p
    if ws_dir and ws_dir.exists():
        for cand in (ws_dir / val, ws_dir / f"{val}.json", ws_dir / p.name, ws_dir / f"{p.stem}.json"):
            if cand.exists() and cand.is_file():
                return cand
        target_low = p.name.lower()
        walked = 0
        skip_d = {".git", "node_modules", "__pycache__", "venv", ".venv", ".taligent", "dist_release"}
        for cur, dnames, fnames in os.walk(ws_dir):
            rel_p = Path(cur).relative_to(ws_dir)
            dnames[:] = [d for d in dnames if d not in skip_d and not d.startswith(".")]
            if len(rel_p.parts) >= 2:
                dnames[:] = []
            for fn in fnames:
                walked += 1
                if walked > 200:
                    return None
                if fn.lower() == target_low or fn.lower() == f"{target_low}.json":
                    return Path(cur) / fn
    return None


def is_comfy_api_workflow(data: Any) -> bool:
    """Return True if data looks like a ComfyUI API-format workflow dict."""
    if not isinstance(data, dict) or not data:
        return False
    api_nodes = sum(1 for v in data.values() if isinstance(v, dict) and isinstance(v.get("class_type"), str))
    return api_nodes >= 2


def is_comfy_ui_workflow(data: Any) -> bool:
    """Return True if data looks like a ComfyUI UI-format workflow JSON (needs Export API Format)."""
    return (
        isinstance(data, dict)
        and not is_comfy_api_workflow(data)
        and isinstance(data.get("nodes"), list)
        and isinstance(data.get("links"), list)
    )


def _should_mute_video_audio(prompt: str, kwargs: Dict[str, Any]) -> bool:
    """Only mute ComfyUI video audio when explicitly requested (never auto-mute speech/dialogue)."""
    audio_mode = str(kwargs.get("audio_mode") or "").strip().lower()
    if (
        kwargs.get("silent") is True
        or kwargs.get("mute_audio") is True
        or kwargs.get("allow_dialogue") is False
        or audio_mode in ("mute", "silent", "off", "none")
    ):
        return True
    p_low = str(prompt or "").lower()
    mute_phrases = (
        "no spoken dialogue", "no dialogue", "no voices", "silent ambient",
        "silent video", "without dialogue",
    )
    return any(mp in p_low for mp in mute_phrases)


_NON_PROMPT_LINK_KEYS = frozenset({
    "clip", "model", "vae", "audio_vae", "image", "mask", "pixels",
    "audio", "video", "latent", "latent_image", "samples",
    "frame_rate", "upscale_model", "noise", "sampler", "sigmas", "switch",
})
_POS_LINK_KEYS = ("positive", "positive_prompt")
_NEG_LINK_KEYS = ("negative", "negative_prompt", "neg", "neg_conditioning")


def _trace_prompt_branch(
    wf: Dict[str, Any],
    start_edges: List[Tuple[str, Optional[int]]],
    branch: str,
    max_depth: int = 10,
) -> set[str]:
    """Walk upstream ComfyUI conditioning links without crossing pos/neg branch slots."""
    visited_edges = set()
    reached_nodes: set[str] = set()
    queue: List[Tuple[str, Optional[int], int]] = [
        (str(nid), slot, 0) for nid, slot in start_edges if str(nid) in wf
    ]
    while queue:
        nid, out_slot, depth = queue.pop(0)
        edge_key = (nid, out_slot)
        if edge_key in visited_edges or depth > max_depth:
            continue
        visited_edges.add(edge_key)
        reached_nodes.add(nid)
        node = wf.get(nid)
        if not isinstance(node, dict):
            continue
        inputs = node.get("inputs") or {}
        if not isinstance(inputs, dict):
            continue

        keys_low = {str(k).lower(): k for k in inputs.keys()}
        has_pos_in = any(pk in keys_low for pk in _POS_LINK_KEYS)
        has_neg_in = any(nk in keys_low for nk in _NEG_LINK_KEYS)

        for k, v in inputs.items():
            if not (isinstance(v, list) and len(v) >= 2):
                continue
            k_low = str(k).lower()
            if k_low in _NON_PROMPT_LINK_KEYS:
                continue

            is_pos_key = k_low in _POS_LINK_KEYS
            is_neg_key = k_low in _NEG_LINK_KEYS

            if has_pos_in and has_neg_in:
                # Split node (e.g. LTXVConditioning / Guider): strictly follow only matching branch slot
                if branch == "pos":
                    if out_slot == 1 or not is_pos_key:
                        continue
                else:
                    if out_slot == 0 or not is_neg_key:
                        continue
            else:
                if branch == "pos" and is_neg_key:
                    continue
                if branch == "neg" and is_pos_key:
                    continue

            src_id = str(v[0])
            src_slot = v[1] if isinstance(v[1], int) and not isinstance(v[1], bool) else None
            if src_id in wf and (src_id, src_slot) not in visited_edges:
                queue.append((src_id, src_slot, depth + 1))
    return reached_nodes


def inspect_comfy_workflow(wf: Dict[str, Any]) -> Dict[str, Any]:
    """Introspect any ComfyUI API workflow to find output modality, prompt, image, audio, dimension, duration, seed & denoise nodes."""
    if not isinstance(wf, dict):
        return {
            "node_count": 0,
            "output_type": "unknown",
            "supports_t2v_toggle": False,
            "modality_summary": "UNKNOWN",
            "positive_prompt_nodes": [],
            "negative_prompt_nodes": [],
            "image_nodes": [],
            "audio_input_nodes": [],
            "has_native_audio": False,
            "dimension_nodes": [],
            "duration_nodes": [],
            "seed_nodes": [],
            "denoise_nodes": [],
            "fps": 24.0,
            "detected_model_hints": [],
            "editable_nodes_summary": [],
        }

    prompt_keys = ("prompt", "text", "value", "string", "clip_l", "t5xxl")
    neg_edges: List[Tuple[str, Optional[int]]] = []
    pos_edges: List[Tuple[str, Optional[int]]] = []
    fps_val = 24.0
    model_hints: List[str] = []
    has_native_audio = False
    supports_t2v_toggle = False
    has_video_out = False
    has_image_out = False
    has_audio_out = False

    for nid, node in wf.items():
        if not isinstance(node, dict):
            continue
        ct = str(node.get("class_type") or "")
        ct_low = ct.lower()
        title_low = str((node.get("_meta") or {}).get("title") or "").lower()
        inputs = node.get("inputs") or {}
        if not isinstance(inputs, dict):
            continue

        if ct in ("SaveVideo", "VHS_VideoCombine", "CreateVideo", "SaveAnimatedWEBP", "SaveAnimatedPNG") or any(
            vtok in ct_low for vtok in ("savevideo", "createvideo", "videocombine")
        ):
            has_video_out = True
        elif ct in ("SaveImage", "PreviewImage") or "saveimage" in ct_low:
            has_image_out = True
        elif "saveaudio" in ct_low:
            has_audio_out = True

        if ct == "PrimitiveBoolean" and ("switch to text to video" in title_low or "text to video" in title_low):
            supports_t2v_toggle = True

        if any(tok in ct_low for tok in ("ltxvaudio", "ltxvemptylatentaudio", "minimaxh3audiovae", "audiovaedecode")):
            has_native_audio = True
        elif "ltxvdualcfgguider" in ct_low and "audio_cfg" in {str(k).lower() for k in inputs.keys()}:
            has_native_audio = True

        if "negative" in title_low or title_low.strip() in ("neg", "neg prompt", "negative prompt"):
            neg_edges.append((str(nid), None))

        if ("frame rate" in title_low or title_low.strip() == "fps") and isinstance(inputs.get("value"), (int, float)) and not isinstance(inputs.get("value"), bool) and inputs.get("value") > 0:
            fps_val = float(inputs["value"])

        for k, v in inputs.items():
            k_low = str(k).lower()
            if k_low in _NEG_LINK_KEYS:
                if isinstance(v, list) and len(v) >= 2:
                    slot = v[1] if isinstance(v[1], int) and not isinstance(v[1], bool) else None
                    neg_edges.append((str(v[0]), slot))
                elif isinstance(v, str):
                    neg_edges.append((str(nid), None))
            elif k_low in ("positive", "positive_prompt", "conditioning", "guider"):
                if isinstance(v, list) and len(v) >= 2 and str(nid) not in {e[0] for e in neg_edges}:
                    slot = v[1] if isinstance(v[1], int) and not isinstance(v[1], bool) else None
                    pos_edges.append((str(v[0]), slot))
            elif k_low in ("prompt", "text") and isinstance(v, list) and len(v) >= 2:
                slot = v[1] if isinstance(v[1], int) and not isinstance(v[1], bool) else None
                pos_edges.append((str(v[0]), slot))

            if k_low in ("frame_rate", "fps") and isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0:
                fps_val = float(v)
            if isinstance(v, str) and (
                k_low in ("ckpt_name", "unet_name", "model_name", "lora_name", "clip_name", "vae_name")
                or v.lower().endswith((".safetensors", ".gguf", ".ckpt", ".pt"))
            ):
                bn = Path(v).name
                if bn:
                    if any(tok in bn.lower() for tok in ("audio-vae", "audio_vae", "audiovae")):
                        has_native_audio = True
                    if bn not in model_hints:
                        model_hints.append(bn)

    pos_reachable = _trace_prompt_branch(wf, pos_edges, "pos", max_depth=10)
    neg_ids = _trace_prompt_branch(wf, neg_edges, "neg", max_depth=10) - pos_reachable

    positive_prompt_nodes: List[Dict[str, Any]] = []
    negative_prompt_nodes: List[Dict[str, Any]] = []
    image_nodes: List[Dict[str, Any]] = []
    audio_input_nodes: List[Dict[str, Any]] = []
    video_input_nodes: List[Dict[str, Any]] = []
    dimension_nodes: List[Dict[str, Any]] = []
    duration_nodes: List[Dict[str, Any]] = []
    seed_nodes: List[Dict[str, Any]] = []
    denoise_nodes: List[Dict[str, Any]] = []
    editable_summary: List[Dict[str, Any]] = []

    for nid, node in wf.items():
        if not isinstance(node, dict) or not isinstance(node.get("class_type"), str):
            continue
        nid_s = str(nid)
        ct = str(node.get("class_type") or "")
        ct_low = ct.lower()
        title = str((node.get("_meta") or {}).get("title") or ct)
        title_low = title.lower()
        inputs = node.get("inputs") or {}
        if not isinstance(inputs, dict):
            continue

        # 1. Editable scalar prompt/string detection (skipping system_prompt keys & system prompt nodes)
        is_system_node = ("system_prompt" in title_low or "system prompt" in title_low)
        editable_pkeys = [
            k for k in prompt_keys
            if k in inputs and isinstance(inputs[k], str) and k != "system_prompt"
        ]
        # Exclude pure single-word technical flags or checkpoint filenames stored in 'value'
        if editable_pkeys and not is_system_node:
            val_sample = str(inputs[editable_pkeys[0]])
            looks_like_asset = val_sample.lower().endswith((".safetensors", ".gguf", ".ckpt", ".png", ".jpg", ".mp4"))
            if not looks_like_asset:
                info = {
                    "id": nid_s,
                    "class_type": ct,
                    "title": title,
                    "key": editable_pkeys[0],
                    "preview": val_sample[:140],
                    "in_positive_path": nid_s in pos_reachable,
                }
                if nid_s in neg_ids:
                    negative_prompt_nodes.append(info)
                elif (
                    nid_s in pos_reachable
                    or "cliptextencode" in ct_low
                    or "textencode" in ct_low
                    or "primitivestring" in ct_low
                    or "stringmultiline" in ct_low
                    or "prompt" in title_low
                ):
                    positive_prompt_nodes.append(info)

        # 2. Image input nodes
        if ct in ("LoadImage", "LoadImageMask", "LoadImageFromPath") or "loadimage" in ct_low:
            img_key = "image" if "image" in inputs else ("image_path" if "image_path" in inputs else None)
            if img_key and isinstance(inputs.get(img_key), str):
                image_nodes.append({"id": nid_s, "class_type": ct, "title": title, "key": img_key, "current": str(inputs[img_key])})

        # 2b. Audio input nodes (only when workflow genuinely accepts external audio)
        if ct in ("LoadAudio", "VHS_LoadAudio") or "loadaudio" in ct_low:
            aud_key = next((ak for ak in ("audio", "audio_file", "file") if isinstance(inputs.get(ak), str)), None)
            if aud_key:
                audio_input_nodes.append({"id": nid_s, "class_type": ct, "title": title, "key": aud_key, "current": str(inputs[aud_key])})

        # 2c. Video input nodes (for lip-sync / video-to-video workflows such as LatentSync / MuseTalk / Wav2Lip)
        if ct in ("VHS_LoadVideo", "LoadVideo", "VHS_LoadVideoPath") or "loadvideo" in ct_low:
            vid_key = next((vk for vk in ("video", "file", "video_path") if isinstance(inputs.get(vk), str)), None)
            if vid_key:
                video_input_nodes.append({"id": nid_s, "class_type": ct, "title": title, "key": vid_key, "current": str(inputs[vid_key])})

        # 3. Dimension / Aspect ratio nodes
        has_wh = (
            isinstance(inputs.get("width"), (int, float))
            and not isinstance(inputs.get("width"), bool)
            and isinstance(inputs.get("height"), (int, float))
            and not isinstance(inputs.get("height"), bool)
        )
        has_ar = isinstance(inputs.get("aspect_ratio"), str)
        if has_wh or has_ar:
            dimension_nodes.append({
                "id": nid_s,
                "class_type": ct,
                "title": title,
                "width": inputs.get("width") if has_wh else None,
                "height": inputs.get("height") if has_wh else None,
                "aspect_ratio": inputs.get("aspect_ratio") if has_ar else None,
            })

        # 4. Duration / frame length nodes
        dur_key = None
        if isinstance(inputs.get("duration"), (int, float)) and not isinstance(inputs.get("duration"), bool):
            dur_key = "duration"
        elif isinstance(inputs.get("seconds"), (int, float)) and not isinstance(inputs.get("seconds"), bool):
            dur_key = "seconds"
        elif (
            any(tok in ct_low or tok in title_low for tok in ("ltx", "wan", "hunyuan", "minimax", "video", "latent"))
            and isinstance(inputs.get("length"), (int, float))
            and not isinstance(inputs.get("length"), bool)
        ):
            dur_key = "length"
        elif isinstance(inputs.get("num_frames"), (int, float)) and not isinstance(inputs.get("num_frames"), bool):
            dur_key = "num_frames"
        elif ("duration" in title_low or "seconds" in title_low) and isinstance(inputs.get("value"), (int, float)) and not isinstance(inputs.get("value"), bool):
            dur_key = "value"
        if dur_key:
            duration_nodes.append({
                "id": nid_s,
                "class_type": ct,
                "title": title,
                "key": dur_key,
                "current": inputs.get(dur_key),
                "unit": "seconds" if dur_key in ("duration", "seconds", "value") else "frames",
                "is_ltx": "ltx" in ct_low,
            })

        # 5. Seed nodes
        for sk in ("noise_seed", "seed"):
            if sk in inputs and isinstance(inputs[sk], (int, float)) and not isinstance(inputs[sk], bool):
                seed_nodes.append({"id": nid_s, "class_type": ct, "key": sk, "current": inputs[sk]})
                break

        # 6. Denoise nodes
        if "denoise" in inputs and isinstance(inputs["denoise"], (int, float)) and not isinstance(inputs["denoise"], bool):
            denoise_nodes.append({"id": nid_s, "class_type": ct, "key": "denoise", "current": inputs["denoise"]})

        # Build concise summary of interesting scalar nodes
        scalar_preview = {
            k: (v[:60] + "..." if isinstance(v, str) and len(v) > 60 else v)
            for k, v in inputs.items()
            if isinstance(v, (str, int, float, bool)) and k != "system_prompt"
        }
        if scalar_preview and any(
            nid_s == x["id"]
            for lst in (positive_prompt_nodes, negative_prompt_nodes, image_nodes, dimension_nodes, duration_nodes, seed_nodes, denoise_nodes)
            for x in lst
        ):
            editable_summary.append({"id": nid_s, "class_type": ct, "title": title, "inputs": scalar_preview})

    # Prioritize primary positive prompt nodes: connected & root/primitive/text nodes first
    def _pos_sort_key(item: Dict[str, Any]) -> Tuple[int, int]:
        has_upstream_prompt = any(
            isinstance(v, list) and len(v) >= 2
            for k, v in (wf.get(item["id"], {}).get("inputs") or {}).items()
            if k in ("prompt", "text", "value", "string")
        )
        return (
            0 if item.get("in_positive_path") else 1,
            0 if not has_upstream_prompt else 1,
        )

    positive_prompt_nodes.sort(key=_pos_sort_key)

    if has_video_out:
        output_type = "video"
        if supports_t2v_toggle:
            modality_summary = "VIDEO (I2V / T2V toggle)"
        elif image_nodes:
            modality_summary = "VIDEO (I2V)"
        else:
            modality_summary = "VIDEO (T2V)"
    elif has_image_out:
        output_type = "image"
        modality_summary = "IMAGE (I2I)" if image_nodes else "IMAGE (T2I)"
    elif has_audio_out:
        output_type = "audio"
        modality_summary = "AUDIO"
    else:
        output_type = "unknown"
        modality_summary = "UNKNOWN"

    if has_native_audio:
        modality_summary += " + NATIVE AUDIO"
    elif audio_input_nodes:
        modality_summary += " + AUDIO INPUT"

    return {
        "node_count": sum(1 for v in wf.values() if isinstance(v, dict) and isinstance(v.get("class_type"), str)),
        "output_type": output_type,
        "supports_t2v_toggle": supports_t2v_toggle,
        "modality_summary": modality_summary,
        "detected_model_hints": model_hints[:10],
        "fps": fps_val,
        "has_native_audio": has_native_audio,
        "positive_prompt_nodes": positive_prompt_nodes,
        "negative_prompt_nodes": negative_prompt_nodes,
        "image_nodes": image_nodes,
        "audio_input_nodes": audio_input_nodes,
        "video_input_nodes": video_input_nodes,
        "dimension_nodes": dimension_nodes,
        "duration_nodes": duration_nodes,
        "seed_nodes": seed_nodes,
        "denoise_nodes": denoise_nodes,
        "editable_nodes_summary": editable_summary[:20],
    }


_LOADER_MODEL_KEYS = frozenset({
    "unet_name", "ckpt_name", "clip_name", "clip_name1", "clip_name2",
    "vae_name", "lora_name", "control_net_name", "model_name",
})
_LOADER_NODE_TYPES = frozenset({
    "UNETLoader", "CheckpointLoaderSimple", "CLIPLoader", "DualCLIPLoader",
    "VAELoader", "LoraLoader", "LoraLoaderModelOnly", "ControlNetLoader",
    "UpscaleModelLoader",
})
_GENERIC_MODEL_TOKENS = frozenset({
    "image", "video", "model", "safetensors", "ckpt", "bf16", "fp8", "fp16", "int8", "gguf",
})


def _get_comfy_node_valid_options(base_url: str, class_type: str, timeout: float = 2.5) -> Dict[str, List[str]]:
    """Fetch and cache valid list-typed input options from ComfyUI /object_info/{class_type}."""
    clean_url = str(base_url or "").strip().rstrip("/")
    if not clean_url or not class_type:
        return {}
    now = time.monotonic()
    cache_k = (clean_url, class_type)
    cached = _NODE_OPTIONS_CACHE.get(cache_k)
    if cached and (now - cached[0]) < _NODE_INFO_CACHE_TTL:
        return cached[1]
    opts: Dict[str, List[str]] = {}
    try:
        info = _http_json(f"{clean_url}/object_info/{urllib.parse.quote(class_type, safe='')}", None, timeout)
        node_def = info.get(class_type) if isinstance(info, dict) else None
        inp = (node_def or {}).get("input") if isinstance(node_def, dict) else None
        if isinstance(inp, dict):
            for bucket in ("required", "optional"):
                sec = inp.get(bucket)
                if not isinstance(sec, dict):
                    continue
                for k, spec in sec.items():
                    if isinstance(spec, list) and spec and isinstance(spec[0], list):
                        str_opts = [str(x) for x in spec[0] if isinstance(x, str)]
                        if str_opts:
                            opts[str(k)] = str_opts
        _NODE_OPTIONS_CACHE[cache_k] = (now, opts)
    except Exception:
        pass
    return opts


def auto_heal_workflow_model_inputs(wf: Dict[str, Any], base_url: str) -> List[str]:
    """Repair invalid model loader filenames in a ComfyUI API workflow against live /object_info options."""
    if not isinstance(wf, dict) or not base_url:
        return []
    repairs: List[str] = []
    for nid, node in wf.items():
        if not isinstance(node, dict):
            continue
        ct = str(node.get("class_type") or "").strip()
        if ct not in _LOADER_NODE_TYPES:
            continue
        ins = node.get("inputs")
        if not isinstance(ins, dict):
            continue
        node_opts = None
        for k, v in list(ins.items()):
            if k not in _LOADER_MODEL_KEYS or not isinstance(v, str) or not v.strip():
                continue
            if node_opts is None:
                node_opts = _get_comfy_node_valid_options(base_url, ct)
            valid = node_opts.get(k)
            if not valid or v in valid:
                continue
            raw_toks = {t for t in re.findall(r"[a-z0-9]+", v.lower()) if t and t not in _GENERIC_MODEL_TOKENS}
            best_opt = ""
            best_score = (-1, 0.0)
            for cand in valid:
                cand_toks = {t for t in re.findall(r"[a-z0-9]+", cand.lower()) if t and t not in _GENERIC_MODEL_TOKENS}
                overlap = len(raw_toks & cand_toks)
                ratio = difflib.SequenceMatcher(None, v.lower(), cand.lower()).ratio()
                if (overlap > 0 or ratio >= 0.45) and (overlap, ratio) > best_score:
                    best_score = (overlap, ratio)
                    best_opt = cand
            if best_opt:
                ins[k] = best_opt
                repairs.append(f"{ct} #{nid}.{k}: '{v}' -> '{best_opt}'")
    if repairs:
        logger.info(f"Auto-healed ComfyUI workflow model inputs: {repairs}")
    return repairs


def validate_comfy_workflow(
    wf: Dict[str, Any],
    base_url: Optional[str] = None,
    timeout: float = 2.5,
) -> Dict[str, Any]:
    """Validate a ComfyUI API workflow structurally (dangling links, invalid nodes) and optionally against live /object_info."""
    if not isinstance(wf, dict):
        return {
            "valid": False,
            "missing_node_types": [],
            "dangling_links": [],
            "checked_live": False,
            "summary": "Workflow JSON is not an API dictionary.",
        }

    valid_nodes: List[Tuple[str, Dict[str, Any], str]] = []
    valid_node_ids = set()
    for nid, node in wf.items():
        if isinstance(node, dict) and isinstance(node.get("class_type"), str):
            nid_s = str(nid)
            ct_s = node["class_type"].strip()
            valid_node_ids.add(nid_s)
            valid_nodes.append((nid_s, node, ct_s))

    dangling_links: List[Dict[str, Any]] = []
    missing_node_types: List[Dict[str, Any]] = []
    seen_missing = set()

    # 1. Offline structural checks: dangling links & known hallucinated/UI-wrapper class_types
    for nid_s, node, ct_s in valid_nodes:
        inputs = node.get("inputs") or {}
        if isinstance(inputs, dict):
            for k, v in inputs.items():
                if (
                    isinstance(v, list)
                    and len(v) == 2
                    and isinstance(v[0], (str, int))
                    and isinstance(v[1], int)
                    and not isinstance(v[1], bool)
                ):
                    ref_id = str(v[0])
                    if ref_id not in valid_node_ids:
                        dangling_links.append({
                            "node_id": nid_s,
                            "input_key": str(k),
                            "missing_ref": ref_id,
                        })
        if ct_s in _KNOWN_INVALID_COMFY_NODES:
            key = (nid_s, ct_s)
            if key not in seen_missing:
                seen_missing.add(key)
                missing_node_types.append({
                    "node_id": nid_s,
                    "class_type": ct_s,
                    "suggestion": _KNOWN_INVALID_COMFY_NODES[ct_s],
                })

    # 2. Live /object_info/{class_type} verification when ComfyUI base_url is supplied
    checked_live = False
    clean_url = str(base_url or "").strip().rstrip("/")
    if clean_url and valid_nodes:
        now = time.monotonic()
        unique_cts: List[str] = []
        seen_ct = set()
        for _nid_s, _node, ct_s in valid_nodes:
            if ct_s and ct_s not in seen_ct:
                seen_ct.add(ct_s)
                unique_cts.append(ct_s)

        ct_status: Dict[str, bool] = {}
        live_ok = True
        for ct_s in unique_cts:
            cache_k = (clean_url, ct_s)
            cached = _NODE_INFO_CACHE.get(cache_k)
            if cached and (now - cached[0]) < _NODE_INFO_CACHE_TTL:
                ct_status[ct_s] = cached[1]
                checked_live = True
                continue
            try:
                info_resp = _http_json(
                    f"{clean_url}/object_info/{urllib.parse.quote(ct_s, safe='')}",
                    None,
                    timeout,
                )
                checked_live = True
                exists = isinstance(info_resp, dict) and ct_s in info_resp
                _NODE_INFO_CACHE[cache_k] = (now, exists)
                ct_status[ct_s] = exists
            except RuntimeError as re_err:
                if "HTTP 404" in str(re_err):
                    checked_live = True
                    _NODE_INFO_CACHE[cache_k] = (now, False)
                    ct_status[ct_s] = False
                else:
                    live_ok = False
                    break
            except (urllib.error.URLError, TimeoutError, OSError, ValueError):
                live_ok = False
                break

        if not live_ok and not checked_live:
            ct_status.clear()

        for nid_s, _node, ct_s in valid_nodes:
            if ct_s in ct_status and not ct_status[ct_s]:
                key = (nid_s, ct_s)
                if key not in seen_missing:
                    seen_missing.add(key)
                    item: Dict[str, Any] = {"node_id": nid_s, "class_type": ct_s}
                    if ct_s in _KNOWN_INVALID_COMFY_NODES:
                        item["suggestion"] = _KNOWN_INVALID_COMFY_NODES[ct_s]
                    missing_node_types.append(item)

    parts: List[str] = []
    if missing_node_types:
        fmt_m = []
        for m in missing_node_types[:4]:
            sug = f" (expected e.g. {m['suggestion']})" if m.get("suggestion") else ""
            fmt_m.append(f"node #{m['node_id']} '{m['class_type']}' not found{sug}")
        parts.append("missing_node_type: " + "; ".join(fmt_m))
    if dangling_links:
        fmt_d = [f"node #{d['node_id']}.{d['input_key']} -> missing node #{d['missing_ref']}" for d in dangling_links[:4]]
        parts.append("dangling_links: " + "; ".join(fmt_d))
    if not valid_nodes:
        parts.append("no valid ComfyUI API nodes")

    is_valid = bool(valid_nodes) and not missing_node_types and not dangling_links
    summary = " | ".join(parts) if parts else "Valid ComfyUI API workflow"
    return {
        "valid": is_valid,
        "missing_node_types": missing_node_types,
        "dangling_links": dangling_links,
        "checked_live": checked_live,
        "summary": summary,
    }


def discover_comfyui_capabilities(base_url: str, ws_dir: Optional[Path] = None) -> Dict[str, Any]:
    """Discover live ComfyUI models on this host AND classify all workspace workflow JSONs by modality."""
    model_folders: List[str] = []
    installed_models: Dict[str, List[str]] = {}
    comfy_online = False
    server_error = ""

    clean_url = str(base_url or "http://127.0.0.1:8188").strip().rstrip("/")
    try:
        raw_folders = _http_json(f"{clean_url}/models", None, 4.0)
        if isinstance(raw_folders, list):
            comfy_online = True
            model_folders = [str(f) for f in raw_folders]
            key_folders = (
                "checkpoints", "diffusion_models", "unet", "text_encoders",
                "clip", "vae", "loras", "upscale_models",
            )
            for kf in key_folders:
                if kf in model_folders:
                    try:
                        items = _http_json(f"{clean_url}/models/{urllib.parse.quote(kf)}", None, 4.0)
                        if isinstance(items, list) and items:
                            installed_models[kf] = [str(x) for x in items[:15]]
                    except Exception:
                        pass
    except Exception as exc:
        server_error = str(exc)

    workflows: List[Dict[str, Any]] = []
    skip_dirs = {"node_modules", ".git", "outputs", "dist_release", "build", ".taligent", ".next", "archive"}
    if ws_dir and ws_dir.exists() and ws_dir.is_dir():
        root_str = str(ws_dir.resolve())
        for cur, dirs, files in os.walk(root_str):
            rel = os.path.relpath(cur, root_str)
            depth = 0 if rel == "." else rel.count(os.sep) + 1
            dirs[:] = [d for d in sorted(dirs) if d.lower() not in skip_dirs and not d.startswith(".")]
            if depth > 2:
                dirs[:] = []
                continue
            for fn in sorted(files):
                if not fn.lower().endswith(".json"):
                    continue
                fp = Path(cur) / fn
                try:
                    raw = json.loads(fp.read_text(encoding="utf-8-sig"))
                except Exception:
                    continue
                rel_p = fp.relative_to(ws_dir).as_posix()
                if is_comfy_api_workflow(raw):
                    wi = inspect_comfy_workflow(raw)
                    val = validate_comfy_workflow(raw, base_url=clean_url if comfy_online else None)
                    workflows.append({
                        "filename": rel_p,
                        "format": "API",
                        "output_type": wi["output_type"],
                        "modality_summary": wi["modality_summary"],
                        "has_native_audio": wi["has_native_audio"],
                        "supports_t2v_toggle": wi["supports_t2v_toggle"],
                        "image_node_count": len(wi["image_nodes"]),
                        "positive_prompt_count": len(wi["positive_prompt_nodes"]),
                        "models": wi["detected_model_hints"],
                        "valid": val["valid"],
                        "validation_error": "" if val["valid"] else val["summary"],
                    })
                elif is_comfy_ui_workflow(raw):
                    workflows.append({
                        "filename": rel_p,
                        "format": "UI (needs File -> Export API Format in ComfyUI)",
                        "output_type": "ui_workflow",
                        "modality_summary": "UI FORMAT ONLY",
                    })

    return {
        "comfyui_online": comfy_online,
        "base_url": clean_url,
        "server_error": server_error,
        "model_folders": model_folders,
        "installed_models": installed_models,
        "workspace_workflows": workflows,
    }


async def patch_custom_workflow(
    wf: Dict[str, Any],
    *,
    base_url: str,
    ws_dir: Optional[Path],
    out_dir: Path,
    mode: str = "",
    prompt: str = "",
    negative_prompt: str = "",
    image_paths: Optional[List[str]] = None,
    audio_path: str = "",
    video_path: str = "",
    width: Optional[int] = None,
    height: Optional[int] = None,
    aspect_ratio: str = "",
    duration_sec: Optional[float] = None,
    seed: Optional[int] = None,
    denoise: Optional[float] = None,
    overrides: Optional[Dict[str, Any]] = None,
) -> Tuple[Dict[str, Any], str]:
    """Deep-copy and semantically patch any ComfyUI API workflow JSON, applying overrides last."""
    patched = copy.deepcopy(wf)
    info = inspect_comfy_workflow(patched)
    used_prompt = str(prompt or "").strip()

    # 1. Patch positive prompt node (root/primary non-system positive node)
    if used_prompt and info["positive_prompt_nodes"]:
        root_pos = [
            p for p in info["positive_prompt_nodes"]
            if not any(
                isinstance(v, list)
                for k, v in (patched[p["id"]].get("inputs") or {}).items()
                if k in ("prompt", "text", "value", "string")
            )
        ] or [info["positive_prompt_nodes"][0]]
        for target_p in root_pos[:1]:
            patched[target_p["id"]]["inputs"][target_p["key"]] = used_prompt

    # 2. Patch negative prompt if explicitly supplied
    if str(negative_prompt or "").strip() and info["negative_prompt_nodes"]:
        neg_t = info["negative_prompt_nodes"][0]
        patched[neg_t["id"]]["inputs"][neg_t["key"]] = str(negative_prompt).strip()

    # 3. Upload & patch explicit image_paths into image_nodes in order
    clean_imgs = [str(p).strip() for p in (image_paths or []) if str(p or "").strip()]
    patched_img_ids = set()
    for idx, img_arg in enumerate(clean_imgs):
        if idx >= len(info["image_nodes"]):
            break
        inode = info["image_nodes"][idx]
        rf = _resolve_image_file(img_arg, ws_dir, out_dir)
        if not rf:
            raise FileNotFoundError(f"Reference image not found for custom workflow: '{img_arg}'")
        uploaded = await asyncio.to_thread(_upload_image, base_url, rf)
        patched[inode["id"]]["inputs"][inode["key"]] = uploaded
        patched_img_ids.add(inode["id"])

    # Auto-upload any untouched LoadImage nodes whose current value exists in local workspace/outputs
    resolved_any_local_img = bool(clean_imgs)
    for inode in info["image_nodes"]:
        if inode["id"] in patched_img_ids:
            continue
        cur_img = str(patched[inode["id"]]["inputs"].get(inode["key"]) or "").strip()
        if cur_img and (Path(cur_img).is_absolute() or "/" in cur_img or "\\" in cur_img or ws_dir):
            rf = _resolve_image_file(cur_img, ws_dir, out_dir)
            if rf and rf.exists() and rf.is_file():
                uploaded = await asyncio.to_thread(_upload_image, base_url, rf)
                patched[inode["id"]]["inputs"][inode["key"]] = uploaded
                resolved_any_local_img = True

    # Guard against stale LoadImage defaults from ComfyUI's global input/ when no local image was supplied
    need_t2v_fallback = False
    if info["image_nodes"] and not clean_imgs and not resolved_any_local_img:
        if info.get("supports_t2v_toggle"):
            need_t2v_fallback = True
        else:
            first_in = info["image_nodes"][0]
            raise ValueError(
                f"Custom workflow requires a reference image_path (LoadImage node '{first_in['id']}' default "
                f"'{first_in['current']}' is not in the workspace). Provide an explicit image_path or use a T2I/T2V workflow."
            )

    # 3b. Switch between I2V / T2V boolean toggles when present
    mode_low = str(mode or "").strip().lower()
    for _nid, node in patched.items():
        if not isinstance(node, dict) or node.get("class_type") != "PrimitiveBoolean":
            continue
        t_low = str((node.get("_meta") or {}).get("title") or "").lower()
        if "switch to text to video" in t_low or "text to video" in t_low:
            ins = node.get("inputs")
            if isinstance(ins, dict) and isinstance(ins.get("value"), bool):
                if clean_imgs:
                    ins["value"] = False
                elif mode_low == "t2v" or need_t2v_fallback:
                    ins["value"] = True

    # 3c. Upload & patch external audio_path into audio input nodes (for lip-sync / audio-driven workflows)
    if str(audio_path or "").strip() and info.get("audio_input_nodes"):
        af = _resolve_audio_file(audio_path, ws_dir, out_dir)
        if not af:
            raise FileNotFoundError(f"Audio file not found for custom workflow: '{audio_path}'")
        uploaded_aud = await asyncio.to_thread(_upload_audio, base_url, af)
        anode = info["audio_input_nodes"][0]
        patched[anode["id"]]["inputs"][anode["key"]] = uploaded_aud

    # 3d. Upload & patch external video_path into video input nodes (for video-to-video lip-sync)
    if str(video_path or "").strip() and info.get("video_input_nodes"):
        vf = _resolve_audio_file(video_path, ws_dir, out_dir)
        if not vf:
            raise FileNotFoundError(f"Video file not found for custom workflow: '{video_path}'")
        uploaded_vid = await asyncio.to_thread(_upload_audio, base_url, vf)
        vnode = info["video_input_nodes"][0]
        patched[vnode["id"]]["inputs"][vnode["key"]] = uploaded_vid

    # 4. Patch dimensions / aspect ratio if explicitly requested
    is_ltx_wf = any("ltx" in str(n.get("class_type") or "").lower() for n in patched.values() if isinstance(n, dict))
    ar_clean = str(aspect_ratio or "").split()[0].strip() if aspect_ratio else ""
    ar_dims = {"1:1": (1024, 1024), "16:9": (1344, 768), "9:16": (768, 1344), "4:3": (1152, 896), "3:4": (896, 1152)}
    target_w, target_h = (int(width), int(height)) if (width and height) else ar_dims.get(ar_clean, (None, None))
    if is_ltx_wf and target_w and target_h:
        target_w = max(256, int(round(target_w / 32.0)) * 32)
        target_h = max(256, int(round(target_h / 32.0)) * 32)
    if (target_w and target_h) or ar_clean:
        for dnode in info["dimension_nodes"]:
            d_in = patched[dnode["id"]]["inputs"]
            if dnode.get("aspect_ratio") is not None and ar_clean:
                cur_ar = str(dnode.get("aspect_ratio") or "")
                if not cur_ar.lower().startswith(ar_clean.lower()):
                    d_in["aspect_ratio"] = ASPECT_MAP.get(ar_clean, cur_ar)
            if dnode.get("width") is not None and dnode.get("height") is not None and target_w and target_h:
                d_in["width"] = int(target_w)
                d_in["height"] = int(target_h)

    # 5. Patch duration / frames ONLY if duration_sec explicitly provided
    if duration_sec is not None:
        dur_f = max(1.0, float(duration_sec))
        fps_v = float(info.get("fps") or 24.0)
        for dnode in info["duration_nodes"]:
            k = dnode["key"]
            if k in ("duration", "seconds", "value"):
                patched[dnode["id"]]["inputs"][k] = dur_f if isinstance(dnode["current"], float) else int(round(dur_f))
            elif k in ("length", "num_frames"):
                raw_frames = dur_f * fps_v
                if dnode.get("is_ltx"):
                    # LTX latents require frame count of form 8k + 1
                    frames = max(9, int(round(raw_frames / 8.0)) * 8 + 1)
                else:
                    frames = max(5, int(round(raw_frames)))
                patched[dnode["id"]]["inputs"][k] = frames

    # 6. Patch denoise if explicitly provided
    if denoise is not None:
        for dn in info["denoise_nodes"]:
            patched[dn["id"]]["inputs"][dn["key"]] = float(denoise)

    # 7. Patch seeds (explicit or randomized)
    base_seed = int(seed) if seed is not None else random.randint(1, 2_000_000_000)
    for idx, sn in enumerate(info["seed_nodes"]):
        patched[sn["id"]]["inputs"][sn["key"]] = base_seed + idx

    # 8. Explicit node overrides win over automatic semantic patches
    if isinstance(overrides, dict):
        for nid, patch_obj in overrides.items():
            nid_s = str(nid)
            if nid_s in patched and isinstance(patched[nid_s], dict) and isinstance(patch_obj, dict):
                ins = patched[nid_s].setdefault("inputs", {})
                if "inputs" in patch_obj and isinstance(patch_obj["inputs"], dict):
                    ins.update(patch_obj["inputs"])
                else:
                    ins.update(patch_obj)

    if not used_prompt and info["positive_prompt_nodes"]:
        p0 = info["positive_prompt_nodes"][0]
        used_prompt = str(patched[p0["id"]]["inputs"].get(p0["key"]) or "").strip()

    return patched, used_prompt


def _load_workflow_templates() -> Dict[str, Any]:
    """Load ComfyUI API workflow templates from BrainDB skills_catalog (cached in memory)."""
    global _TEMPLATE_CACHE
    if _TEMPLATE_CACHE is not None:
        return _TEMPLATE_CACHE

    from core.brain_db import brain_db

    with sqlite3.connect(brain_db.db_path) as conn:
        rows = conn.execute(
            "SELECT name, python_code FROM skills_catalog WHERE name IN ('comfyui_studio_run', 'prepare_comfyui_workflow') ORDER BY id"
        ).fetchall()
    for _name, code in rows:
        marker = "WORKFLOW_TEMPLATES ="
        if code and marker in code:
            ns: Dict[str, Any] = {}
            head = code.split("\nASPECT_MAP", 1)[0]
            try:
                exec(compile(head, "<watcher_tpl>", "exec"), ns)
                if isinstance(ns.get("WORKFLOW_TEMPLATES"), dict):
                    _TEMPLATE_CACHE = ns["WORKFLOW_TEMPLATES"]
                    return _TEMPLATE_CACHE
            except Exception as ex:
                logger.debug(f"Template exec fallback ({_name}): {ex}")

    dr = Path(__file__).resolve().parent.parent / "DesktopResults"
    if (dr / "text2image_api.json").exists():
        t2i_wf = json.loads((dr / "text2image_api.json").read_text(encoding="utf-8"))
        i2i_wf = json.loads((dr / "image2image_api.json").read_text(encoding="utf-8"))
        t2v_wf = json.loads((dr / "video_minimax_h3_t2v_api.json").read_text(encoding="utf-8"))
        i2v_wf = json.loads((dr / "video_minimax_h3_r2v_api.json").read_text(encoding="utf-8"))
        cs_wf = json.loads(json.dumps(i2v_wf))
        for rm in ("92", "130", "121", "131", "132", "139", "148"):
            cs_wf.pop(rm, None)
        cs_wf["136"]["inputs"]["length"] = 5
        cs_wf["136"]["inputs"].pop("ref_images.ref_image_1", None)
        cs_wf["136"]["inputs"].pop("ref_images.ref_image_2", None)
        cs_wf["89"] = {"inputs": {"image": ["122", 0], "batch_index": 0, "length": 1}, "class_type": "ImageFromBatch"}
        cs_wf["90"] = {"inputs": {"filename_prefix": "TaliGent_CharSheet", "images": ["89", 0]}, "class_type": "SaveImage"}
        es_wf = json.loads(json.dumps(cs_wf))
        es_wf["90"]["inputs"]["filename_prefix"] = "TaliGent_Expressions"
        ls_wf = json.loads(json.dumps(cs_wf))
        ls_wf["90"]["inputs"]["filename_prefix"] = "TaliGent_LocationSheet"
        _TEMPLATE_CACHE = {
            "t2i": t2i_wf, "i2i": i2i_wf,
            "character_sheet": cs_wf, "expression_sheet": es_wf, "location_sheet": ls_wf,
            "t2v": t2v_wf, "i2v": i2v_wf,
        }
        return _TEMPLATE_CACHE

    raise RuntimeError("Could not load ComfyUI workflow templates from BrainDB or DesktopResults.")


def _extract_media_items(entry: Dict[str, Any]) -> List[Tuple[str, Dict[str, Any]]]:
    """Extract every downloadable media item across all ComfyUI node outputs (SaveImage, SaveVideo, VHS, etc.)."""
    found: List[Tuple[str, Dict[str, Any]]] = []
    seen = set()
    outputs = entry.get("outputs") or {}
    if not isinstance(outputs, dict):
        return found
    for _nid, nout in outputs.items():
        if not isinstance(nout, dict):
            continue
        for key, val in nout.items():
            if not isinstance(val, list):
                continue
            for item in val:
                if isinstance(item, dict) and item.get("filename"):
                    ident = (item.get("filename"), item.get("subfolder", ""), item.get("type", "output"))
                    if ident not in seen:
                        seen.add(ident)
                        found.append((str(key), item))
    return found


def _safe_interrupt_post(url: str) -> None:
    try:
        _http_json(url, {}, 3.0)
    except Exception:
        pass


def _format_elapsed(seconds: float, lang: str = "en") -> str:
    mins = int(seconds // 60)
    secs = int(seconds % 60)
    if str(lang or "en").strip().lower().startswith("ar"):
        return f"{mins}د {secs}ث" if mins > 0 else f"{secs}ث"
    return f"{mins}m {secs}s" if mins > 0 else f"{secs}s"


class ComfyUIWatcherSubagent:
    """Dedicated async watcher subagent that guards a queued ComfyUI job until completion or cancel."""

    def __init__(
        self,
        base_url: str,
        prompt_id: str,
        client_id: str,
        mode: str,
        out_dir: Path,
        used_prompt: str,
        seed: int,
        bus_manager: Any = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.prompt_id = prompt_id
        self.client_id = client_id
        self.mode = mode
        self.out_dir = out_dir
        self.used_prompt = used_prompt
        self.seed = seed
        self.bus_manager = bus_manager
        self.progress_pct: Optional[int] = None
        self.step_info: str = ""
        self.ws_error: Optional[str] = None
        self.start_ts = time.monotonic()

    async def _emit(
        self,
        active: bool,
        status_text: str,
        progress_pct: Optional[int] = None,
        step_info: str = "",
        elapsed_sec: int = 0,
    ) -> None:
        bm = self.bus_manager
        if not bm or not hasattr(bm, "broadcast_raw"):
            return
        try:
            await bm.broadcast_raw({
                "type": "watcher_status",
                "active": active,
                "mode": self.mode,
                "prompt_id": self.prompt_id,
                "status_text": status_text,
                "progress_pct": progress_pct,
                "step_info": step_info,
                "elapsed_sec": elapsed_sec,
            })
            if active:
                await bm.broadcast_raw({
                    "type": "comfy_progress",
                    "mode": self.mode,
                    "elapsed_sec": elapsed_sec,
                    "status_text": status_text,
                })
        except Exception as ex:
            logger.debug(f"Watcher emit failed: {ex}")

    async def _ws_listener(self, done_event: asyncio.Event) -> None:
        """Listen to ComfyUI's real-time WebSocket stream for step percentages and instant completion."""
        import websockets

        ws_url = self.base_url.replace("https://", "wss://").replace("http://", "ws://") + f"/ws?clientId={urllib.parse.quote(self.client_id)}"
        active_prompt_id: Optional[str] = None
        last_pct_sent = -1
        last_step_emit_ts = 0.0

        while not done_event.is_set():
            try:
                async with websockets.connect(ws_url, open_timeout=8, ping_interval=20, ping_timeout=60) as ws:
                    async for raw in ws:
                        if done_event.is_set():
                            break
                        if not isinstance(raw, str):
                            continue
                        try:
                            msg = json.loads(raw)
                        except Exception:
                            continue
                        mtype = msg.get("type")
                        mdata = msg.get("data") or {}
                        mpid = mdata.get("prompt_id")

                        if mtype == "execution_start" and mpid:
                            active_prompt_id = mpid
                        elif mtype == "executing":
                            if mpid:
                                active_prompt_id = mpid
                            if mdata.get("node") is None and (mpid == self.prompt_id or active_prompt_id == self.prompt_id):
                                done_event.set()
                                break
                        elif mtype in ("execution_success", "executed") and (mpid == self.prompt_id or not mpid and active_prompt_id == self.prompt_id):
                            if mtype == "execution_success" or mpid == self.prompt_id:
                                done_event.set()
                                break
                        elif mtype == "execution_error" and mpid == self.prompt_id:
                            self.ws_error = json.dumps(mdata, ensure_ascii=False)[:1500]
                            done_event.set()
                            break
                        elif mtype == "progress":
                            val = mdata.get("value")
                            mx = mdata.get("max")
                            is_ours = (mpid == self.prompt_id) or (mpid is None and (active_prompt_id is None or active_prompt_id == self.prompt_id))
                            if is_ours and isinstance(val, (int, float)) and isinstance(mx, (int, float)) and mx > 0:
                                from core.capabilities import capabilities as _caps_ws
                                from core.strings import t_msg as _t_ws
                                ws_lang = getattr(_caps_ws, "ui_language", "en") or "en"
                                pct = max(0, min(100, int(round((val / mx) * 100))))
                                self.progress_pct = pct
                                self.step_info = _t_ws("watcher_step_label", ws_lang, val=int(val), mx=int(mx), pct=pct)
                                now = time.monotonic()
                                if pct != last_pct_sent and (now - last_step_emit_ts >= 3.0 or pct in (0, 50, 100)):
                                    last_pct_sent = pct
                                    last_step_emit_ts = now
                                    elapsed = now - self.start_ts
                                    await self._emit(
                                        active=True,
                                        status_text=_t_ws(
                                            "watcher_comfy_running",
                                            ws_lang,
                                            elapsed=_format_elapsed(elapsed, ws_lang),
                                            step=self.step_info,
                                        ),
                                        progress_pct=pct,
                                        step_info=self.step_info,
                                        elapsed_sec=int(elapsed),
                                    )
            except asyncio.CancelledError:
                break
            except Exception as ex:
                logger.debug(f"ComfyUI WS listener retry in 4s: {ex}")
                await asyncio.sleep(4.0)

    def _collect_outputs_sync(self, entry: Dict[str, Any]) -> Tuple[List[str], List[str]]:
        """Download or copy all outputs from a completed ComfyUI history entry into self.out_dir."""
        from core.integrations import integrations_manager

        media_items = _extract_media_items(entry)
        saved_links: List[str] = []
        saved_paths: List[str] = []
        comfy_default_out = integrations_manager.get_comfyui_output_dir()

        for mkey, item in media_items:
            fn = str(item.get("filename") or "").strip()
            if not fn:
                continue
            sub = str(item.get("subfolder") or "")
            itype = str(item.get("type") or "output")
            q = urllib.parse.urlencode({"filename": fn, "subfolder": sub, "type": itype})
            vurl = f"{self.base_url}/view?{q}"
            lfile = self.out_dir / f"{self.prompt_id[:8]}_{Path(fn).name}"

            downloaded = False
            try:
                raw_bytes = _download_bytes(vurl, timeout=60.0)
                if raw_bytes:
                    lfile.write_bytes(raw_bytes)
                    downloaded = True
            except Exception as dl_err:
                logger.warning(f"ComfyUI /view download warning for {fn}: {dl_err}")

            if not downloaded and comfy_default_out.exists():
                cand = comfy_default_out / sub / Path(fn).name if sub else comfy_default_out / Path(fn).name
                if cand.exists() and cand.is_file():
                    shutil.copy2(cand, lfile)
                    downloaded = True

            if not downloaded:
                continue

            ap = lfile.resolve().as_posix()
            saved_paths.append(str(lfile.resolve()))
            ext = lfile.suffix.lower()
            if ext in (".png", ".jpg", ".jpeg", ".webp") or (mkey == "images" and ext not in (".mp4", ".webm", ".mov", ".gif")):
                saved_links.append(f"![{lfile.name}]({vurl})\n  [{lfile.name}](file:///{ap})")
            elif mkey in ("videos", "gifs") or ext in (".mp4", ".webm", ".mov", ".m4v", ".mkv", ".gif"):
                saved_links.append(f"![video:{lfile.name}]({vurl})\n  [{lfile.name}](file:///{ap})")
            else:
                saved_links.append(f"[{lfile.name}](file:///{ap})")
        return saved_links, saved_paths

    async def watch(self, timeout_sec: int = 0) -> Dict[str, Any]:
        """Monitor ComfyUI until completion, error, or user cancellation without blocking asyncio."""
        import core.bus as _cb
        from core.capabilities import capabilities
        from core.strings import t_msg

        def _lang() -> str:
            return getattr(capabilities, "ui_language", "en") or "en"

        async def _sleep_or_event(ev: asyncio.Event, max_sec: float = 2.5) -> bool:
            """Responsive wait: wakes within 0.25s on done_event, cancel, or live steering."""
            deadline = time.monotonic() + max_sec
            while time.monotonic() < deadline:
                if ev.is_set():
                    return True
                if getattr(_cb, "comfy_cancel_requested", False) or getattr(_cb, "comfy_steer_requested", False):
                    return False
                rem = min(0.25, max(0.05, deadline - time.monotonic()))
                await asyncio.sleep(rem)
            return ev.is_set()

        done_event = asyncio.Event()
        ws_task = asyncio.create_task(self._ws_listener(done_event))
        last_notify_ts = self.start_ts
        initial_notified = False
        missing_since: Optional[float] = None
        conn_errs = 0
        _cb.comfy_watcher_active = True

        await self._emit(
            active=True,
            status_text=t_msg("watcher_started", _lang()),
            progress_pct=0,
            step_info="",
            elapsed_sec=0,
        )

        try:
            while True:
                if getattr(_cb, "comfy_cancel_requested", False):
                    threading.Thread(
                        target=lambda u=f"{self.base_url}/interrupt": _safe_interrupt_post(u),
                        daemon=True,
                    ).start()
                    stop_msg = t_msg("watcher_stopped_user", _lang())
                    await self._emit(False, stop_msg)
                    return {"ok": False, "cancelled": True, "error": stop_msg}

                if getattr(_cb, "comfy_steer_requested", False):
                    steer_txt = str(getattr(_cb, "comfy_steer_message", "") or "").strip()
                    _cb.comfy_steer_requested = False
                    threading.Thread(
                        target=lambda u=f"{self.base_url}/interrupt": _safe_interrupt_post(u),
                        daemon=True,
                    ).start()
                    steer_status = t_msg("watcher_steered_user", _lang())
                    await self._emit(False, steer_status)
                    return {
                        "ok": False,
                        "steered": True,
                        "error": (
                            f"[LIVE USER STEERING INTERRUPT]: ComfyUI generation (prompt_id={self.prompt_id}) was immediately interrupted "
                            f"because the user redirected the task: \"{steer_txt}\". "
                            f"Abandon the previous generation parameters and obey the user's new directive immediately."
                        ),
                    }

                if timeout_sec and int(timeout_sec) > 0 and (time.monotonic() - self.start_ts) > int(timeout_sec):
                    try:
                        await asyncio.to_thread(_http_json, f"{self.base_url}/interrupt", {}, 5.0)
                    except Exception:
                        pass
                    await self._emit(False, t_msg("watcher_timeout", _lang(), timeout=timeout_sec))
                    return {"ok": False, "error": f"Timed out waiting for ComfyUI prompt_id={self.prompt_id} (interrupted queue)"}

                if self.ws_error:
                    err_txt = self.ws_error
                    await self._emit(False, t_msg("watcher_exec_failed", _lang(), err=err_txt[:160]))
                    return {"ok": False, "error": f"ComfyUI execution failed: {err_txt}"}

                try:
                    hist = await asyncio.to_thread(
                        _http_json, f"{self.base_url}/history/{urllib.parse.quote(self.prompt_id)}", None, 10.0
                    )
                    conn_errs = 0
                except Exception as exc:
                    conn_errs += 1
                    if conn_errs >= 15:
                        await self._emit(False, t_msg("watcher_conn_lost", _lang(), err=exc))
                        return {"ok": False, "error": f"Lost connection to ComfyUI at {self.base_url}: {exc}"}
                    await _sleep_or_event(done_event, max_sec=2.5)
                    continue

                if self.prompt_id in hist:
                    entry = hist[self.prompt_id]
                    st = entry.get("status", {})
                    if st.get("status_str") == "error":
                        err_json = json.dumps(st, ensure_ascii=False)
                        await self._emit(False, t_msg("watcher_failed_generic", _lang()))
                        return {"ok": False, "error": f"ComfyUI execution failed: {err_json}"}

                    saved_links, saved_paths = await asyncio.to_thread(self._collect_outputs_sync, entry)
                    elapsed_total = time.monotonic() - self.start_ts
                    ui_lang = _lang()
                    elapsed_str = _format_elapsed(elapsed_total, ui_lang)
                    await self._emit(
                        active=False,
                        status_text=t_msg("watcher_completed", ui_lang, elapsed=elapsed_str),
                        progress_pct=100,
                        step_info=self.step_info,
                        elapsed_sec=int(elapsed_total),
                    )

                    if not saved_paths:
                        return {"ok": True, "output": f"ComfyUI completed (prompt_id={self.prompt_id}) with no downloadable media outputs."}

                    prompt_block = f"[USED_PROMPT]{self.used_prompt}[/USED_PROMPT]\n" if self.used_prompt else ""
                    signal_line = (
                        f"\n[WATCHER SUBAGENT SIGNAL: ComfyUI job COMPLETED in {elapsed_str}. "
                        f"Present the media above (preserving [USED_PROMPT]...[/USED_PROMPT]) and proceed/finish with done=true.]"
                    )
                    return {
                        "ok": True,
                        "mode": self.mode,
                        "seed": self.seed,
                        "used_prompt": self.used_prompt,
                        "files": saved_paths,
                        "output": (
                            t_msg("watcher_output_header", ui_lang, mode=self.mode, seed=self.seed, elapsed=elapsed_str) + "\n"
                            + prompt_block
                            + "\n".join(f"- {lnk} (`{pth}`)" for lnk, pth in zip(saved_links, saved_paths))
                            + signal_line
                        ),
                    }

                # Check live queue if history isn't ready yet
                ui_lang = _lang()
                state_desc = t_msg("watcher_checking", ui_lang)
                found_in_queue = False
                try:
                    qinfo = await asyncio.to_thread(_http_json, f"{self.base_url}/queue", None, 6.0)
                    running_ids = [it[1] for it in (qinfo.get("queue_running") or []) if isinstance(it, list) and len(it) > 1]
                    pending_ids = [it[1] for it in (qinfo.get("queue_pending") or []) if isinstance(it, list) and len(it) > 1]
                    if self.prompt_id in running_ids:
                        found_in_queue = True
                        missing_since = None
                        state_desc = t_msg("watcher_running_gpu", ui_lang)
                    elif self.prompt_id in pending_ids:
                        found_in_queue = True
                        missing_since = None
                        pos = pending_ids.index(self.prompt_id) + 1
                        state_desc = t_msg("watcher_queued_pos", ui_lang, pos=pos)
                except Exception:
                    pass

                if not found_in_queue and not done_event.is_set():
                    if missing_since is None:
                        missing_since = time.monotonic()
                    elif (time.monotonic() - missing_since) > 40.0:
                        await self._emit(False, t_msg("watcher_disappeared", ui_lang))
                        return {"ok": False, "error": f"ComfyUI job {self.prompt_id} disappeared from queue without producing output."}

                now_ts = time.monotonic()
                elapsed = now_ts - self.start_ts
                should_ping = (not initial_notified and elapsed >= 15.0) or ((now_ts - last_notify_ts) >= 180.0)
                if should_ping:
                    initial_notified = True
                    last_notify_ts = now_ts
                    vram_info = ""
                    try:
                        stats = await asyncio.to_thread(_http_json, f"{self.base_url}/system_stats", None, 4.0)
                        devs = stats.get("devices") or []
                        if devs:
                            vt = float(devs[0].get("vram_total") or 0)
                            vf = float(devs[0].get("vram_free") or 0)
                            if vt > 0:
                                vram_info = t_msg("watcher_vram", ui_lang, used=(vt - vf) / (1024 ** 3), total=vt / (1024 ** 3))
                    except Exception:
                        pass
                    step_part = f" | {self.step_info}" if self.step_info else ""
                    await self._emit(
                        active=True,
                        status_text=t_msg(
                            "watcher_progress",
                            ui_lang,
                            elapsed=_format_elapsed(elapsed, ui_lang),
                            state=state_desc,
                            step=step_part,
                            vram=vram_info,
                        ),
                        progress_pct=self.progress_pct,
                        step_info=self.step_info,
                        elapsed_sec=int(elapsed),
                    )

                if await _sleep_or_event(done_event, max_sec=2.5):
                    # Small settle delay for ComfyUI to flush /history entry right after WS signal
                    await asyncio.sleep(0.4)
        finally:
            _cb.comfy_watcher_active = False
            done_event.set()
            if not ws_task.done():
                ws_task.cancel()
                try:
                    await ws_task
                except (asyncio.CancelledError, Exception):
                    pass


async def run_comfyui_studio_watched(
    mode: str = "",
    prompt: str = "",
    image_path: str = "",
    image_path_2: str = "",
    image_path_3: str = "",
    audio_path: str = "",
    video_path: str = "",
    engine: str = "",
    duration_sec: Optional[float] = None,
    aspect_ratio: str = "",
    width: Optional[int] = None,
    height: Optional[int] = None,
    megapixels: Optional[float] = None,
    seed: Optional[int] = None,
    denoise: Optional[float] = None,
    timeout_sec: int = 0,
    workflow_path: str = "",
    overrides: Optional[Dict[str, Any]] = None,
    output_dir: str = "",
    negative_prompt: str = "",
    silent: bool = False,
    **kwargs: Any,
) -> Dict[str, Any]:
    """Async entrypoint for comfyui_studio_run backed by ComfyUIWatcherSubagent (built-in & custom workflows)."""
    import core.bus as _cb
    from core.capabilities import capabilities
    from core.integrations import integrations_manager

    cfg = integrations_manager.load_config().get("comfyui", {})
    if not cfg.get("enabled", True):
        return {"ok": False, "error": "ComfyUI integration is disabled in Settings."}
    base_url = str(cfg.get("base_url") or "http://127.0.0.1:8188").strip().rstrip("/")
    ws_dir = Path(capabilities.workspace_root) if capabilities.workspace_root else None

    custom_out_dir = str(output_dir or kwargs.get("save_dir") or "").strip()
    if custom_out_dir:
        p_out = Path(custom_out_dir)
        out_dir = p_out if p_out.is_absolute() else ((ws_dir / p_out) if ws_dir else p_out)
    elif ws_dir and ws_dir.exists():
        out_dir = ws_dir if ws_dir.name.lower() == "outputs" else (ws_dir / "outputs")
    else:
        out_dir = integrations_manager.get_comfyui_output_dir()
    out_dir = out_dir.resolve()
    from core.strings import t_msg
    ui_lang = getattr(capabilities, "ui_language", "en") or "en"
    allowed, reason = capabilities.is_path_allowed(str(out_dir), "write")
    if not allowed:
        return {"ok": False, "error": t_msg("save_path_denied", ui_lang, path=out_dir, reason=reason)}
    if ws_dir and custom_out_dir and not capabilities.is_path_in_workspace(str(out_dir)):
        return {"ok": False, "error": t_msg("save_path_outside_workspace", ui_lang, path=out_dir, workspace=ws_dir)}
    out_dir.mkdir(parents=True, exist_ok=True)

    ov = overrides if isinstance(overrides, dict) else kwargs.get("overrides")
    if isinstance(ov, dict):
        for ok_k, ok_v in ov.items():
            if ok_k not in kwargs or not kwargs[ok_k]:
                kwargs[ok_k] = ok_v

    wf_arg = str(workflow_path or kwargs.get("workflow") or kwargs.get("workflow_file") or "").strip()
    engine_hint = str(engine or kwargs.get("model_family") or "").strip().lower()
    aud_arg = str(audio_path or kwargs.get("audio") or "").strip()

    # If user requested an explicit engine (e.g. 'ltx', 'wan', 'hunyuan') or workspace has a matching non-MiniMax workflow,
    # NEVER silently fall back to the built-in MiniMax H3 template!
    if not wf_arg:
        req_m_chk = str(mode or kwargs.get("action") or "").strip().lower()
        is_video_req = req_m_chk in ("t2v", "i2v", "r2v", "txt2vid", "img2vid", "image2video", "video")
        if is_video_req or engine_hint:
            if engine_hint and engine_hint != "minimax":
                picked_wf, valid_wfs, _matched = await asyncio.to_thread(
                    _pick_workspace_workflow, ws_dir, base_url, req_m_chk or "t2v", engine_hint
                )
                if picked_wf:
                    wf_arg = str(picked_wf)
                else:
                    avail = ", ".join(w.get("filename", "") for w in valid_wfs) or "(none found)"
                    return {
                        "ok": False,
                        "error": (
                            f"Requested engine '{engine_hint}' has no matching valid ComfyUI workflow in workspace. "
                            f"Available valid workflows: {avail}. "
                            f"Refusing to silently fall back to MiniMax! Provide an explicit `workflow_path` "
                            f"(or use `ltx_desktop_tool` if targeting LTXDesktop), or ask the user before switching engines."
                        ),
                    }
            elif is_video_req and not engine_hint:
                picked_wf, valid_wfs, _ = await asyncio.to_thread(
                    _pick_workspace_workflow, ws_dir, base_url, req_m_chk, ""
                )
                if picked_wf:
                    wf_arg = str(picked_wf)
                else:
                    has_mm = await asyncio.to_thread(_has_minimax_nodes, base_url)
                    if not has_mm:
                        avail = ", ".join(w.get("filename", "") for w in valid_wfs) or "(none found)"
                        return {
                            "ok": False,
                            "error": (
                                f"No valid video workflow matched in workspace and ComfyUI does not expose MiniMaxH3 nodes. "
                                f"Available valid video workflows: {avail}. "
                                f"Pass an explicit `workflow_path` or check installed workflows with `comfyui(action='capabilities')`."
                            ),
                        }

    if not str(image_path or "").strip():
        image_path = str(
            kwargs.get("image_path")
            or kwargs.get("image")
            or kwargs.get("path")
            or kwargs.get("input_image")
            or kwargs.get("reference_image")
            or kwargs.get("character_reference")
            or kwargs.get("ref_image")
            or kwargs.get("image_1")
            or kwargs.get("img")
            or ""
        ).strip()
    if not str(image_path_2 or "").strip():
        image_path_2 = str(kwargs.get("image_path_2") or kwargs.get("reference_image_2") or kwargs.get("image_2") or kwargs.get("location_reference") or "").strip()
    if not str(prompt or "").strip():
        prompt = str(kwargs.get("prompt") or kwargs.get("text") or kwargs.get("description") or kwargs.get("positive_prompt") or "").strip()
    if duration_sec is None and (kwargs.get("duration") or kwargs.get("duration_seconds")):
        duration_sec = float(kwargs.get("duration") or kwargs.get("duration_seconds"))
    if kwargs.get("aspect_ratio") and not str(aspect_ratio or "").strip():
        aspect_ratio = str(kwargs.get("aspect_ratio"))
    if silent and "silent" not in kwargs:
        kwargs["silent"] = True

    try:
        # Guard 1: Reject video files or arbitrary non-image files mistakenly passed as reference image_path
        valid_img_exts = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff"}
        video_exts = {".mp4", ".webm", ".mov", ".mkv", ".avi", ".m4v"}
        for img_cand in (image_path, image_path_2, image_path_3):
            c_str = str(img_cand or "").strip()
            if not c_str:
                continue
            ext_low = Path(c_str).suffix.lower()
            if ext_low in video_exts:
                return {
                    "ok": False,
                    "error": (
                        f"Invalid image_path '{c_str}': this is a VIDEO file, not an image. "
                        "Pass a .png/.jpg/.webp image (or call ffmpeg_studio_tool(action='extract_frame') first)."
                    ),
                }
            if ext_low and ext_low not in valid_img_exts:
                return {
                    "ok": False,
                    "error": (
                        f"Invalid image_path '{c_str}': '{ext_low}' is not an image file. "
                        "Pass a valid .png/.jpg/.jpeg/.webp image file path."
                    ),
                }

        actual_seed = int(seed) if seed is not None else random.randint(1, 2_000_000_000)

        # Path A: Custom ComfyUI Workflow JSON in project or explicit path
        if wf_arg:
            wf_file = _resolve_workflow_file(wf_arg, ws_dir)
            if not wf_file:
                return {"ok": False, "error": f"ملف الـ Workflow غير موجود: '{wf_arg}'"}
            raw_wf = json.loads(wf_file.read_text(encoding="utf-8"))
            if is_comfy_ui_workflow(raw_wf):
                return {
                    "ok": False,
                    "error": (
                        f"الملف '{wf_file.name}' بصيغة الواجهة (UI Format: يحتوي على nodes/links) وليس بصيغة API Format. "
                        f"افتحه في ComfyUI واختر File -> Export (API Format) واحفظه كملف API حتى يتمكن TaliGent من تشغيله برمجياً."
                    ),
                }
            if not is_comfy_api_workflow(raw_wf):
                return {
                    "ok": False,
                    "error": (
                        f"الملف '{wf_file.name}' ليس ComfyUI API Workflow صالحاً (لا يحتوي على عقد class_type). "
                        f"لا تكتب فوق ملفات الـ Workflow؛ صدّر نسخة API Format من ComfyUI."
                    ),
                }

            val = await asyncio.to_thread(validate_comfy_workflow, raw_wf, base_url)
            if not val["valid"]:
                return {
                    "ok": False,
                    "fatal_workflow_error": True,
                    "broken_workflow": wf_file.name,
                    "error": (
                        f"FATAL WORKFLOW ERROR in '{wf_file.name}': {val['summary']}. "
                        f"DO NOT retry '{wf_file.name}' and DO NOT call `create_skill` to patch it! "
                        f"Inspect installed nodes/models via `comfyui(action='capabilities')`, fix the model override, "
                        f"or choose another valid workflow matching the user's request. NEVER silently switch to MiniMax."
                    ),
                }

            # Guard 2: Reject running a VIDEO workflow for a still-image request
            wf_info = inspect_comfy_workflow(raw_wf)
            req_mode_low = str(mode or kwargs.get("action") or "").strip().lower()
            still_image_modes = (
                "t2i", "txt2img", "text2image", "i2i", "img2img", "image2image", "image",
                "character_sheet", "charsheet", "turnaround", "expression_sheet", "location_sheet",
            )
            if wf_info.get("output_type") == "video" and req_mode_low in still_image_modes:
                return {
                    "ok": False,
                    "error": (
                        f"Workflow modality mismatch: '{wf_file.name}' is a VIDEO workflow ({wf_info.get('modality_summary')}), "
                        f"NOT a still-image workflow (SaveImage). For still-image generation (mode='{mode}'), omit 'workflow_path' "
                        f"to use ComfyUI's image pipeline, pass an image workflow JSON, or call comfyui(action='capabilities') "
                        f"to inspect available models/workflows on this machine."
                    ),
                }

            imgs_list = [p for p in (image_path, image_path_2, image_path_3) if str(p or "").strip()]
            wf, used_prompt = await patch_custom_workflow(
                raw_wf,
                base_url=base_url,
                ws_dir=ws_dir,
                out_dir=out_dir,
                mode=str(mode or kwargs.get("action") or ""),
                prompt=str(prompt or ""),
                negative_prompt=str(negative_prompt or kwargs.get("negative") or ""),
                image_paths=imgs_list,
                audio_path=aud_arg,
                video_path=str(video_path or kwargs.get("video") or "").strip(),
                width=width,
                height=height,
                aspect_ratio=str(aspect_ratio or ""),
                duration_sec=duration_sec,
                seed=actual_seed,
                denoise=denoise,
                overrides=ov if isinstance(ov, dict) else None,
            )
            m = f"custom:{wf_file.name}"
            await asyncio.to_thread(auto_heal_workflow_model_inputs, wf, base_url)
            client_id = f"taligent_{uuid.uuid4().hex[:8]}"
            resp = await asyncio.to_thread(
                _http_json, f"{base_url}/prompt", {"prompt": wf, "client_id": client_id}, 15.0
            )
            pid = resp.get("prompt_id")
            if not pid:
                return {"ok": False, "error": f"ComfyUI returned no prompt_id: {resp}"}

            watcher = ComfyUIWatcherSubagent(
                base_url=base_url,
                prompt_id=pid,
                client_id=client_id,
                mode=m,
                out_dir=out_dir,
                used_prompt=used_prompt,
                seed=actual_seed,
                bus_manager=getattr(_cb, "bus_manager", None),
            )
            return await watcher.watch(timeout_sec=int(timeout_sec or 0))

        # Path B: Built-in TaliGent workflow templates
        m = str(mode or kwargs.get("action") or "").strip().lower()
        if m in ("location_sheet", "environment_sheet", "scene_sheet", "set_sheet", "loc_sheet"):
            m = "location_sheet"
        elif m in ("expression_sheet", "expressions", "facial_expressions", "face_sheet"):
            m = "expression_sheet"
        elif m in ("character_sheet", "charsheet", "turnaround", "r2i", "ref2img", "sheet"):
            m = "character_sheet"
        elif m in ("r2v", "img2vid", "image2video", "image_to_video", "i2v"):
            m = "i2v"
        elif m in ("txt2vid", "text2video", "text_to_video", "t2v"):
            m = "i2v" if image_path else "t2v"
        elif m in ("img2img", "image2image", "image_to_image", "edit", "i2i"):
            m = "i2i"
        elif m in ("txt2img", "text2image", "text_to_image", "image", "t2i"):
            m = "t2i"
        else:
            m = "i2i" if image_path else "t2i"

        templates = _load_workflow_templates()
        wf = json.loads(json.dumps(templates[m]))
        used_t2i_fallback = False
        i2i_ar_warning = ""
        eff_denoise = 0.55 if denoise is None else float(denoise)
        eff_duration = 3.0 if duration_sec is None else float(duration_sec)

        if m in ("t2i", "i2i"):
            if prompt:
                wf["6"]["inputs"]["text"] = str(prompt)
            wf["3"]["inputs"]["seed"] = actual_seed
            if m == "i2i":
                wf["3"]["inputs"]["denoise"] = eff_denoise
                img_f = _resolve_image_file(image_path, ws_dir, out_dir)
                if not img_f:
                    return {"ok": False, "error": f"Reference image not found for i2i: '{image_path}'"}
                wf["10"]["inputs"]["image"] = await asyncio.to_thread(_upload_image, base_url, img_f)
                if aspect_ratio or (width and height):
                    i2i_ar_warning = (
                        "\nℹ️ ملاحظة: وضع `i2i` المدمج يربط الأبعاد بحجم الصورة المرجعية الأصلية عبر VAEEncode؛ "
                        "لتغيير الأبعاد أو الكادر جذرياً (مثل 9:16 عمودي أو الجسم الكامل من صورة وجه)، استخدم `mode='t2i'` أو `mode='character_sheet'` أو وورك فلو مخصص عبر `workflow_path`."
                    )
            else:
                ar = str(aspect_ratio or "1:1").split()[0]
                dims = {"1:1": (1024, 1024), "16:9": (1344, 768), "9:16": (768, 1344), "4:3": (1152, 896), "3:4": (896, 1152)}
                w, h = dims.get(ar, (1024, 1024))
                if width and height:
                    w, h = int(width), int(height)
                wf["5"]["inputs"]["width"], wf["5"]["inputs"]["height"] = w, h
        elif m in ("character_sheet", "expression_sheet", "location_sheet"):
            anchors = {
                "location_sheet": "2x2 multi-angle environment concept sheet (wide establishing shot, reverse angle, interior detail, high-angle overview), consistent lighting, no characters. ",
                "expression_sheet": "Close-up 3x2 grid of 6 large crisp facial expression portraits (happy, sad, surprised, angry, neutral, side profile) on clean white studio background. ",
                "character_sheet": "Full-body uncropped character model turnaround sheet on clean white background, four complete head-to-toe views side by side in A-pose (front view, three-quarter view, side profile, back view), all hands and feet fully inside frame, no cropped limbs. ",
            }
            defaults = {
                "location_sheet": anchors["location_sheet"] + "3D Pixar style",
                "expression_sheet": anchors["expression_sheet"] + "3D Pixar style",
                "character_sheet": anchors["character_sheet"] + "sharp facial details, consistent outfit, 3D Pixar style",
            }
            if prompt:
                p_clean = str(prompt).strip()
                if p_clean.startswith(("Full-body uncropped", "Close-up 3x2", "2x2 multi-angle")):
                    sheet_prompt = p_clean
                else:
                    sheet_prompt = anchors[m] + p_clean
            else:
                sheet_prompt = defaults[m]

            ref_img_val = str(image_path or "").strip()
            if ref_img_val:
                img_f = _resolve_image_file(ref_img_val, ws_dir, out_dir)
                if not img_f:
                    return {"ok": False, "error": f"Reference image not found for {m}: '{image_path}'"}
                wf["137"]["inputs"]["image"] = await asyncio.to_thread(_upload_image, base_url, img_f)
                wf["138"]["inputs"]["value"] = sheet_prompt
                wf["129"]["inputs"]["noise_seed"] = actual_seed
                ar_c = str(aspect_ratio or "16:9").strip()
                wf["115"]["inputs"]["aspect_ratio"] = ASPECT_MAP.get(ar_c, "16:9 (Widescreen)")
                wf["115"]["inputs"]["megapixels"] = float(megapixels) if megapixels else 1.5
            else:
                if not str(prompt or "").strip():
                    return {"ok": False, "error": f"Mode '{m}' requires either a descriptive 'prompt' or a reference 'image_path'."}
                used_t2i_fallback = True
                wf = json.loads(json.dumps(templates["t2i"]))
                wf["6"]["inputs"]["text"] = sheet_prompt
                wf["3"]["inputs"]["seed"] = actual_seed
                ar = str(aspect_ratio or "16:9").split()[0]
                dims = {"1:1": (1024, 1024), "16:9": (1344, 768), "9:16": (768, 1344), "4:3": (1152, 896), "3:4": (896, 1152)}
                w, h = dims.get(ar, (1344, 768))
                if width and height:
                    w, h = int(width), int(height)
                wf["5"]["inputs"]["width"], wf["5"]["inputs"]["height"] = w, h
        else:
            if not str(prompt or "").strip():
                return {"ok": False, "error": f"Missing required 'prompt' for video mode '{m}'."}
            if "146" in wf and "inputs" in wf["146"]:
                wf["146"]["inputs"]["value"] = bool(kwargs.get("use_lightning", True))
            if "144" in wf and "inputs" in wf["144"]:
                wf["144"]["inputs"]["value"] = int(kwargs.get("steps", 6))
            wf["115"]["inputs"]["megapixels"] = float(megapixels) if megapixels else 0.55
            clean_p = str(prompt).strip().rstrip(".")
            mute_audio = _should_mute_video_audio(str(prompt), kwargs)
            suffix = ". Silent ambient background, no spoken dialogue or voices." if mute_audio else ""
            if m == "i2v":
                wf["138"]["inputs"]["value"] = (
                    f"Strictly preserve the exact character faces, hairstyles, outfits, and visual appearance from the reference image(s). "
                    f"{clean_p}{suffix}"
                )
            else:
                wf["138"]["inputs"]["value"] = f"{clean_p}{suffix}"
            wf["129"]["inputs"]["noise_seed"] = actual_seed
            ar_c = str(aspect_ratio or "16:9").strip()
            wf["115"]["inputs"]["aspect_ratio"] = ASPECT_MAP.get(ar_c, "16:9 (Widescreen)")
            wf["132"]["inputs"]["value"] = max(1.0, eff_duration)
            if m == "i2v":
                raw_imgs = [p for p in (image_path, image_path_2, image_path_3) if str(p or "").strip()]
                if not raw_imgs:
                    return {"ok": False, "error": "Mode 'i2v' requires an explicit 'image_path' (character/reference image)."}
                slots = [("137", "ref_images.ref_image_0"), ("139", "ref_images.ref_image_1"), ("148", "ref_images.ref_image_2")]
                for idx, (nid, rkey) in enumerate(slots):
                    if idx < len(raw_imgs):
                        rf = _resolve_image_file(raw_imgs[idx], ws_dir, out_dir)
                        if not rf:
                            return {"ok": False, "error": f"Reference image not found: '{raw_imgs[idx]}'"}
                        wf[nid]["inputs"]["image"] = await asyncio.to_thread(_upload_image, base_url, rf)
                        wf["136"]["inputs"][rkey] = [nid, 0]
                    else:
                        wf.pop(nid, None)
                        wf["136"]["inputs"].pop(rkey, None)

        used_prompt = str(
            wf["6"]["inputs"].get("text", "")
            if (m in ("t2i", "i2i") or used_t2i_fallback)
            else wf["138"]["inputs"].get("value", "")
        ).strip()

        client_id = f"taligent_{uuid.uuid4().hex[:8]}"
        resp = await asyncio.to_thread(
            _http_json, f"{base_url}/prompt", {"prompt": wf, "client_id": client_id}, 15.0
        )
        pid = resp.get("prompt_id")
        if not pid:
            return {"ok": False, "error": f"ComfyUI returned no prompt_id: {resp}"}

        watcher = ComfyUIWatcherSubagent(
            base_url=base_url,
            prompt_id=pid,
            client_id=client_id,
            mode=m,
            out_dir=out_dir,
            used_prompt=used_prompt,
            seed=actual_seed,
            bus_manager=getattr(_cb, "bus_manager", None),
        )
        res = await watcher.watch(timeout_sec=int(timeout_sec or 0))
        if res.get("ok") and i2i_ar_warning and isinstance(res.get("output"), str):
            res["output"] += i2i_ar_warning
        return res
    except (urllib.error.URLError, ConnectionRefusedError) as conn_err:
        return {
            "ok": False,
            "error": (
                f"خادم ComfyUI غير شغال حالياً على {base_url} ({conn_err}). "
                f"استدعِ الأداة comfyui_server_control(action='start') لتشغيل السيرفر برمجياً في الخلفية وانتظار جاهزيته، ثم أعد تشغيل comfyui_studio_run."
            ),
        }
    except Exception as e:
        err_s = str(e)
        if "10061" in err_s or "connection refused" in err_s.lower():
            return {
                "ok": False,
                "error": (
                    f"خادم ComfyUI غير شغال حالياً على {base_url} ({err_s}). "
                    f"استدعِ الأداة comfyui_server_control(action='start') لتشغيل السيرفر برمجياً في الخلفية وانتظار جاهزيته، ثم أعد تشغيل comfyui_studio_run."
                ),
            }
        err_low = err_s.lower()
        if wf_arg and "value_not_in_list" in err_low:
            wf_bn = Path(wf_arg).name
            return {
                "ok": False,
                "error": (
                    f"ComfyUI model validation error in '{wf_bn}': {err_s}. "
                    f"Check exact installed filenames via comfyui(action='capabilities') "
                    f"or pass the valid model filename in overrides and retry immediately."
                ),
            }
        if wf_arg and ("missing_node_type" in err_low or "invalid prompt" in err_low or "http 400" in err_low):
            wf_bn = Path(wf_arg).name
            return {
                "ok": False,
                "fatal_workflow_error": True,
                "broken_workflow": wf_bn,
                "error": (
                    f"ComfyUI rejected '{wf_bn}': {err_s}. "
                    f"DO NOT retry this broken workflow and DO NOT call `create_skill`. "
                    f"Inspect available nodes/models via `comfyui(action='capabilities')` or pick another valid workflow "
                    f"matching the user's request. NEVER silently fall back to MiniMax."
                ),
            }
        return {"ok": False, "error": f"ComfyUI Watcher error ({base_url}): {e}"}


def _is_portable_comfy_dir(p: Path) -> bool:
    return (p / "python_embeded" / "python.exe").is_file() and (p / "ComfyUI" / "main.py").is_file()


def _is_std_comfy_dir(p: Path) -> bool:
    return (p / "main.py").is_file() and (p / "comfy").is_dir()


def _normalize_comfy_candidate(raw: str) -> Optional[Path]:
    clean = str(raw or "").strip().strip('"').strip("'")
    if not clean:
        return None
    try:
        p = Path(clean)
        if p.is_file():
            p = p.parent
        if not p.exists() or not p.is_dir():
            return None
        if _is_portable_comfy_dir(p):
            return p
        if p.parent and _is_portable_comfy_dir(p.parent):
            return p.parent
        if _is_std_comfy_dir(p):
            return p
        for child in p.iterdir():
            if child.is_dir() and (_is_portable_comfy_dir(child) or _is_std_comfy_dir(child)):
                return child
    except Exception:
        pass
    return None


def _discover_comfyui_dir(explicit_dir: str = "") -> Optional[Path]:
    """Locate the user's ComfyUI installation directory across explicit path, config, extra_roots, and workspace."""
    from core.capabilities import capabilities
    from core.integrations import integrations_manager

    candidates: List[str] = []
    if explicit_dir:
        candidates.append(explicit_dir)
    saved_dir = integrations_manager.load_config().get("comfyui", {}).get("install_dir", "")
    if saved_dir:
        candidates.append(str(saved_dir))
    for er in (getattr(capabilities, "extra_roots_display", None) or getattr(capabilities, "extra_roots", None) or []):
        candidates.append(str(er))
    if capabilities.workspace_root:
        candidates.append(str(capabilities.workspace_root))
    if _MANAGED_COMFY_DIR:
        candidates.append(str(_MANAGED_COMFY_DIR))

    for c in candidates:
        found = _normalize_comfy_candidate(c)
        if found:
            return found
    return None


def _parse_bat_args(comfy_dir: Path) -> List[str]:
    """Extract launch flags from the user's preferred ComfyUI .bat launcher without running the .bat."""
    for bat_name in ("run_nvidia_gpu_fast_fp16_accumulation.bat", "run_nvidia_gpu.bat"):
        bat_p = comfy_dir / bat_name
        if not bat_p.is_file():
            continue
        try:
            for line in bat_p.read_text(encoding="utf-8", errors="replace").splitlines():
                s = line.strip()
                if "main.py" in s and "python" in s.lower():
                    after_main = s.split("main.py", 1)[1].strip()
                    if after_main:
                        return [t for t in shlex.split(after_main, posix=False) if t]
        except Exception:
            pass
    return ["--windows-standalone-build"]


def _find_listening_pids(port: int) -> List[int]:
    """Return PIDs currently LISTENING on the specified TCP port, filtered to Python/ComfyUI processes."""
    if sys.platform != "win32":
        return []
    raw_pids: List[int] = []
    try:
        out = subprocess.check_output(
            ["netstat", "-ano", "-p", "TCP"],
            text=True,
            stderr=subprocess.DEVNULL,
            creationflags=0x08000000,
        )
        my_pid = os.getpid()
        for line in out.splitlines():
            parts = line.split()
            if len(parts) >= 5 and f":{port}" in parts[1] and parts[3].upper() == "LISTENING":
                try:
                    pid = int(parts[4])
                    if pid > 0 and pid != my_pid and pid not in raw_pids:
                        raw_pids.append(pid)
                except ValueError:
                    pass
    except Exception:
        return []

    if not raw_pids:
        return []

    verified: List[int] = []
    try:
        filter_clause = " OR ".join(f"ProcessId={p}" for p in raw_pids)
        ps_cmd = (
            f"Get-CimInstance Win32_Process -Filter \"{filter_clause}\" | "
            "ForEach-Object { \"$($_.ProcessId)|$($_.Name)|$($_.CommandLine)\" }"
        )
        p_out = subprocess.check_output(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps_cmd],
            text=True,
            encoding="utf-8",
            errors="replace",
            stderr=subprocess.DEVNULL,
            creationflags=0x08000000,
            timeout=6,
        )
        for line in p_out.splitlines():
            parts = line.split("|", 2)
            if len(parts) >= 2:
                try:
                    pid = int(parts[0].strip())
                except ValueError:
                    continue
                meta = (parts[1] + " " + (parts[2] if len(parts) > 2 else "")).lower()
                if "python" in meta or "comfyui" in meta or "main.py" in meta:
                    verified.append(pid)
        return verified
    except Exception:
        return raw_pids


async def control_comfyui_server(
    action: str = "status",
    comfyui_dir: str = "",
    extra_args: str = "",
    wait_sec: int = 120,
    **kwargs: Any,
) -> Dict[str, Any]:
    """Programmatically check status, start headlessly in background, or stop the local ComfyUI server."""
    global _MANAGED_COMFY_PROC, _MANAGED_COMFY_DIR
    import core.bus as _cb
    from core.integrations import integrations_manager
    from core.paths import get_data_file

    cfg = integrations_manager.load_config()
    c_cfg = cfg.get("comfyui", {})
    base_url = str(c_cfg.get("base_url") or "http://127.0.0.1:8188").strip().rstrip("/")
    parsed = urllib.parse.urlparse(base_url)
    port = parsed.port or (443 if parsed.scheme == "https" else 8188)
    act = str(action or "status").strip().lower()
    raw_dir = str(comfyui_dir or kwargs.get("path") or kwargs.get("dir") or kwargs.get("folder") or "").strip()

    async def _emit_server_state(active: bool, text: str, pct: Optional[int] = None, elapsed: int = 0) -> None:
        bm = getattr(_cb, "bus_manager", None)
        if not bm or not hasattr(bm, "broadcast_raw"):
            return
        try:
            await bm.broadcast_raw({
                "type": "watcher_status",
                "active": active,
                "mode": "server_control",
                "prompt_id": "",
                "status_text": text,
                "progress_pct": pct,
                "step_info": "",
                "elapsed_sec": elapsed,
            })
        except Exception:
            pass

    if act in ("status", "check", "health", "ping"):
        online, msg, _stats = await asyncio.to_thread(integrations_manager.test_comfyui_connection, base_url, 4.0)
        detected = _discover_comfyui_dir(raw_dir)
        managed_pid = _MANAGED_COMFY_PROC.pid if (_MANAGED_COMFY_PROC and _MANAGED_COMFY_PROC.poll() is None) else None
        return {
            "ok": True,
            "running": online,
            "base_url": base_url,
            "comfyui_dir": str(detected) if detected else "",
            "managed_pid": managed_pid,
            "output": (
                f"حالة خادم ComfyUI: {'متصل ويعمل (ONLINE)' if online else 'غير شغال (OFFLINE)'}\n"
                f"- العنوان: {base_url}\n"
                f"- التفاصيل: {msg}\n"
                f"- مجلد ComfyUI المكتشف: {detected or 'غير محدد'}\n"
                + (f"- PID المدار: {managed_pid}" if managed_pid else "")
            ).strip(),
        }

    if act in ("start", "launch", "boot", "run", "up"):
        online, msg, _ = await asyncio.to_thread(integrations_manager.test_comfyui_connection, base_url, 3.0)
        if online:
            return {
                "ok": True,
                "already_running": True,
                "base_url": base_url,
                "output": f"خادم ComfyUI يعمل بالفعل وجاهز على {base_url}.\n{msg}",
            }

        cdir = _discover_comfyui_dir(raw_dir)
        if not cdir:
            return {
                "ok": False,
                "error": (
                    "تعذر العثور تلقائياً على مجلد تثبيت ComfyUI (الذي يحتوي python_embeded\\python.exe و ComfyUI\\main.py). "
                    "مرّر المسار في المعامل comfyui_dir مثل: E:\\Ai Local\\VideoGeneration\\ComfyUI_windows_portable_nvidia\\ComfyUI_windows_portable"
                ),
            }

        # Persist discovered install_dir so future turns find it automatically
        try:
            c_cfg["install_dir"] = str(cdir)
            cfg["comfyui"] = c_cfg
            integrations_manager.save_config(cfg)
        except Exception:
            pass
        _MANAGED_COMFY_DIR = cdir

        flags = _parse_bat_args(cdir)
        if "--port" not in flags and port != 8188:
            flags.extend(["--port", str(port)])
        if extra_args:
            flags.extend([t for t in shlex.split(str(extra_args), posix=False) if t])

        if _is_portable_comfy_dir(cdir):
            cmd = [str(cdir / "python_embeded" / "python.exe"), "-s", str(cdir / "ComfyUI" / "main.py")] + flags
        else:
            cmd = [sys.executable, str(cdir / "main.py")] + [f for f in flags if f != "--windows-standalone-build"]

        from core.paths import build_isolated_subprocess_env
        log_path = get_data_file("data/comfyui_server.log")
        log_path.parent.mkdir(parents=True, exist_ok=True)
        popen_kw: Dict[str, Any] = {}
        if _is_portable_comfy_dir(cdir):
            popen_kw["env"] = build_isolated_subprocess_env(Path(cmd[0]))
        if sys.platform == "win32":
            popen_kw["creationflags"] = (
                getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
                | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
            )

        log_fh = open(log_path, "w", encoding="utf-8", errors="replace")
        try:
            proc = subprocess.Popen(
                cmd,
                cwd=str(cdir),
                stdin=subprocess.DEVNULL,
                stdout=log_fh,
                stderr=subprocess.STDOUT,
                **popen_kw,
            )
        finally:
            try:
                log_fh.close()
            except Exception:
                pass
        _MANAGED_COMFY_PROC = proc

        from core.capabilities import capabilities as _caps_srv
        from core.strings import t_msg as _t_srv
        import core.bus as _cb_srv

        def _srv_lang() -> str:
            return getattr(_caps_srv, "ui_language", "en") or "en"

        max_wait = max(15, min(int(wait_sec or 120), 300))
        t0 = time.monotonic()
        await _emit_server_state(
            True,
            _t_srv("watcher_server_starting", _srv_lang(), pid=proc.pid),
            pct=10,
            elapsed=0,
        )

        while (time.monotonic() - t0) < max_wait:
            if getattr(_cb_srv, "comfy_cancel_requested", False):
                await _emit_server_state(False, _t_srv("watcher_stopped_user", _srv_lang()))
                return {"ok": False, "cancelled": True, "pid": proc.pid, "error": _t_srv("watcher_stopped_user", _srv_lang())}
            if getattr(_cb_srv, "comfy_steer_requested", False):
                steer_txt = str(getattr(_cb_srv, "comfy_steer_message", "") or "").strip()
                _cb_srv.comfy_steer_requested = False
                await _emit_server_state(False, _t_srv("watcher_steered_user", _srv_lang()))
                return {
                    "ok": False,
                    "steered": True,
                    "pid": proc.pid,
                    "error": f"[LIVE USER STEERING INTERRUPT]: Stopped waiting for ComfyUI startup for user directive: \"{steer_txt}\".",
                }
            rc = proc.poll()
            if rc is not None:
                await _emit_server_state(False, _t_srv("watcher_server_exited", _srv_lang(), rc=rc))
                try:
                    tail = "\n".join(log_path.read_text(encoding="utf-8", errors="replace").splitlines()[-25:])
                except Exception:
                    tail = ""
                return {
                    "ok": False,
                    "exit_code": rc,
                    "error": f"ComfyUI failed to start (exit_code={rc}). Log tail ({log_path}):\n{tail}",
                }

            ok_conn, conn_msg, _ = await asyncio.to_thread(integrations_manager.test_comfyui_connection, base_url, 2.5)
            elapsed = int(time.monotonic() - t0)
            s_lang = _srv_lang()
            e_str = _format_elapsed(elapsed, s_lang)
            if ok_conn:
                await _emit_server_state(
                    False,
                    _t_srv("watcher_server_ready", s_lang, base_url=base_url, elapsed=e_str),
                    pct=100,
                    elapsed=elapsed,
                )
                return {
                    "ok": True,
                    "pid": proc.pid,
                    "base_url": base_url,
                    "comfyui_dir": str(cdir),
                    "log_path": str(log_path),
                    "output": (
                        f"ComfyUI server started headlessly and is ready!\n"
                        f"- PID: {proc.pid}\n"
                        f"- Directory: {cdir}\n"
                        f"- {conn_msg}\n"
                        f"- Log: {log_path}"
                    ),
                }
            await _emit_server_state(
                True,
                _t_srv("watcher_server_waiting", s_lang, port=port, elapsed=e_str),
                pct=min(90, 15 + int((elapsed / max_wait) * 75)),
                elapsed=elapsed,
            )
            for _ in range(3):
                if getattr(_cb_srv, "comfy_cancel_requested", False) or getattr(_cb_srv, "comfy_steer_requested", False):
                    break
                await asyncio.sleep(0.5)

        await _emit_server_state(False, _t_srv("watcher_server_timeout", _srv_lang(), timeout=max_wait))
        try:
            tail = "\n".join(log_path.read_text(encoding="utf-8", errors="replace").splitlines()[-25:])
        except Exception:
            tail = ""
        return {
            "ok": False,
            "pid": proc.pid,
            "error": f"انقضت {max_wait} ثانية ومازال خادم ComfyUI (PID={proc.pid}) قيد التشغيل بدون استجابة على {base_url}. آخر السجل:\n{tail}",
        }

    if act in ("stop", "shutdown", "kill", "terminate", "down", "off"):
        try:
            await asyncio.to_thread(_http_json, f"{base_url}/interrupt", {}, 2.0)
        except Exception:
            pass

        pids: List[int] = []
        if _MANAGED_COMFY_PROC and _MANAGED_COMFY_PROC.poll() is None:
            pids.append(_MANAGED_COMFY_PROC.pid)
        for p in await asyncio.to_thread(_find_listening_pids, port):
            if p not in pids:
                pids.append(p)

        killed: List[int] = []
        for pid in pids:
            try:
                if sys.platform == "win32":
                    r = await asyncio.to_thread(
                        subprocess.run,
                        ["taskkill", "/F", "/T", "/PID", str(pid)],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        creationflags=0x08000000,
                    )
                    if r.returncode == 0:
                        killed.append(pid)
                else:
                    os.kill(pid, signal.SIGTERM)
                    killed.append(pid)
            except Exception:
                pass
        _MANAGED_COMFY_PROC = None

        # Wait up to 5s to confirm port is closed
        for _ in range(10):
            still_up, _, _ = await asyncio.to_thread(integrations_manager.test_comfyui_connection, base_url, 1.0)
            if not still_up:
                break
            await asyncio.sleep(0.5)

        still_up, _, _ = await asyncio.to_thread(integrations_manager.test_comfyui_connection, base_url, 1.5)
        if still_up:
            return {"ok": False, "error": f"تعذر إيقاف خادم ComfyUI على {base_url} (PIDs: {pids})."}
        if not pids:
            return {"ok": True, "output": f"خادم ComfyUI متوقف بالفعل على {base_url} ولا يستهلك موارد حالياً."}
        return {
            "ok": True,
            "killed_pids": killed or pids,
            "output": f"تم إيقاف خادم ComfyUI بنجاح (PIDs: {killed or pids}) وتحرير ذاكرة كرت الشاشة (VRAM) والرام (RAM).",
        }

    return {"ok": False, "error": f"Unknown comfyui_server_control action: '{action}'. Use 'status', 'start', or 'stop'."}
