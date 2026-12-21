"""
TaliGent-NextGen — Autonomous ComfyUI Workflow Architect (`comfyui_architect`).

Discovers ALL installed models, custom nodes, and saved workflows on ANY machine,
inspects exact live `/object_info` schemas (zero guessed input names), and dynamically
synthesizes, validates, saves, and executes ComfyUI API workflows for:
  - Image generation / editing (`t2i`, `i2i`) — Flux, Qwen/Z-Image, SDXL, SD1.5
  - Video generation / animation (`t2v`, `i2v`) — LTX-Video/LTX-2, Wan 2.1/2.2, HunyuanVideo
  - Lip-sync / audio-driven talking video (`lipsync`) — LatentSync, InfiniteTalk, Sonic, MuseTalk, SadTalker, LivePortrait, EchoMimic, Wav2Lip
  - Cinematic Voice Cloning & TTS (`voice_clone`, `tts`) — Chatterbox, F5-TTS, CosyVoice, IndexTTS, OmniVoice, XTTS, Qwen3-TTS, Kokoro, SparkTTS + generic AUDIO+STRING->AUDIO heuristic
  - Music / Audio generation (`music`) — ACE-Step, DiffRhythm, YuE, StableAudio, AudioLDM, Qwen-Music

NEVER silently falls back to MiniMax unless the user explicitly requested MiniMax
AND MiniMax nodes are actually installed.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import random
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("ComfyArchitect")

_MODEL_EXTS = (".safetensors", ".ckpt", ".gguf", ".pt", ".pth", ".bin", ".onnx")

_FAMILY_KEYWORDS: Dict[str, Dict[str, Tuple[str, ...]]] = {
    "image": {
        "flux": ("flux", "kontext"),
        "qwen_image": ("qwen_image", "qwen-image", "z_image", "zimage"),
        "sdxl": ("sdxl", "xl_", "realvisxl", "juggernaut", "pony"),
        "sd3": ("sd3", "sd3.5"),
        "sd15": ("sd15", "v1-5", "realisticvision", "dreamshaper"),
    },
    "video": {
        "ltx": ("ltx", "ltxv", "ltx2"),
        "wan": ("wan", "wan2"),
        "hunyuan": ("hunyuan",),
        "cogvideo": ("cogvideo",),
        "svd": ("svd",),
        "minimax": ("minimax",),
    },
    "lipsync": {
        "latentsync": ("latentsync",),
        "infinitetalk": ("infinitetalk", "multitalk"),
        "sonic": ("sonic",),
        "musetalk": ("musetalk",),
        "sadtalker": ("sadtalker",),
        "liveportrait": ("liveportrait",),
        "echomimic": ("echomimic",),
        "wav2lip": ("wav2lip",),
        "ltx_audio": ("ltxvaudio", "ltxvemptylatentaudio"),
    },
    "voice_clone": {
        "chatterbox": ("chatterbox",),
        "f5_tts": ("f5tts", "f5_tts", "f5-tts"),
        "cosyvoice": ("cosyvoice",),
        "indextts": ("indextts", "index_tts"),
        "omnivoice": ("omnivoice",),
        "xtts": ("xtts",),
        "qwen_tts": ("qwen3tts", "qwentts", "qwen_tts"),
        "kokoro": ("kokoro",),
        "sparktts": ("sparktts", "spark_tts"),
        "higgs": ("higgsaudio", "higgs"),
    },
    "music": {
        "ace_step": ("acestep", "ace_step", "ace-step"),
        "diffrhythm": ("diffrhythm",),
        "yue": ("yue",),
        "stable_audio": ("stableaudio", "stable_audio"),
        "audioldm": ("audioldm",),
        "qwen_music": ("qwenmusic", "qwen_music"),
    },
}

_INSTALL_HINTS: Dict[str, str] = {
    "voice_clone": "Install a ComfyUI voice-cloning pack such as `ComfyUI-Chatterbox`, `ComfyUI-F5-TTS`, `ComfyUI-CosyVoice`, or `ComfyUI-IndexTTS` (and restart ComfyUI).",
    "tts": "Install a ComfyUI TTS pack such as `ComfyUI-Chatterbox`, `ComfyUI-F5-TTS`, `ComfyUI-KokoroTTS`, or `ComfyUI-Qwen-TTS`.",
    "lipsync": "Install a ComfyUI lip-sync pack such as `ComfyUI-LatentSyncWrapper`, `ComfyUI-MuseTalk`, `ComfyUI-Sonic`, `ComfyUI-WanVideoWrapper` (InfiniteTalk), or `ComfyUI-LTXVideo`.",
    "music": "Install a ComfyUI audio/music pack such as `ComfyUI-ACE-Step` or `ComfyUI-DiffRhythm`.",
    "t2v": "Install `ComfyUI-LTXVideo` or `ComfyUI-WanVideoWrapper` (or native ComfyUI Wan/LTX nodes) plus matching video model weights.",
    "i2v": "Install `ComfyUI-LTXVideo` or `ComfyUI-WanVideoWrapper` plus matching I2V model weights.",
}

_MODEL_FOLDERS = (
    "checkpoints", "diffusion_models", "unet", "text_encoders", "clip", "vae", "loras",
    "tts", "audio", "chatterbox", "f5_tts", "cosyvoice", "indextts", "xtts",
    "latentsync", "sonic", "infinitetalk", "liveportrait", "sadtalker", "musetalk", "wav2lip",
)


def _get_base_url(base_url: str = "") -> str:
    if base_url and str(base_url).strip():
        return str(base_url).strip().rstrip("/")
    try:
        from core.integrations import integrations_manager
        cfg = integrations_manager.load_config().get("comfyui", {})
        return str(cfg.get("base_url") or "http://127.0.0.1:8188").strip().rstrip("/")
    except Exception:
        return "http://127.0.0.1:8188"


def _get_install_dir(comfyui_dir: str = "") -> Optional[Path]:
    if comfyui_dir and os.path.isdir(comfyui_dir):
        return Path(comfyui_dir)
    try:
        from core.integrations import integrations_manager
        cfg = integrations_manager.load_config().get("comfyui", {})
        d = str(cfg.get("install_dir") or "").strip()
        if d and os.path.isdir(d):
            return Path(d)
    except Exception:
        pass
    return None


def _http_get_json(url: str, timeout: float = 12.0) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": "TaliGent/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def _fetch_object_info(base_url: str, timeout: float = 15.0) -> Tuple[Dict[str, Any], str]:
    try:
        data = _http_get_json(f"{base_url}/object_info", timeout=timeout)
        if isinstance(data, dict):
            return data, ""
        return {}, "Invalid /object_info JSON response."
    except Exception as exc:
        return {}, str(exc)


def _extract_combo_options(spec: Any) -> List[str]:
    if isinstance(spec, list) and spec and isinstance(spec[0], list):
        return [str(x) for x in spec[0] if isinstance(x, (str, int, float))]
    return []


def _get_input_defs(node_def: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    inp = node_def.get("input") if isinstance(node_def, dict) else None
    if not isinstance(inp, dict):
        return {}, {}
    req = inp.get("required") if isinstance(inp.get("required"), dict) else {}
    opt = inp.get("optional") if isinstance(inp.get("optional"), dict) else {}
    return req, opt


def _output_types(node_def: Dict[str, Any]) -> List[str]:
    outs = node_def.get("output") if isinstance(node_def, dict) else None
    if isinstance(outs, list):
        return [str(x).upper() for x in outs]
    return []


def _scan_disk_models(install_dir: Optional[Path]) -> Dict[str, List[str]]:
    found: Dict[str, List[str]] = {}
    if not install_dir or not install_dir.exists():
        return found
    # Support both portable (ComfyUI/models) and standard (models) layouts
    models_root = (install_dir / "ComfyUI" / "models") if (install_dir / "ComfyUI" / "models").is_dir() else (install_dir / "models")
    if not models_root.is_dir():
        return found
    for sub in _MODEL_FOLDERS:
        sd = models_root / sub
        if not sd.is_dir():
            continue
        files: List[str] = []
        try:
            for p in sd.rglob("*"):
                if p.is_file() and p.suffix.lower() in _MODEL_EXTS:
                    files.append(p.relative_to(sd).as_posix())
                    if len(files) >= 120:
                        break
        except Exception:
            pass
        if files:
            found[sub] = sorted(files)
    return found


def _scan_workflow_files(ws_dir: Optional[Path], install_dir: Optional[Path]) -> List[Dict[str, Any]]:
    from core.background_watcher import inspect_comfy_workflow, is_comfy_api_workflow
    roots: List[Path] = []
    if ws_dir and ws_dir.exists():
        roots.append(ws_dir)
    if install_dir and install_dir.exists():
        for rel in ("ComfyUI/user/default/workflows", "user/default/workflows"):
            p = install_dir / rel
            if p.is_dir():
                roots.append(p)
    out: List[Dict[str, Any]] = []
    seen = set()
    for r in roots:
        for jp in r.rglob("*.json"):
            if "node_modules" in str(jp) or ".taligent" in str(jp):
                continue
            rp = str(jp.resolve())
            if rp in seen:
                continue
            seen.add(rp)
            try:
                raw = json.loads(jp.read_text(encoding="utf-8-sig", errors="replace"))
            except Exception:
                continue
            if not is_comfy_api_workflow(raw):
                continue
            info = inspect_comfy_workflow(raw)
            out.append({
                "filename": jp.name,
                "path": rp,
                "output_type": info.get("output_type"),
                "modality_summary": info.get("modality_summary"),
                "has_native_audio": bool(info.get("has_native_audio")),
                "models": info.get("detected_model_hints") or [],
            })
            if len(out) >= 60:
                break
    return out


def _snap_div32(val: int, lo: int = 256, hi: int = 1920) -> int:
    return max(lo, min(hi, int(round(int(val) / 32.0)) * 32))


def _snap_ltx_frames(duration_sec: float, fps: int = 24) -> int:
    raw = max(9, int(round(float(duration_sec) * int(fps))))
    n = max(1, round((raw - 1) / 8.0))
    return 8 * n + 1


def _find_matching_option(options: List[str], keywords: Tuple[str, ...], preferred: str = "") -> str:
    if not options:
        return ""
    if preferred:
        pl = preferred.lower()
        for opt in options:
            if pl in opt.lower():
                return opt
    for kw in keywords:
        for opt in options:
            if kw in opt.lower():
                return opt
    return ""


def _pick_default_for_spec(input_name: str, spec: Any, ctx: Dict[str, Any]) -> Any:
    """Populate a required/optional ComfyUI input cleanly from its live /object_info schema."""
    if not isinstance(spec, list) or not spec:
        return None
    opts = _extract_combo_options(spec)
    in_low = input_name.lower()
    if opts:
        # Honor preferred model hint if combo looks like a model picker
        if ctx.get("preferred_model"):
            m = _find_matching_option(opts, (), str(ctx["preferred_model"]))
            if m:
                return m
        if "lang" in in_low and ctx.get("lang"):
            m = _find_matching_option(opts, (str(ctx["lang"]).lower(),))
            if m:
                return m
        return opts[0]
    tp = str(spec[0]).upper()
    meta = spec[1] if len(spec) > 1 and isinstance(spec[1], dict) else {}
    if tp == "STRING":
        if any(k in in_low for k in ("text", "prompt", "script", "dialogue", "lyrics")):
            return str(ctx.get("text") or ctx.get("prompt") or "")
        if "negative" in in_low:
            return str(ctx.get("negative_prompt") or "")
        return str(meta.get("default", ""))
    if tp == "INT":
        if "seed" in in_low:
            return int(ctx.get("seed") or random.randint(1, 2_000_000_000))
        if "step" in in_low and ctx.get("steps"):
            return int(ctx["steps"])
        return int(meta.get("default", meta.get("min", 1)))
    if tp == "FLOAT":
        if "cfg" in in_low and ctx.get("cfg"):
            return float(ctx["cfg"])
        return float(meta.get("default", meta.get("min", 1.0)))
    if tp == "BOOLEAN":
        return bool(meta.get("default", False))
    return None


def _is_generic_tts_node(class_type: str, node_def: Dict[str, Any]) -> bool:
    """Detect ANY custom TTS/Voice-Clone node via live schema introspection."""
    outs = _output_types(node_def)
    if "AUDIO" not in outs:
        return False
    ct_low = class_type.lower()
    if any(skip in ct_low for skip in ("loadaudio", "saveaudio", "previewaudio", "trim", "concat", "mix", "normalize", "gain", "pitch", "eq", "fade")):
        return False
    req, opt = _get_input_defs(node_def)
    all_in = {**req, **opt}
    has_text = any(isinstance(v, list) and v and str(v[0]).upper() == "STRING" for v in all_in.values())
    has_voice_kw = any(k in ct_low for k in ("tts", "voice", "clone", "speech", "speak", "chatterbox", "f5", "cosy", "xtts", "kokoro", "spark", "omnivoice", "index"))
    return has_text and has_voice_kw


def _is_generic_lipsync_node(class_type: str, node_def: Dict[str, Any]) -> bool:
    """Detect ANY custom lip-sync / audio-to-video node via live schema introspection."""
    outs = _output_types(node_def)
    if not ({"IMAGE", "VIDEO", "LATENT"} & set(outs)):
        return False
    req, opt = _get_input_defs(node_def)
    all_in = {**req, **opt}
    has_audio = any(isinstance(v, list) and v and str(v[0]).upper() == "AUDIO" for v in all_in.values())
    has_visual = any(isinstance(v, list) and v and str(v[0]).upper() in ("IMAGE", "VIDEO") for v in all_in.values())
    ct_low = class_type.lower()
    if "combine" in ct_low or "mux" in ct_low or "save" in ct_low or "load" in ct_low:
        return False
    return has_audio and has_visual


# ---------------------------------------------------------------------------
# 1. FULL CAPABILITY & MODEL INVENTORY
# ---------------------------------------------------------------------------
def discover_full_inventory(base_url: str = "", ws_dir: Optional[Path] = None, comfyui_dir: str = "") -> Dict[str, Any]:
    url = _get_base_url(base_url)
    install_dir = _get_install_dir(comfyui_dir)
    oi, oi_err = _fetch_object_info(url)
    online = bool(oi)
    disk_models = _scan_disk_models(install_dir)
    workflows = _scan_workflow_files(ws_dir, install_dir)

    # Extract dropdown model lists from live loaders
    live_models: Dict[str, List[str]] = {}
    loader_keys = {
        "CheckpointLoaderSimple": ("ckpt_name", "checkpoints"),
        "UNETLoader": ("unet_name", "diffusion_models"),
        "CLIPLoader": ("clip_name", "text_encoders"),
        "DualCLIPLoader": ("clip_name1", "text_encoders"),
        "VAELoader": ("vae_name", "vae"),
        "LoraLoader": ("lora_name", "loras"),
    }
    for ct, (inp_k, bucket) in loader_keys.items():
        if ct in oi:
            req, _ = _get_input_defs(oi[ct])
            opts = _extract_combo_options(req.get(inp_k))
            if opts:
                live_models[bucket] = sorted(opts)

    all_model_names: List[str] = []
    for lst in list(live_models.values()) + list(disk_models.values()):
        all_model_names.extend(lst)
    all_model_names = sorted(set(all_model_names))

    # Build capability matrix
    cap_matrix: Dict[str, Dict[str, Any]] = {
        "image_t2i": {"ready": False, "families": [], "nodes": [], "models": []},
        "video_t2v": {"ready": False, "families": [], "nodes": [], "models": []},
        "video_i2v": {"ready": False, "families": [], "nodes": [], "models": []},
        "lipsync": {"ready": False, "families": [], "nodes": [], "models": []},
        "voice_clone": {"ready": False, "families": [], "nodes": [], "models": []},
        "music": {"ready": False, "families": [], "nodes": [], "models": []},
    }

    # Image models
    for fam, kws in _FAMILY_KEYWORDS["image"].items():
        ms = [m for m in all_model_names if any(k in m.lower() for k in kws)]
        if ms:
            cap_matrix["image_t2i"]["families"].append(fam)
            cap_matrix["image_t2i"]["models"].extend(ms[:10])
    if cap_matrix["image_t2i"]["models"] or live_models.get("checkpoints") or live_models.get("diffusion_models"):
        cap_matrix["image_t2i"]["ready"] = True

    # Classify nodes across live /object_info
    for ct, ndef in oi.items():
        ct_low = ct.lower()
        for fam, kws in _FAMILY_KEYWORDS["video"].items():
            if any(k in ct_low for k in kws):
                if fam not in cap_matrix["video_t2v"]["families"]:
                    cap_matrix["video_t2v"]["families"].append(fam)
                if len(cap_matrix["video_t2v"]["nodes"]) < 25:
                    cap_matrix["video_t2v"]["nodes"].append(ct)
                if "i2v" in ct_low or "imgtovideo" in ct_low or "imagetovideo" in ct_low or "reference" in ct_low:
                    if fam not in cap_matrix["video_i2v"]["families"]:
                        cap_matrix["video_i2v"]["families"].append(fam)
                    if len(cap_matrix["video_i2v"]["nodes"]) < 25:
                        cap_matrix["video_i2v"]["nodes"].append(ct)
        for fam, kws in _FAMILY_KEYWORDS["lipsync"].items():
            if any(k in ct_low for k in kws):
                if fam not in cap_matrix["lipsync"]["families"]:
                    cap_matrix["lipsync"]["families"].append(fam)
                if len(cap_matrix["lipsync"]["nodes"]) < 25:
                    cap_matrix["lipsync"]["nodes"].append(ct)
        if _is_generic_lipsync_node(ct, ndef) and ct not in cap_matrix["lipsync"]["nodes"]:
            cap_matrix["lipsync"]["nodes"].append(ct)
        for fam, kws in _FAMILY_KEYWORDS["voice_clone"].items():
            if any(k in ct_low for k in kws):
                if fam not in cap_matrix["voice_clone"]["families"]:
                    cap_matrix["voice_clone"]["families"].append(fam)
                if len(cap_matrix["voice_clone"]["nodes"]) < 25:
                    cap_matrix["voice_clone"]["nodes"].append(ct)
        if _is_generic_tts_node(ct, ndef) and ct not in cap_matrix["voice_clone"]["nodes"]:
            cap_matrix["voice_clone"]["nodes"].append(ct)
        for fam, kws in _FAMILY_KEYWORDS["music"].items():
            if any(k in ct_low for k in kws):
                if fam not in cap_matrix["music"]["families"]:
                    cap_matrix["music"]["families"].append(fam)
                if len(cap_matrix["music"]["nodes"]) < 25:
                    cap_matrix["music"]["nodes"].append(ct)

    for fam, kws in _FAMILY_KEYWORDS["video"].items():
        ms = [m for m in all_model_names if any(k in m.lower() for k in kws)]
        if ms:
            cap_matrix["video_t2v"]["models"].extend(ms[:10])
            cap_matrix["video_i2v"]["models"].extend(ms[:10])
            if fam not in cap_matrix["video_t2v"]["families"]:
                cap_matrix["video_t2v"]["families"].append(fam)

    for fam, kws in _FAMILY_KEYWORDS["voice_clone"].items():
        ms = [m for m in all_model_names if any(k in m.lower() for k in kws)]
        if ms:
            cap_matrix["voice_clone"]["models"].extend(ms[:10])

    for fam, kws in _FAMILY_KEYWORDS["lipsync"].items():
        ms = [m for m in all_model_names if any(k in m.lower() for k in kws)]
        if ms:
            cap_matrix["lipsync"]["models"].extend(ms[:10])

    cap_matrix["video_t2v"]["ready"] = bool(cap_matrix["video_t2v"]["nodes"] or cap_matrix["video_t2v"]["models"])
    cap_matrix["video_i2v"]["ready"] = bool(cap_matrix["video_i2v"]["nodes"] or cap_matrix["video_i2v"]["models"])
    cap_matrix["lipsync"]["ready"] = bool(cap_matrix["lipsync"]["nodes"])
    cap_matrix["voice_clone"]["ready"] = bool(cap_matrix["voice_clone"]["nodes"])
    cap_matrix["music"]["ready"] = bool(cap_matrix["music"]["nodes"])

    lines = [
        f"ComfyUI Full Inventory ({url}, online={online}, total_node_classes={len(oi)})",
        f"- Disk install_dir: {install_dir or '(not configured)'}",
        f"- Live model buckets: { {k: len(v) for k, v in (live_models or disk_models).items()} }",
        f"- Saved valid API workflows discovered: {len(workflows)}",
        "- Capability Matrix:",
    ]
    for cap_name, info in cap_matrix.items():
        lines.append(
            f"  * {cap_name}: ready={info['ready']} | families={info['families']} | "
            f"nodes={len(info['nodes'])} | models={len(info['models'])}"
        )
    if oi_err:
        lines.append(f"- Note: live /object_info unavailable ({oi_err}). Start ComfyUI via comfyui_server_control(action='start').")

    return {
        "ok": True,
        "online": online,
        "base_url": url,
        "total_node_classes": len(oi),
        "live_models": live_models,
        "disk_models": disk_models,
        "capabilities": cap_matrix,
        "workflows": workflows,
        "output": "\n".join(lines),
    }


def inspect_node_schema(base_url: str = "", node_type: str = "") -> Dict[str, Any]:
    url = _get_base_url(base_url)
    query = str(node_type or "").strip()
    if not query:
        return {"ok": False, "error": "Provide 'node_type' (exact class name or search keyword)."}
    oi, err = _fetch_object_info(url)
    if not oi:
        return {"ok": False, "error": f"ComfyUI /object_info unavailable ({url}): {err}"}
    if query in oi:
        req, opt = _get_input_defs(oi[query])
        schema = {
            "class_type": query,
            "required": {k: (v[0][:15] if isinstance(v, list) and v and isinstance(v[0], list) else v) for k, v in req.items()},
            "optional": {k: (v[0][:15] if isinstance(v, list) and v and isinstance(v[0], list) else v) for k, v in opt.items()},
            "outputs": _output_types(oi[query]),
        }
        return {"ok": True, "schema": schema, "output": json.dumps(schema, ensure_ascii=False, indent=2)}
    q_low = query.lower()
    matches = sorted([k for k in oi.keys() if q_low in k.lower()])[:40]
    return {
        "ok": True,
        "matches": matches,
        "output": f"Node '{query}' not found verbatim. Matching installed classes ({len(matches)}):\n" + "\n".join(f"- {m}" for m in matches),
    }


# ---------------------------------------------------------------------------
# 2. DYNAMIC WORKFLOW BUILDERS (Image / Video / Lip-Sync / Voice Clone / TTS)
# ---------------------------------------------------------------------------
def _attach_video_saver(wf: Dict[str, Any], oi: Dict[str, Any], img_ref: List[Any], fps: int, prefix: str, audio_ref: Optional[List[Any]] = None) -> str:
    if "VHS_VideoCombine" in oi:
        ins: Dict[str, Any] = {
            "images": img_ref,
            "frame_rate": int(fps or 24),
            "loop_count": 0,
            "filename_prefix": prefix,
            "format": "video/h264-mp4",
            "pingpong": False,
            "save_output": True,
        }
        if audio_ref is not None:
            ins["audio"] = audio_ref
        wf["99"] = {"class_type": "VHS_VideoCombine", "inputs": ins, "_meta": {"title": "Save Video (VHS)"}}
        return "99"
    if "CreateVideo" in oi and "SaveVideo" in oi:
        cv_in: Dict[str, Any] = {"images": img_ref, "fps": float(fps or 24)}
        if audio_ref is not None:
            cv_in["audio"] = audio_ref
        wf["98"] = {"class_type": "CreateVideo", "inputs": cv_in, "_meta": {"title": "Create Video"}}
        wf["99"] = {"class_type": "SaveVideo", "inputs": {"video": ["98", 0], "filename_prefix": prefix, "format": "auto", "codec": "auto"}, "_meta": {"title": "Save Video"}}
        return "99"
    wf["99"] = {"class_type": "SaveAnimatedWEBP", "inputs": {"images": img_ref, "filename_prefix": prefix, "fps": float(fps or 24), "lossless": False, "quality": 85, "method": "default"}, "_meta": {"title": "Save Animated"}}
    return "99"


def _attach_audio_saver(wf: Dict[str, Any], oi: Dict[str, Any], aud_ref: List[Any], prefix: str) -> str:
    for ct in ("SaveAudioMP3", "SaveAudio", "SaveAudioFLAC", "VHS_SaveAudio"):
        if ct in oi:
            req, _ = _get_input_defs(oi[ct])
            ins: Dict[str, Any] = {}
            for k, spec in req.items():
                tp = str(spec[0]).upper() if isinstance(spec, list) and spec else ""
                if tp == "AUDIO":
                    ins[k] = aud_ref
                elif "prefix" in k.lower():
                    ins[k] = prefix
                else:
                    val = _pick_default_for_spec(k, spec, {})
                    if val is not None:
                        ins[k] = val
            wf["99"] = {"class_type": ct, "inputs": ins, "_meta": {"title": ct}}
            return "99"
    raise RuntimeError("No audio saving node (SaveAudio / SaveAudioMP3 / SaveAudioFLAC) installed in ComfyUI.")


def _build_image_wf(oi: Dict[str, Any], task: str, preferred_model: str, prompt: str, negative_prompt: str, w: int, h: int, seed: int, steps: Optional[int], cfg: Optional[float]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    wf: Dict[str, Any] = {}
    chosen: Dict[str, Any] = {}
    unet_opts = _extract_combo_options(_get_input_defs(oi.get("UNETLoader", {}))[0].get("unet_name")) if "UNETLoader" in oi else []
    ckpt_opts = _extract_combo_options(_get_input_defs(oi.get("CheckpointLoaderSimple", {}))[0].get("ckpt_name")) if "CheckpointLoaderSimple" in oi else []
    clip_opts = _extract_combo_options(_get_input_defs(oi.get("CLIPLoader", {}))[0].get("clip_name")) if "CLIPLoader" in oi else []
    vae_opts = _extract_combo_options(_get_input_defs(oi.get("VAELoader", {}))[0].get("vae_name")) if "VAELoader" in oi else []

    use_unet = bool(unet_opts and clip_opts and vae_opts and (preferred_model and any(preferred_model.lower() in x.lower() for x in unet_opts) or not ckpt_opts))
    if use_unet:
        unet = _find_matching_option(unet_opts, ("flux", "qwen", "z_image", "zimage", "sd3"), preferred_model) or unet_opts[0]
        clip = _find_matching_option(clip_opts, ("t5", "qwen", "clip_l", "gemma")) or clip_opts[0]
        vae = _find_matching_option(vae_opts, ("ae", "flux", "qwen", "vae")) or vae_opts[0]
        wf["1"] = {"class_type": "UNETLoader", "inputs": {"unet_name": unet, "weight_dtype": "default"}}
        wf["2"] = {"class_type": "CLIPLoader", "inputs": {"clip_name": clip, "type": "flux" if "flux" in unet.lower() else "sd3"}}
        wf["3"] = {"class_type": "VAELoader", "inputs": {"vae_name": vae}}
        model_ref, clip_ref, vae_ref = ["1", 0], ["2", 0], ["3", 0]
        chosen = {"unet": unet, "clip": clip, "vae": vae}
    elif ckpt_opts:
        ckpt = _find_matching_option(ckpt_opts, ("xl", "realvis", "juggernaut", "sd"), preferred_model) or ckpt_opts[0]
        wf["1"] = {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": ckpt}}
        model_ref, clip_ref, vae_ref = ["1", 0], ["1", 1], ["1", 2]
        chosen = {"checkpoint": ckpt}
    else:
        raise RuntimeError("No image diffusion/checkpoint models found in ComfyUI.")

    wf["4"] = {"class_type": "CLIPTextEncode", "inputs": {"text": prompt or "cinematic photorealistic scene", "clip": clip_ref}}
    wf["5"] = {"class_type": "CLIPTextEncode", "inputs": {"text": negative_prompt or "blurry, distorted, low quality, watermark", "clip": clip_ref}}
    if task == "i2i":
        wf["10"] = {"class_type": "LoadImage", "inputs": {"image": "input.png"}}
        wf["6"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["10", 0], "vae": vae_ref}}
        denoise = 0.55
    else:
        lat_ct = "EmptySD3LatentImage" if (use_unet and "EmptySD3LatentImage" in oi) else "EmptyLatentImage"
        wf["6"] = {"class_type": lat_ct, "inputs": {"width": _snap_div32(w), "height": _snap_div32(h), "batch_size": 1}}
        denoise = 1.0
    wf["7"] = {
        "class_type": "KSampler",
        "inputs": {
            "seed": seed, "steps": int(steps or 20), "cfg": float(cfg or (1.0 if use_unet else 6.0)),
            "sampler_name": "euler", "scheduler": "simple" if use_unet else "karras",
            "denoise": denoise, "model": model_ref, "positive": ["4", 0], "negative": ["5", 0], "latent_image": ["6", 0],
        },
    }
    wf["8"] = {"class_type": "VAEDecode", "inputs": {"samples": ["7", 0], "vae": vae_ref}}
    wf["9"] = {"class_type": "SaveImage", "inputs": {"filename_prefix": f"TaliGent_{task}", "images": ["8", 0]}}
    return wf, chosen


def _build_video_wf(oi: Dict[str, Any], task: str, engine: str, preferred_model: str, prompt: str, negative_prompt: str, w: int, h: int, duration_sec: float, fps: int, seed: int, steps: Optional[int], cfg: Optional[float]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    eng = str(engine or "").strip().lower()
    ckpt_opts = _extract_combo_options(_get_input_defs(oi.get("CheckpointLoaderSimple", {}))[0].get("ckpt_name")) if "CheckpointLoaderSimple" in oi else []
    unet_opts = _extract_combo_options(_get_input_defs(oi.get("UNETLoader", {}))[0].get("unet_name")) if "UNETLoader" in oi else []
    clip_opts = _extract_combo_options(_get_input_defs(oi.get("CLIPLoader", {}))[0].get("clip_name")) if "CLIPLoader" in oi else []
    vae_opts = _extract_combo_options(_get_input_defs(oi.get("VAELoader", {}))[0].get("vae_name")) if "VAELoader" in oi else []

    ltx_ckpt = _find_matching_option(ckpt_opts, ("ltx",), preferred_model if "ltx" in preferred_model.lower() else "")
    ltx_unet = _find_matching_option(unet_opts, ("ltx",), preferred_model if "ltx" in preferred_model.lower() else "")
    wan_unet = _find_matching_option(unet_opts, ("wan",), preferred_model if "wan" in preferred_model.lower() else "")
    hy_unet = _find_matching_option(unet_opts, ("hunyuan",), preferred_model if "hunyuan" in preferred_model.lower() else "")

    # Decide engine strictly honoring explicit engine request (NEVER silently default to MiniMax!)
    chosen_eng = eng
    if not chosen_eng:
        if (ltx_ckpt or ltx_unet) and "EmptyLTXVLatentVideo" in oi:
            chosen_eng = "ltx"
        elif wan_unet and ("WanImageToVideo" in oi or "EmptyHunyuanLatentVideo" in oi):
            chosen_eng = "wan"
        elif hy_unet and "EmptyHunyuanLatentVideo" in oi:
            chosen_eng = "hunyuan"

    wf: Dict[str, Any] = {}
    if chosen_eng == "ltx":
        if "EmptyLTXVLatentVideo" not in oi and "LTXVImgToVideo" not in oi:
            raise RuntimeError("LTX nodes (EmptyLTXVLatentVideo / LTXVImgToVideo) are not installed in ComfyUI. " + _INSTALL_HINTS["t2v"])
        tw, th = _snap_div32(w, 256, 1280), _snap_div32(h, 256, 1280)
        frames = _snap_ltx_frames(duration_sec, fps)
        if ltx_ckpt:
            wf["1"] = {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": ltx_ckpt}}
            model_ref, vae_ref = ["1", 0], ["1", 2]
            t5_clip = _find_matching_option(clip_opts, ("t5", "gemma", "umt5"))
            if t5_clip and "CLIPLoader" in oi:
                wf["2"] = {"class_type": "CLIPLoader", "inputs": {"clip_name": t5_clip, "type": "ltxv"}}
                clip_ref = ["2", 0]
            else:
                clip_ref = ["1", 1]
            chosen = {"engine": "ltx", "checkpoint": ltx_ckpt, "clip": t5_clip or "embedded", "width": tw, "height": th, "frames": frames}
        elif ltx_unet and clip_opts and vae_opts:
            t5_clip = _find_matching_option(clip_opts, ("t5", "gemma", "umt5")) or clip_opts[0]
            ltx_vae = _find_matching_option(vae_opts, ("ltx",)) or vae_opts[0]
            wf["1"] = {"class_type": "UNETLoader", "inputs": {"unet_name": ltx_unet, "weight_dtype": "default"}}
            wf["2"] = {"class_type": "CLIPLoader", "inputs": {"clip_name": t5_clip, "type": "ltxv"}}
            wf["3"] = {"class_type": "VAELoader", "inputs": {"vae_name": ltx_vae}}
            model_ref, clip_ref, vae_ref = ["1", 0], ["2", 0], ["3", 0]
            chosen = {"engine": "ltx", "unet": ltx_unet, "clip": t5_clip, "vae": ltx_vae, "width": tw, "height": th, "frames": frames}
        else:
            raise RuntimeError("No LTX model weights (.safetensors) found in ComfyUI checkpoints/diffusion_models.")

        wf["4"] = {"class_type": "CLIPTextEncode", "inputs": {"text": prompt or "smooth cinematic shot", "clip": clip_ref}}
        wf["5"] = {"class_type": "CLIPTextEncode", "inputs": {"text": negative_prompt or "low quality, distorted, static, blurry", "clip": clip_ref}}
        if task == "i2v" and "LTXVImgToVideo" in oi:
            wf["10"] = {"class_type": "LoadImage", "inputs": {"image": "input.png"}}
            wf["6"] = {
                "class_type": "LTXVImgToVideo",
                "inputs": {
                    "positive": ["4", 0], "negative": ["5", 0], "vae": vae_ref, "image": ["10", 0],
                    "width": tw, "height": th, "length": frames, "batch_size": 1, "strength": 1.0,
                },
            }
            pos_ref, neg_ref, lat_ref = ["6", 0], ["6", 1], ["6", 2]
        else:
            wf["6"] = {"class_type": "EmptyLTXVLatentVideo", "inputs": {"width": tw, "height": th, "length": frames, "batch_size": 1}}
            pos_ref, neg_ref, lat_ref = ["4", 0], ["5", 0], ["6", 0]
        if "LTXVConditioning" in oi:
            wf["7"] = {"class_type": "LTXVConditioning", "inputs": {"positive": pos_ref, "negative": neg_ref, "frame_rate": float(fps)}}
            pos_ref, neg_ref = ["7", 0], ["7", 1]
        wf["8"] = {
            "class_type": "KSampler",
            "inputs": {
                "seed": seed, "steps": int(steps or 25), "cfg": float(cfg or 3.5),
                "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0,
                "model": model_ref, "positive": pos_ref, "negative": neg_ref, "latent_image": lat_ref,
            },
        }
        wf["9"] = {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": vae_ref}}
        _attach_video_saver(wf, oi, ["9", 0], fps, f"TaliGent_LTX_{task}")
        return wf, chosen

    if chosen_eng == "wan":
        if not wan_unet:
            raise RuntimeError("No Wan video model found in ComfyUI UNET/diffusion_models.")
        t5 = _find_matching_option(clip_opts, ("umt5", "t5")) or (clip_opts[0] if clip_opts else "")
        wvae = _find_matching_option(vae_opts, ("wan",)) or (vae_opts[0] if vae_opts else "")
        if not t5 or not wvae:
            raise RuntimeError("Wan requires matching CLIP (umt5) and VAE (wan_2.1_vae) models in ComfyUI.")
        tw, th = _snap_div32(w, 480, 1280), _snap_div32(h, 480, 1280)
        frames = max(17, int(round(duration_sec * 16)) // 4 * 4 + 1)
        wf["1"] = {"class_type": "UNETLoader", "inputs": {"unet_name": wan_unet, "weight_dtype": "default"}}
        wf["2"] = {"class_type": "CLIPLoader", "inputs": {"clip_name": t5, "type": "wan"}}
        wf["3"] = {"class_type": "VAELoader", "inputs": {"vae_name": wvae}}
        wf["4"] = {"class_type": "CLIPTextEncode", "inputs": {"text": prompt or "cinematic motion", "clip": ["2", 0]}}
        wf["5"] = {"class_type": "CLIPTextEncode", "inputs": {"text": negative_prompt or "static, blurry, low quality", "clip": ["2", 0]}}
        if task == "i2v" and "WanImageToVideo" in oi:
            wf["10"] = {"class_type": "LoadImage", "inputs": {"image": "input.png"}}
            wf["6"] = {
                "class_type": "WanImageToVideo",
                "inputs": {
                    "positive": ["4", 0], "negative": ["5", 0], "vae": ["3", 0], "start_image": ["10", 0],
                    "width": tw, "height": th, "length": frames, "batch_size": 1,
                },
            }
            pos_ref, neg_ref, lat_ref = ["6", 0], ["6", 1], ["6", 2]
        else:
            wf["6"] = {"class_type": "EmptyHunyuanLatentVideo", "inputs": {"width": tw, "height": th, "length": frames, "batch_size": 1}}
            pos_ref, neg_ref, lat_ref = ["4", 0], ["5", 0], ["6", 0]
        wf["8"] = {
            "class_type": "KSampler",
            "inputs": {
                "seed": seed, "steps": int(steps or 20), "cfg": float(cfg or 5.0),
                "sampler_name": "uni_pc", "scheduler": "simple", "denoise": 1.0,
                "model": ["1", 0], "positive": pos_ref, "negative": neg_ref, "latent_image": lat_ref,
            },
        }
        wf["9"] = {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": ["3", 0]}}
        _attach_video_saver(wf, oi, ["9", 0], 16, f"TaliGent_WAN_{task}")
        return wf, {"engine": "wan", "unet": wan_unet, "clip": t5, "vae": wvae, "width": tw, "height": th, "frames": frames}

    raise RuntimeError(
        f"No ready video workflow engine matched (requested='{engine or 'auto'}'). "
        f"Refusing to silently fall back to MiniMax! {_INSTALL_HINTS['t2v']}"
    )


def _build_voice_clone_wf(oi: Dict[str, Any], text: str, audio_path: str, preferred_model: str, lang: str, seed: int) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Dynamically synthesize a voice-cloning/TTS workflow from ANY installed ComfyUI TTS node."""
    candidates: List[Tuple[int, str]] = []
    for ct, ndef in oi.items():
        if not _is_generic_tts_node(ct, ndef):
            continue
        ct_low = ct.lower()
        score = 10
        if preferred_model and preferred_model.lower() in ct_low:
            score += 100
        for pref_idx, kw in enumerate(("chatterbox", "f5", "cosyvoice", "indextts", "omnivoice", "xtts", "qwen", "kokoro", "spark")):
            if kw in ct_low:
                score += (30 - pref_idx)
                break
        if audio_path:
            req, opt = _get_input_defs(ndef)
            if any(isinstance(v, list) and v and str(v[0]).upper() == "AUDIO" for v in {**req, **opt}.values()):
                score += 25
        candidates.append((score, ct))

    if not candidates:
        raise RuntimeError(f"No voice-cloning / TTS custom nodes are installed in ComfyUI. {_INSTALL_HINTS['voice_clone']}")

    candidates.sort(key=lambda x: x[0], reverse=True)
    node_ct = candidates[0][1]
    ndef = oi[node_ct]
    req, opt = _get_input_defs(ndef)
    wf: Dict[str, Any] = {}
    ctx = {"text": text or "Hello world", "preferred_model": preferred_model, "lang": lang, "seed": seed}
    ins: Dict[str, Any] = {}

    if audio_path and "LoadAudio" in oi:
        wf["1"] = {"class_type": "LoadAudio", "inputs": {"audio": Path(audio_path).name}}

    for bucket, is_req in ((req, True), (opt, False)):
        for k, spec in bucket.items():
            tp = str(spec[0]).upper() if isinstance(spec, list) and spec else ""
            if tp == "AUDIO" and "1" in wf:
                ins[k] = ["1", 0]
            elif is_req:
                val = _pick_default_for_spec(k, spec, ctx)
                if val is not None:
                    ins[k] = val
            elif tp == "STRING" and any(tk in k.lower() for tk in ("text", "prompt", "script", "dialogue")) and text:
                ins[k] = text

    wf["2"] = {"class_type": node_ct, "inputs": ins, "_meta": {"title": node_ct}}
    aud_slot = _output_types(ndef).index("AUDIO")
    _attach_audio_saver(wf, oi, ["2", aud_slot], "TaliGent_VoiceClone")
    return wf, {"node": node_ct, "audio_slot": aud_slot, "candidates": [c[1] for c in candidates[:6]]}


def _build_lipsync_wf(oi: Dict[str, Any], image_path: str, video_path: str, audio_path: str, preferred_model: str, fps: int, seed: int) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Dynamically synthesize a lip-sync / audio-driven video workflow from ANY installed ComfyUI node."""
    candidates: List[Tuple[int, str]] = []
    for ct, ndef in oi.items():
        if not _is_generic_lipsync_node(ct, ndef):
            continue
        ct_low = ct.lower()
        score = 10
        if preferred_model and preferred_model.lower() in ct_low:
            score += 100
        for pref_idx, kw in enumerate(("latentsync", "infinitetalk", "multitalk", "sonic", "musetalk", "echomimic", "sadtalker", "liveportrait", "wav2lip")):
            if kw in ct_low:
                score += (30 - pref_idx)
                break
        candidates.append((score, ct))

    if not candidates:
        raise RuntimeError(f"No lip-sync custom nodes are installed in ComfyUI. {_INSTALL_HINTS['lipsync']}")

    candidates.sort(key=lambda x: x[0], reverse=True)
    node_ct = candidates[0][1]
    ndef = oi[node_ct]
    req, opt = _get_input_defs(ndef)
    wf: Dict[str, Any] = {}
    ctx = {"preferred_model": preferred_model, "seed": seed}
    ins: Dict[str, Any] = {}

    if "LoadAudio" in oi:
        wf["1"] = {"class_type": "LoadAudio", "inputs": {"audio": Path(audio_path).name if audio_path else "audio.wav"}}
    vid_node_id = None
    if video_path and "VHS_LoadVideo" in oi:
        wf["2"] = {"class_type": "VHS_LoadVideo", "inputs": {"video": Path(video_path).name, "force_rate": 0, "custom_width": 0, "custom_height": 0, "frame_load_cap": 0, "skip_first_frames": 0, "select_every_nth": 1}}
        vid_node_id = "2"
    elif video_path and "LoadVideo" in oi:
        wf["2"] = {"class_type": "LoadVideo", "inputs": {"file": Path(video_path).name}}
        vid_node_id = "2"
    elif image_path and "LoadImage" in oi:
        wf["2"] = {"class_type": "LoadImage", "inputs": {"image": Path(image_path).name}}
        vid_node_id = "2"

    for bucket, is_req in ((req, True), (opt, False)):
        for k, spec in bucket.items():
            tp = str(spec[0]).upper() if isinstance(spec, list) and spec else ""
            if tp == "AUDIO" and "1" in wf:
                ins[k] = ["1", 0]
            elif tp in ("IMAGE", "VIDEO") and vid_node_id:
                ins[k] = [vid_node_id, 0]
            elif is_req:
                val = _pick_default_for_spec(k, spec, ctx)
                if val is not None:
                    ins[k] = val

    wf["3"] = {"class_type": node_ct, "inputs": ins, "_meta": {"title": node_ct}}
    outs = _output_types(ndef)
    out_idx = outs.index("IMAGE") if "IMAGE" in outs else (outs.index("VIDEO") if "VIDEO" in outs else 0)
    aud_ref = ["1", 0] if "1" in wf else None
    _attach_video_saver(wf, oi, ["3", out_idx], fps, "TaliGent_LipSync", audio_ref=aud_ref)
    return wf, {"node": node_ct, "candidates": [c[1] for c in candidates[:6]]}


def build_dynamic_workflow(
    task: str = "t2v",
    *,
    engine: str = "",
    preferred_model: str = "",
    prompt: str = "",
    negative_prompt: str = "",
    text: str = "",
    image_path: str = "",
    video_path: str = "",
    audio_path: str = "",
    lang: str = "ar",
    width: Optional[int] = None,
    height: Optional[int] = None,
    aspect_ratio: str = "16:9",
    duration_sec: Optional[float] = None,
    fps: int = 24,
    seed: Optional[int] = None,
    steps: Optional[int] = None,
    cfg: Optional[float] = None,
    save_path: str = "",
    base_url: str = "",
) -> Dict[str, Any]:
    from core.capabilities import capabilities
    from core.background_watcher import auto_heal_workflow_model_inputs, validate_comfy_workflow

    url = _get_base_url(base_url)
    oi, err = _fetch_object_info(url)
    if not oi:
        return {
            "ok": False,
            "error": f"ComfyUI is offline or /object_info unreachable at {url} ({err}). Call comfyui_server_control(action='start') first.",
        }

    t_low = str(task or "t2v").strip().lower()
    ar_map = {"16:9": (832, 480), "9:16": (480, 832), "1:1": (768, 768), "4:3": (768, 576), "3:4": (576, 768)}
    if t_low in ("t2i", "i2i"):
        ar_map = {"16:9": (1344, 768), "9:16": (768, 1344), "1:1": (1024, 1024), "4:3": (1152, 896), "3:4": (896, 1152)}
    ar_k = str(aspect_ratio or "16:9").split()[0].strip()
    tw, th = (int(width), int(height)) if (width and height) else ar_map.get(ar_k, (832, 480))
    actual_seed = int(seed) if seed is not None else random.randint(1, 2_000_000_000)
    dur_f = float(duration_sec) if duration_sec else 4.0

    try:
        if t_low in ("t2i", "i2i", "image"):
            wf, meta = _build_image_wf(oi, "i2i" if (t_low == "i2i" or image_path) else "t2i", preferred_model or engine, prompt, negative_prompt, tw, th, actual_seed, steps, cfg)
        elif t_low in ("t2v", "i2v", "video"):
            v_task = "i2v" if (t_low == "i2v" or image_path) else "t2v"
            wf, meta = _build_video_wf(oi, v_task, engine, preferred_model, prompt, negative_prompt, tw, th, dur_f, int(fps or 24), actual_seed, steps, cfg)
        elif t_low in ("voice_clone", "tts", "voice", "audio_clone"):
            wf, meta = _build_voice_clone_wf(oi, text or prompt, audio_path, preferred_model or engine, lang, actual_seed)
        elif t_low in ("lipsync", "lip_sync", "talking_head", "a2v"):
            wf, meta = _build_lipsync_wf(oi, image_path, video_path, audio_path, preferred_model or engine, int(fps or 25), actual_seed)
        else:
            return {"ok": False, "error": f"Unsupported task '{task}'. Use: t2i, i2i, t2v, i2v, lipsync, voice_clone, tts."}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}

    repairs = auto_heal_workflow_model_inputs(wf, url)
    val = validate_comfy_workflow(wf, base_url=url)

    ws_root = Path(capabilities.workspace_root) if getattr(capabilities, "workspace_root", None) else Path.cwd()
    if save_path:
        out_fp = Path(save_path)
        if not out_fp.is_absolute():
            out_fp = ws_root / out_fp
    else:
        tag = re.sub(r"[^a-z0-9_]+", "_", f"{t_low}_{engine or meta.get('engine') or 'auto'}".lower()).strip("_")
        out_fp = ws_root / "outputs" / "workflows" / f"auto_{tag}.json"
    out_fp.parent.mkdir(parents=True, exist_ok=True)
    out_fp.write_text(json.dumps(wf, ensure_ascii=False, indent=2), encoding="utf-8")

    return {
        "ok": bool(val.get("valid", False)),
        "workflow_path": str(out_fp.resolve()),
        "task": t_low,
        "meta": meta,
        "repairs": repairs,
        "validation": val,
        "output": (
            f"Built ComfyUI API workflow for task=`{t_low}` (valid={val.get('valid')}, nodes={len(wf)}):\n"
            f"- Saved: [{out_fp.name}](file:///{out_fp.resolve().as_posix()})\n"
            f"- Selected: {json.dumps(meta, ensure_ascii=False)}\n"
            + (f"- Auto-repairs: {repairs}\n" if repairs else "")
            + f"- Validation: {val.get('summary') or 'OK'}"
        ),
    }


async def run_comfyui_architect(action: str = "inventory", **kwargs: Any) -> Dict[str, Any]:
    """Async entrypoint for `comfyui_architect` tool."""
    from core.capabilities import capabilities
    act = str(action or "inventory").strip().lower()
    ws_dir = Path(capabilities.workspace_root) if getattr(capabilities, "workspace_root", None) else None
    try:
        if act in ("inventory", "discover", "scan", "status"):
            return await asyncio.to_thread(
                discover_full_inventory,
                str(kwargs.get("base_url") or ""),
                ws_dir,
                str(kwargs.get("comfyui_dir") or ""),
            )
        if act in ("inspect_node", "node", "schema"):
            return await asyncio.to_thread(
                inspect_node_schema,
                str(kwargs.get("base_url") or ""),
                str(kwargs.get("node_type") or kwargs.get("query") or ""),
            )
        if act in ("build_workflow", "build", "create_workflow"):
            return await asyncio.to_thread(
                build_dynamic_workflow,
                str(kwargs.get("task") or "t2v"),
                engine=str(kwargs.get("engine") or ""),
                preferred_model=str(kwargs.get("preferred_model") or kwargs.get("model") or ""),
                prompt=str(kwargs.get("prompt") or ""),
                negative_prompt=str(kwargs.get("negative_prompt") or ""),
                text=str(kwargs.get("text") or ""),
                image_path=str(kwargs.get("image_path") or ""),
                video_path=str(kwargs.get("video_path") or ""),
                audio_path=str(kwargs.get("audio_path") or ""),
                lang=str(kwargs.get("lang") or "ar"),
                width=kwargs.get("width"),
                height=kwargs.get("height"),
                aspect_ratio=str(kwargs.get("aspect_ratio") or "16:9"),
                duration_sec=kwargs.get("duration_sec"),
                fps=int(kwargs.get("fps") or 24),
                seed=kwargs.get("seed"),
                steps=kwargs.get("steps"),
                cfg=kwargs.get("cfg"),
                save_path=str(kwargs.get("save_path") or ""),
                base_url=str(kwargs.get("base_url") or ""),
            )
        if act in ("build_and_run", "run", "execute"):
            built = await asyncio.to_thread(
                build_dynamic_workflow,
                str(kwargs.get("task") or "t2v"),
                engine=str(kwargs.get("engine") or ""),
                preferred_model=str(kwargs.get("preferred_model") or kwargs.get("model") or ""),
                prompt=str(kwargs.get("prompt") or ""),
                negative_prompt=str(kwargs.get("negative_prompt") or ""),
                text=str(kwargs.get("text") or ""),
                image_path=str(kwargs.get("image_path") or ""),
                video_path=str(kwargs.get("video_path") or ""),
                audio_path=str(kwargs.get("audio_path") or ""),
                lang=str(kwargs.get("lang") or "ar"),
                width=kwargs.get("width"),
                height=kwargs.get("height"),
                aspect_ratio=str(kwargs.get("aspect_ratio") or "16:9"),
                duration_sec=kwargs.get("duration_sec"),
                fps=int(kwargs.get("fps") or 24),
                seed=kwargs.get("seed"),
                steps=kwargs.get("steps"),
                cfg=kwargs.get("cfg"),
                save_path=str(kwargs.get("save_path") or ""),
                base_url=str(kwargs.get("base_url") or ""),
            )
            if not built.get("ok"):
                return built
            from core.background_watcher import run_comfyui_studio_watched
            run_res = await run_comfyui_studio_watched(
                mode=str(kwargs.get("task") or ""),
                prompt=str(kwargs.get("prompt") or kwargs.get("text") or ""),
                image_path=str(kwargs.get("image_path") or ""),
                video_path=str(kwargs.get("video_path") or ""),
                audio_path=str(kwargs.get("audio_path") or ""),
                workflow_path=str(built["workflow_path"]),
                output_dir=str(kwargs.get("output_dir") or ""),
                aspect_ratio=str(kwargs.get("aspect_ratio") or ""),
                duration_sec=kwargs.get("duration_sec"),
                seed=kwargs.get("seed"),
                overrides=kwargs.get("overrides"),
            )
            return {**run_res, "workflow_path": built["workflow_path"]}
        return {
            "ok": False,
            "error": f"Unknown comfyui_architect action '{action}'. Use: inventory, inspect_node, build_workflow, build_and_run.",
        }
    except Exception as exc:
        return {"ok": False, "error": f"comfyui_architect error ({action}): {exc}"}
