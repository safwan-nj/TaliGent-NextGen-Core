"""
TaliGent Voice Studio — Standard MCP (Model Context Protocol) Stdio Server.

Allows external AI assistants (Claude Desktop, Antigravity, Cursor, Gemini CLI, etc.)
to discover voices and synthesize speech directly via Edge TTS, ElevenLabs, or Local XTTS Voice Cloning.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

STUDIO_DIR = Path(__file__).resolve().parent
if str(STUDIO_DIR) not in sys.path:
    sys.path.insert(0, str(STUDIO_DIR))

from server import (
    check_health,
    ensure_dirs,
    get_edge_voices,
    get_eleven_voices,
    list_clone_samples,
    run_synthesis,
)


TOOLS: List[Dict[str, Any]] = [
    {
        "name": "synthesize_speech",
        "description": (
            "Convert text to spoken audio (.mp3 or .wav) using TaliGent Voice Studio "
            "(supports Edge TTS, ElevenLabs HD, and local XTTS v2 Voice Cloning with automatic GPU CUDA -> CPU fallback)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Spoken script text to synthesize (or omit when passing 'segments')."},
                "segments": {
                    "type": "array",
                    "description": (
                        "Optional ordered list of scene/script segments [{id, text, lang}] (or strings). "
                        "Generates all scenes in ONE model load and returns exact start_sec/end_sec/duration_sec timestamps per segment for video sync!"
                    ),
                    "items": {
                        "type": "object",
                        "properties": {
                            "id": {"type": "string"},
                            "text": {"type": "string"},
                            "lang": {"type": "string"},
                        },
                        "required": ["text"],
                    },
                },
                "engine": {
                    "type": "string",
                    "enum": ["edge", "elevenlabs", "clone"],
                    "description": "TTS engine (default: edge).",
                },
                "voice": {
                    "type": "string",
                    "description": "Voice ID (Edge/ElevenLabs), clone sample filename, or full absolute path to a .wav speaker reference file.",
                },
                "lang": {"type": "string", "description": "Language code for voice cloning (ar, en, de, fr, es, tr)."},
                "rate": {"type": "integer", "description": "Edge TTS speed percentage (-50 to +100)."},
                "pitch": {"type": "integer", "description": "Edge TTS pitch shift in Hz (-50 to +50)."},
                "speed": {"type": "number", "description": "Speech speed multiplier (ElevenLabs/Clone)."},
                "temperature": {"type": "number", "description": "XTTS clone temperature (0.05 to 1.0)."},
                "device": {
                    "type": "string",
                    "enum": ["auto", "cuda", "cpu"],
                    "description": "Execution hardware for local cloning ('auto' uses GPU CUDA if available else CPU).",
                },
                "output_path": {
                    "type": "string",
                    "description": "Optional destination file path where the synthesized audio will also be copied.",
                },
            },
        },
    },
    {
        "name": "list_voices",
        "description": "List available voices or reference samples for 'edge', 'elevenlabs', or 'clone'.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "engine": {
                    "type": "string",
                    "enum": ["edge", "elevenlabs", "clone"],
                    "description": "Voice engine (default: edge).",
                },
                "language": {
                    "type": "string",
                    "description": "Optional language prefix filter (e.g. 'ar', 'en', 'de').",
                },
                "refresh": {
                    "type": "boolean",
                    "description": "Force live fetch from Edge/ElevenLabs API.",
                },
            },
        },
    },
    {
        "name": "voice_studio_health",
        "description": "Inspect engine readiness (Edge TTS, ElevenLabs key, XTTS cloning, and CUDA GPU vs CPU availability).",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


def _tool_result(payload: Any, is_error: bool = False) -> Dict[str, Any]:
    text = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False, indent=2)
    return {
        "content": [{"type": "text", "text": text}],
        "isError": is_error,
    }


def handle_tool_call(name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    try:
        if name == "voice_studio_health":
            return _tool_result(check_health())

        if name == "list_voices":
            engine = str(args.get("engine") or "edge").strip().lower()
            lang_q = str(args.get("language") or "").strip().lower()
            refresh = bool(args.get("refresh", False))
            if engine == "edge":
                voices, err = get_edge_voices(refresh=refresh)
                if err:
                    return _tool_result(err, is_error=True)
            elif engine == "elevenlabs":
                voices, err = get_eleven_voices(refresh=refresh)
                if err:
                    return _tool_result(err, is_error=True)
            elif engine == "clone":
                voices = list_clone_samples()
            else:
                return _tool_result(f"Unsupported engine '{engine}'", is_error=True)

            if lang_q:
                voices = [
                    v for v in voices
                    if lang_q in str(v.get("locale") or v.get("accent") or v.get("description") or v.get("id") or "").lower()
                ]
            return _tool_result({"ok": True, "engine": engine, "count": len(voices), "voices": voices[:150]})

        if name == "synthesize_speech":
            item = run_synthesis(args)
            return _tool_result({
                "ok": True,
                "audio_path": item.get("output_path") or item.get("audio_path"),
                "studio_audio_path": item.get("audio_path"),
                "audio_url": f"http://127.0.0.1:4350{item['audio_url']}",
                "engine": item["engine"],
                "voice": item["voice_id"],
                "size_bytes": item["size_bytes"],
                "duration_ms": item["duration_ms"],
                "audio_duration_sec": item.get("audio_duration_sec"),
                "segment_timings": item.get("segment_timings"),
                "device_used": (item.get("params") or {}).get("device"),
            })

        return _tool_result(f"Unknown tool: {name}", is_error=True)
    except Exception as exc:
        return _tool_result(f"Error executing {name}: {exc}", is_error=True)


def handle_rpc(msg: Dict[str, Any]) -> Dict[str, Any] | None:
    req_id = msg.get("id")
    method = str(msg.get("method") or "")
    params = msg.get("params") if isinstance(msg.get("params"), dict) else {}

    if method == "notifications/initialized" or (req_id is None and method.startswith("notifications/")):
        return None

    if method == "initialize":
        result = {
            "protocolVersion": "2024-11-05",
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "taligent-voice-studio", "version": "1.0.0"},
        }
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        t_name = str(params.get("name") or "")
        t_args = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
        result = handle_tool_call(t_name, t_args)
    else:
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }

    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def main() -> int:
    ensure_dirs()
    try:
        sys.stdin.reconfigure(encoding="utf-8", errors="replace")
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    for line in sys.stdin:
        raw = line.strip()
        if not raw:
            continue
        try:
            msg = json.loads(raw)
        except Exception as exc:
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"Parse error: {exc}"}}
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
            continue

        if not isinstance(msg, dict):
            continue
        reply = handle_rpc(msg)
        if reply is not None:
            sys.stdout.write(json.dumps(reply, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
