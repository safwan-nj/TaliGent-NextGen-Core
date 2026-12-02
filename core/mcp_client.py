"""
Zero-Dependency MCP (Model Context Protocol) Stdio & HTTP Client Runtime.

Automatically discovers:
  1. Built-in Voice Studio MCP server (`voice_studio/mcp_server.py`), unless explicitly disabled.
  2. Any enabled stdio or HTTP/SSE MCP servers configured in `data/integrations_config.json`.

Provides `mcp_client_manager` singleton for:
  - Live tool discovery (`tools/list`)
  - OpenAI function schema generation (`mcp__<server>__<tool>`)
  - Synchronous/thread-offloaded tool execution (`tools/call`)
  - Mid-session hot-reload without restarting TaliGent
"""

from __future__ import annotations

import json
import logging
import os
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from core.integrations import integrations_manager
from core.paths import build_isolated_subprocess_env

logger = logging.getLogger("MCPClient")
REPO_ROOT = Path(__file__).resolve().parent.parent


def _safe_ident(raw: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_]+", "_", str(raw or "").strip()).strip("_")
    return cleaned or "mcp"


def _resolve_command_and_args(command: str, args: List[str]) -> Tuple[str, List[str]]:
    cmd = str(command or "").strip()
    if cmd.lower() in ("python", "python.exe", "python3", "python3.exe"):
        cmd = sys.executable
    resolved_args: List[str] = []
    for a in (args or []):
        s = str(a)
        if s and not os.path.isabs(s) and (s.endswith(".py") or "/" in s or "\\" in s):
            cand = REPO_ROOT / s
            if cand.exists():
                s = str(cand)
        resolved_args.append(s)
    return cmd, resolved_args


class _StdioMCPConnection:
    """Thread-safe persistent stdio JSON-RPC 2.0 client for one MCP server."""

    def __init__(self, spec: Dict[str, Any]) -> None:
        self.spec = dict(spec)
        self.name = str(spec.get("name") or "mcp")
        self._io_lock = threading.Lock()
        self._cond = threading.Condition()
        self._proc: Optional[subprocess.Popen] = None
        self._responses: Dict[Any, Dict[str, Any]] = {}
        self._req_id = 0
        self._initialized = False

    def is_alive(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def close(self) -> None:
        proc = self._proc
        self._proc = None
        self._initialized = False
        if proc is not None:
            try:
                if proc.stdin:
                    proc.stdin.close()
            except Exception:
                pass
            try:
                proc.terminate()
                proc.wait(timeout=2.0)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
        with self._cond:
            self._responses.clear()
            self._cond.notify_all()

    def _reader_loop(self, proc: subprocess.Popen) -> None:
        stdout = proc.stdout
        if not stdout:
            return
        try:
            for line in stdout:
                raw = (line or "").strip()
                if not raw:
                    continue
                try:
                    obj = json.loads(raw)
                except Exception:
                    # Ignore stray non-JSON banner lines
                    continue
                if isinstance(obj, dict) and "id" in obj and obj["id"] is not None:
                    with self._cond:
                        self._responses[obj["id"]] = obj
                        self._cond.notify_all()
        except Exception as exc:
            logger.debug(f"MCP '{self.name}' stdout reader exited: {exc}")
        finally:
            with self._cond:
                self._cond.notify_all()

    def _spawn(self) -> None:
        self.close()
        cmd, args = _resolve_command_and_args(
            str(self.spec.get("command") or ""),
            list(self.spec.get("args") or []),
        )
        if not cmd:
            raise RuntimeError(f"MCP server '{self.name}' has no command configured.")

        env = build_isolated_subprocess_env(target_python=None, strip_runtime=False)
        existing_pp = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = f"{REPO_ROOT}{os.pathsep}{existing_pp}" if existing_pp else str(REPO_ROOT)
        if isinstance(self.spec.get("env"), dict):
            for k, v in self.spec["env"].items():
                env[str(k)] = str(v)

        popen_kw: Dict[str, Any] = {
            "cwd": str(REPO_ROOT),
            "env": env,
            "stdin": subprocess.PIPE,
            "stdout": subprocess.PIPE,
            "stderr": subprocess.PIPE,
            "text": True,
            "encoding": "utf-8",
            "errors": "replace",
            "bufsize": 1,
        }
        if sys.platform == "win32":
            popen_kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

        self._proc = subprocess.Popen([cmd, *args], **popen_kw)
        self._responses = {}
        self._initialized = False
        threading.Thread(
            target=self._reader_loop,
            args=(self._proc,),
            daemon=True,
            name=f"MCPReader-{self.name}",
        ).start()

    def _send_notification(self, method: str, params: Optional[Dict[str, Any]] = None) -> None:
        if not self._proc or not self._proc.stdin:
            return
        payload = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            payload["params"] = params
        self._proc.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
        self._proc.stdin.flush()

    def _raw_rpc(self, method: str, params: Optional[Dict[str, Any]] = None, timeout: float = 20.0) -> Dict[str, Any]:
        if not self.is_alive() or not self._proc or not self._proc.stdin:
            raise RuntimeError(f"MCP stdio process '{self.name}' is not running.")
        self._req_id += 1
        rid = self._req_id
        req = {
            "jsonrpc": "2.0",
            "id": rid,
            "method": method,
            "params": params or {},
        }
        self._proc.stdin.write(json.dumps(req, ensure_ascii=False) + "\n")
        self._proc.stdin.flush()

        deadline = time.monotonic() + max(1.0, float(timeout))
        with self._cond:
            while rid not in self._responses:
                rem = deadline - time.monotonic()
                if rem <= 0:
                    raise TimeoutError(f"MCP '{self.name}' timed out on '{method}' after {timeout:.0f}s.")
                if not self.is_alive():
                    stderr_hint = ""
                    try:
                        if self._proc and self._proc.stderr:
                            stderr_hint = self._proc.stderr.read().strip()[:400]
                    except Exception:
                        pass
                    raise RuntimeError(f"MCP '{self.name}' exited unexpectedly. {stderr_hint}".strip())
                self._cond.wait(timeout=min(0.5, rem))
            return self._responses.pop(rid)

    def _ensure_ready(self) -> None:
        if self.is_alive() and self._initialized:
            return
        self._spawn()
        init_res = self._raw_rpc(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "taligent-nextgen", "version": "1.0.0"},
            },
            timeout=15.0,
        )
        if "error" in init_res:
            raise RuntimeError(f"MCP initialize error: {init_res['error']}")
        self._send_notification("notifications/initialized", {})
        self._initialized = True

    def rpc(self, method: str, params: Optional[Dict[str, Any]] = None, timeout: float = 60.0) -> Dict[str, Any]:
        with self._io_lock:
            for attempt in range(2):
                try:
                    self._ensure_ready()
                    res = self._raw_rpc(method, params, timeout=timeout)
                    if "error" in res:
                        raise RuntimeError(str(res["error"]))
                    return res.get("result") or {}
                except Exception:
                    self.close()
                    if attempt == 1:
                        raise
            return {}


class MCPClientManager:
    """Manages active MCP servers (built-in Voice Studio + user-configured stdio/HTTP servers)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._loaded = False
        self._specs: Dict[str, Dict[str, Any]] = {}
        self._stdio_conns: Dict[str, _StdioMCPConnection] = {}
        self._server_tools: Dict[str, List[Dict[str, Any]]] = {}
        self._prefixed_map: Dict[str, Tuple[str, str]] = {}
        self._bare_map: Dict[str, Tuple[str, str]] = {}

    def _load_server_specs(self) -> List[Dict[str, Any]]:
        cfg = integrations_manager.load_config()
        mcp_cfg = cfg.get("mcp") if isinstance(cfg.get("mcp"), dict) else {}
        raw_servers = mcp_cfg.get("servers") if isinstance(mcp_cfg.get("servers"), list) else []

        specs: List[Dict[str, Any]] = []
        seen_names: Set[str] = set()
        voice_disabled_by_user = False

        for entry in raw_servers:
            if not isinstance(entry, dict):
                continue
            name = str(entry.get("name") or "").strip()
            if not name:
                continue
            if name.lower() in ("voice_studio", "taligent-voice-studio") and entry.get("enabled") is False:
                voice_disabled_by_user = True
            if entry.get("enabled", True) is False:
                continue
            seen_names.add(name.lower())
            specs.append(dict(entry))

        # Auto-discover built-in Voice Studio MCP server (always active unless explicitly disabled)
        vs_script = REPO_ROOT / "voice_studio" / "mcp_server.py"
        if vs_script.is_file() and not voice_disabled_by_user:
            if "voice_studio" not in seen_names and "taligent-voice-studio" not in seen_names:
                specs.insert(0, {
                    "name": "voice_studio",
                    "transport": "stdio",
                    "command": sys.executable,
                    "args": [str(vs_script)],
                    "enabled": True,
                    "builtin": True,
                })
        return specs

    @staticmethod
    def _http_rpc(url: str, method: str, params: Optional[Dict[str, Any]] = None, timeout: float = 30.0) -> Dict[str, Any]:
        req_body = json.dumps({
            "jsonrpc": "2.0",
            "id": 1,
            "method": method,
            "params": params or {},
        }).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=req_body,
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace").strip()
            parsed = json.loads(raw) if raw else {}
            if isinstance(parsed, dict) and "error" in parsed:
                raise RuntimeError(str(parsed["error"]))
            return (parsed.get("result") if isinstance(parsed, dict) else {}) or {}

    def refresh_servers(self, force: bool = True) -> Dict[str, List[Dict[str, Any]]]:
        """Connect/probe all enabled MCP servers, discover tools, and rebuild lookup tables."""
        with self._lock:
            if self._loaded and not force:
                return dict(self._server_tools)

            specs = self._load_server_specs()
            active_names = {str(s.get("name")) for s in specs}

            # Close stale stdio connections removed or modified
            for old_name, old_conn in list(self._stdio_conns.items()):
                if old_name not in active_names:
                    old_conn.close()
                    self._stdio_conns.pop(old_name, None)

            new_specs: Dict[str, Dict[str, Any]] = {}
            new_server_tools: Dict[str, List[Dict[str, Any]]] = {}
            new_prefixed: Dict[str, Tuple[str, str]] = {}
            bare_candidates: Dict[str, List[Tuple[str, str]]] = {}

            for spec in specs:
                srv_name = str(spec.get("name") or "").strip()
                if not srv_name:
                    continue
                new_specs[srv_name] = spec
                transport = str(spec.get("transport") or ("http" if spec.get("url") else "stdio")).lower()
                try:
                    if transport in ("http", "sse", "streamable-http") or (spec.get("url") and not spec.get("command")):
                        res = self._http_rpc(str(spec["url"]).strip(), "tools/list", {}, timeout=15.0)
                    else:
                        conn = self._stdio_conns.get(srv_name)
                        if conn is None or conn.spec != spec:
                            if conn is not None:
                                conn.close()
                            conn = _StdioMCPConnection(spec)
                            self._stdio_conns[srv_name] = conn
                        res = conn.rpc("tools/list", {}, timeout=20.0)

                    tools_list = [t for t in (res.get("tools") or []) if isinstance(t, dict) and t.get("name")]
                    new_server_tools[srv_name] = tools_list
                    for td in tools_list:
                        t_name = str(td["name"]).strip()
                        p_name = f"mcp__{_safe_ident(srv_name)}__{_safe_ident(t_name)}"
                        new_prefixed[p_name] = (srv_name, t_name)
                        bare_candidates.setdefault(t_name, []).append((srv_name, t_name))
                except Exception as exc:
                    logger.warning(f"MCP server '{srv_name}' probe skipped cleanly: {exc}")

            self._specs = new_specs
            self._server_tools = new_server_tools
            self._prefixed_map = new_prefixed
            self._bare_map = {
                k: vals[0] for k, vals in bare_candidates.items() if len(vals) == 1
            }
            self._loaded = True
            return dict(self._server_tools)

    def ensure_loaded(self) -> None:
        if not self._loaded:
            self.refresh_servers(force=True)

    def has_tool(self, name: str) -> bool:
        self.ensure_loaded()
        clean = str(name or "").strip()
        return clean in self._prefixed_map or clean in self._bare_map

    def resolve_tool(self, name: str) -> Optional[Tuple[str, str]]:
        self.ensure_loaded()
        clean = str(name or "").strip()
        return self._prefixed_map.get(clean) or self._bare_map.get(clean)

    def get_loaded_summary(self) -> Dict[str, List[str]]:
        self.ensure_loaded()
        return {
            srv: [f"mcp__{_safe_ident(srv)}__{_safe_ident(str(t['name']))}" for t in tlist]
            for srv, tlist in self._server_tools.items()
        }

    def get_openai_tool_schemas(self, disabled: Optional[Set[str]] = None) -> List[Dict[str, Any]]:
        self.ensure_loaded()
        dis = disabled or set()
        schemas: List[Dict[str, Any]] = []
        for srv_name, tlist in self._server_tools.items():
            for td in tlist:
                t_name = str(td.get("name") or "").strip()
                if not t_name:
                    continue
                p_name = f"mcp__{_safe_ident(srv_name)}__{_safe_ident(t_name)}"
                if p_name in dis or t_name in dis:
                    continue
                desc = str(td.get("description") or f"MCP tool '{t_name}' from server '{srv_name}'.").strip()
                raw_schema = td.get("inputSchema")
                if isinstance(raw_schema, dict) and raw_schema.get("type") == "object":
                    params = dict(raw_schema)
                    params.setdefault("properties", {})
                else:
                    params = {"type": "object", "properties": {}}
                schemas.append({
                    "type": "function",
                    "function": {
                        "name": p_name,
                        "description": f"[MCP:{srv_name}] {desc}",
                        "parameters": params,
                    },
                })
        return schemas

    def call_tool(
        self,
        server_name: str,
        tool_name: str,
        arguments: Optional[Dict[str, Any]] = None,
        timeout: float = 1800.0,
    ) -> Dict[str, Any]:
        self.ensure_loaded()
        srv = str(server_name or "").strip()
        spec = self._specs.get(srv)
        if spec is None:
            return {"ok": False, "error": f"MCP server '{srv}' is not configured or not enabled."}

        transport = str(spec.get("transport") or ("http" if spec.get("url") else "stdio")).lower()
        params = {"name": str(tool_name).strip(), "arguments": dict(arguments or {})}
        try:
            if transport in ("http", "sse", "streamable-http") or (spec.get("url") and not spec.get("command")):
                res = self._http_rpc(str(spec["url"]).strip(), "tools/call", params, timeout=timeout)
            else:
                conn = self._stdio_conns.get(srv)
                if conn is None:
                    conn = _StdioMCPConnection(spec)
                    self._stdio_conns[srv] = conn
                res = conn.rpc("tools/call", params, timeout=timeout)

            is_err = bool(res.get("isError", False))
            parts: List[str] = []
            for block in (res.get("content") or []):
                if isinstance(block, dict):
                    if block.get("text") is not None:
                        parts.append(str(block["text"]))
                    else:
                        parts.append(json.dumps(block, ensure_ascii=False))
                else:
                    parts.append(str(block))
            text_out = "\n".join(p for p in parts if p).strip()
            if not text_out and res:
                text_out = json.dumps(res, ensure_ascii=False, indent=2)
            return {
                "ok": not is_err,
                "output": text_out or "(MCP tool completed cleanly)",
                "error": text_out if is_err else None,
            }
        except Exception as exc:
            return {"ok": False, "error": f"MCP call '{srv}:{tool_name}' failed: {exc}"}

    def call_prefixed_tool(
        self,
        name: str,
        arguments: Optional[Dict[str, Any]] = None,
        timeout: float = 1800.0,
    ) -> Optional[Dict[str, Any]]:
        pair = self.resolve_tool(name)
        if not pair:
            return None
        srv_name, tool_name = pair
        return self.call_tool(srv_name, tool_name, arguments=arguments, timeout=timeout)

    def shutdown(self) -> None:
        for conn in list(self._stdio_conns.values()):
            conn.close()
        self._stdio_conns.clear()


mcp_client_manager = MCPClientManager()
