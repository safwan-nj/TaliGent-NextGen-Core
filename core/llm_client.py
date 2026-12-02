import json
import logging
import re
import socket
import threading
import time
import urllib.request
import urllib.error
import urllib.parse
import http.client
import asyncio
from typing import Any, Callable, Dict, List, Optional, Tuple
from concurrent.futures import ThreadPoolExecutor

logger = logging.getLogger("LLMClient")

# JSON schema enforced on the model output (LM Studio supports 'json_schema' / 'text',
# NOT 'json_object' – sending 'json_object' makes every request fail with HTTP 400).
DECISION_SCHEMA: Dict[str, Any] = {
    "type": "json_schema",
    "json_schema": {
        "name": "agent_decision",
        "schema": {
            "type": "object",
            "properties": {
                "thought": {"type": "string"},
                "response": {"type": "string"},
                "done": {"type": "boolean"},
                "action": {
                    "anyOf": [
                        {"type": "null"},
                        {
                            "type": "object",
                            "properties": {
                                "name": {"type": "string"},
                                "args": {
                                    "type": "object",
                                    "properties": {
                                        "query": {"type": "string"},
                                        "url": {"type": "string"},
                                        "max_results": {"type": "integer"},
                                        "path": {"type": "string"},
                                        "pattern": {"type": "string"},
                                        "max_depth": {"type": "integer"},
                                        "max_lines": {"type": "integer"},
                                        "content": {"type": "string"},
                                        "file": {"type": "string"},
                                        "target": {"type": "string"},
                                        "replacement": {"type": "string"},
                                        "action": {"type": "string"},
                                        "command": {"type": "string"},
                                        "title": {"type": "string"},
                                        "element_id": {"type": "string"},
                                        "value": {"type": "string"},
                                        "x": {"type": "integer"},
                                        "y": {"type": "integer"},
                                        "point": {"type": "array", "items": {"type": "integer"}},
                                        "coordinates": {"type": "array", "items": {"type": "integer"}},
                                        "button": {"type": "string"},
                                        "duration": {"type": "number"},
                                        "text": {"type": "string"},
                                        "keys": {"type": "array", "items": {"type": "string"}},
                                        "seconds": {"type": "number"},
                                        "max_elements": {"type": "integer"},
                                        "capability": {"type": "string"},
                                        "reason": {"type": "string"},
                                        "fields": {"type": "array", "items": {"type": "string"}},
                                        "name": {"type": "string"},
                                        "code": {"type": "string"},
                                        "description": {"type": "string"},
                                    },
                                    "additionalProperties": True,
                                },
                            },
                            "required": ["name", "args"],
                        },
                    ]
                },
            },
            "required": ["thought", "response", "done", "action"],
        },
    },
}


class LLMClient:
    """
    Client for interacting with an OpenAI-compatible LLM server (LM Studio, OpenAI, etc.).
    """
    def __init__(self, base_url: str, model_name: str, api_key: str = "", timeout: float = 600.0):
        self.base_url = base_url.rstrip("/")
        self.model_name = model_name
        self.api_key = api_key
        self.timeout = timeout
        self.max_tokens: int = 16384
        self._executor = ThreadPoolExecutor(max_workers=4)
        self.last_usage: Dict[str, Any] = {}
        self.total_tokens_accumulated: int = 0
        self.last_error: Optional[str] = None
        self._conn_lock = threading.Lock()
        self._active_conn: Optional[http.client.HTTPConnection] = None
        self._active_resp: Optional[Any] = None
        self._aborted: bool = False
        self._abort_generation: int = 0
        self._native_tools_unsupported: set = set()

    def abort(self) -> None:
        """Immediately abort any active in-flight HTTP request to the LLM server.
        Closes the active TCP socket immediately, signalling the server to halt generation
        and stop burning tokens on the GPU.
        """
        with self._conn_lock:
            self._aborted = True
            self._abort_generation += 1
            conn = self._active_conn
            resp = self._active_resp
            self._active_conn = None
            self._active_resp = None

        if conn is not None or resp is not None:
            logger.info("Aborting in-flight LLM connection immediately...")
            import socket
            for obj in (conn, resp):
                if obj is None:
                    continue
                try:
                    sock = getattr(obj, "sock", None)
                    if sock is None and hasattr(obj, "fp") and obj.fp is not None:
                        raw = getattr(obj.fp, "raw", None)
                        sock = getattr(raw, "_sock", None)
                    if sock is not None:
                        try:
                            sock.shutdown(socket.SHUT_RDWR)
                        except Exception:
                            pass
                        try:
                            sock.close()
                        except Exception:
                            pass
                except Exception:
                    pass
                try:
                    obj.close()
                except Exception as e:
                    logger.debug(f"Error while closing active LLM handle: {e}")

    def _get_headers(self) -> Dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
            if "anthropic.com" in self.base_url.lower():
                headers["x-api-key"] = self.api_key
                headers["anthropic-version"] = "2023-06-01"
        return headers

    # ------------------------------------------------------------------ HTTP
    def _get(self, path: str) -> Dict[str, Any]:
        req = urllib.request.Request(
            f"{self.base_url}{path}",
            headers=self._get_headers(),
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def _post(self, path: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        if self._aborted:
            raise RuntimeError("تم إيقاف توليد الموديل فوراً بواسطة المستخدم.")
        full_url = f"{self.base_url}{path}"
        parsed = urllib.parse.urlsplit(full_url)
        scheme = parsed.scheme.lower() if parsed.scheme else "http"
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or (443 if scheme == "https" else 80)
        req_path = parsed.path
        if parsed.query:
            req_path += f"?{parsed.query}"

        body_bytes = json.dumps(payload).encode("utf-8")
        headers = dict(self._get_headers())
        headers["Content-Length"] = str(len(body_bytes))

        conn = None
        try:
            sock_timeout = max(300.0, float(self.timeout or 600.0))
            if scheme == "https":
                import ssl
                ctx = ssl.create_default_context()
                conn = http.client.HTTPSConnection(host, port, timeout=sock_timeout, context=ctx)
            else:
                conn = http.client.HTTPConnection(host, port, timeout=sock_timeout)

            self._active_conn = conn
            conn.request("POST", req_path, body=body_bytes, headers=headers)
            resp = conn.getresponse()
            raw_data = resp.read().decode("utf-8", errors="replace")

            if resp.status >= 400:
                raise RuntimeError(f"HTTP {resp.status} from LLM server: {raw_data}")

            parsed_json = json.loads(raw_data)
            if isinstance(parsed_json, dict) and isinstance(parsed_json.get("usage"), dict):
                self.last_usage = parsed_json["usage"]
                self.total_tokens_accumulated += int(parsed_json["usage"].get("total_tokens") or 0)
            return parsed_json
        except (http.client.RemoteDisconnected, ConnectionResetError, BrokenPipeError, OSError) as sock_err:
            if self._aborted:
                logger.info("LLM socket closed due to abort.")
                raise RuntimeError("تم إيقاف توليد الموديل فوراً بواسطة المستخدم.") from sock_err
            raise
        finally:
            self._active_conn = None
            if conn:
                try:
                    conn.close()
                except Exception:
                    pass

    @staticmethod
    def _extract_partial_thought(content_str: str, reasoning_str: str) -> str:
        """Extract live in-progress thought text from streaming reasoning or JSON content."""
        if reasoning_str and reasoning_str.strip():
            return reasoning_str.strip()[-1500:]
        if not content_str:
            return ""
        # Check <think>...</think>
        if "<think>" in content_str:
            m = re.search(r"<think>(.*?)(?:</think>|$)", content_str, re.DOTALL)
            if m and m.group(1).strip():
                return m.group(1).strip()[-1500:]
        # Check partial JSON "thought": "..."
        m_th = re.search(r'"thought"\s*:\s*"((?:\\.|[^"\\])*)', content_str, re.DOTALL)
        if m_th:
            raw = m_th.group(1)
            cleaned = raw.replace('\\n', '\n').replace('\\"', '"').replace('\\t', '\t').replace('\\\\', '\\')
            if cleaned.strip():
                return cleaned.strip()[-1500:]
        return ""

    def _post_stream(
        self,
        path: str,
        payload: Dict[str, Any],
        on_thought_update: Optional[Callable[[str], None]] = None,
        my_gen: Optional[int] = None,
    ) -> str:
        if my_gen is None:
            my_gen = self._abort_generation
        if self._aborted or my_gen != self._abort_generation:
            raise RuntimeError("تم إيقاف توليد الموديل فوراً بواسطة المستخدم.")
        full_url = f"{self.base_url}{path}"
        parsed = urllib.parse.urlsplit(full_url)
        scheme = parsed.scheme.lower() if parsed.scheme else "http"
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or (443 if scheme == "https" else 80)
        req_path = parsed.path
        if parsed.query:
            req_path += f"?{parsed.query}"

        stream_payload = dict(payload)
        stream_payload["stream"] = True
        body_bytes = json.dumps(stream_payload).encode("utf-8")
        headers = dict(self._get_headers())
        headers["Content-Length"] = str(len(body_bytes))

        conn = None
        resp = None
        try:
            if scheme == "https":
                import ssl
                ctx = ssl.create_default_context()
                conn = http.client.HTTPSConnection(host, port, timeout=self.timeout, context=ctx)
            else:
                conn = http.client.HTTPConnection(host, port, timeout=self.timeout)

            with self._conn_lock:
                if self._aborted or my_gen != self._abort_generation:
                    raise RuntimeError("تم إيقاف توليد الموديل فوراً بواسطة المستخدم.")
                self._active_conn = conn

            conn.request("POST", req_path, body=body_bytes, headers=headers)
            resp = conn.getresponse()
            with self._conn_lock:
                if self._aborted or my_gen != self._abort_generation:
                    raise RuntimeError("تم إيقاف توليد الموديل فوراً بواسطة المستخدم.")
                self._active_resp = resp

            if resp.status >= 400:
                raw_data = resp.read().decode("utf-8", errors="replace")
                raise RuntimeError(f"HTTP {resp.status} from LLM server: {raw_data}")

            content_parts = []
            reasoning_parts = []
            last_emit_ts = 0.0
            last_emitted_thought = ""

            while True:
                if self._aborted or my_gen != self._abort_generation:
                    logger.info("LLM stream aborted by user. Disconnecting socket immediately.")
                    raise RuntimeError("تم إيقاف توليد الموديل فوراً بواسطة المستخدم.")
                line = resp.readline()
                if not line:
                    break
                line_str = line.decode("utf-8", errors="replace").strip()
                if not line_str or line_str.startswith(":"):
                    continue
                if line_str == "data: [DONE]":
                    break
                if line_str.startswith("data: "):
                    json_str = line_str[6:].strip()
                    try:
                        chunk = json.loads(json_str)
                        if isinstance(chunk, dict) and isinstance(chunk.get("usage"), dict):
                            self.last_usage = chunk["usage"]
                            self.total_tokens_accumulated += int(chunk["usage"].get("total_tokens") or 0)
                        choices = chunk.get("choices", [])
                        if choices:
                            delta = choices[0].get("delta", {})
                            c = delta.get("content")
                            if c:
                                content_parts.append(c)
                            r = delta.get("reasoning_content")
                            if r:
                                reasoning_parts.append(r)
                            if on_thought_update is not None and (c or r):
                                now_ts = time.monotonic()
                                if now_ts - last_emit_ts >= 0.18:
                                    live_th = self._extract_partial_thought("".join(content_parts), "".join(reasoning_parts))
                                    if live_th and live_th != last_emitted_thought:
                                        last_emitted_thought = live_th
                                        last_emit_ts = now_ts
                                        try:
                                            on_thought_update(live_th)
                                        except Exception:
                                            pass
                    except Exception:
                        pass

            content = "".join(content_parts)
            reasoning = "".join(reasoning_parts)
            # Estimate token usage when streaming server omits final usage chunk
            if not self.last_usage or not self.last_usage.get("total_tokens"):
                comp_est = max(1, (len(content) + len(reasoning)) // 4)
                prompt_est = max(50, len(body_bytes) // 4)
                self.last_usage = {
                    "prompt_tokens": prompt_est,
                    "completion_tokens": comp_est,
                    "total_tokens": prompt_est + comp_est,
                }
                self.total_tokens_accumulated += comp_est
            if content.strip():
                if reasoning.strip() and "<think>" not in content:
                    return f"<think>{reasoning.strip()}</think>\n{content}"
                return content
            if reasoning.strip():
                if "{" in reasoning and "}" in reasoning:
                    return reasoning
                return f"<think>{reasoning.strip()}</think>"
            return ""
        except (http.client.RemoteDisconnected, ConnectionResetError, BrokenPipeError, OSError) as sock_err:
            if self._aborted or my_gen != self._abort_generation:
                logger.info("LLM socket closed due to abort.")
                raise RuntimeError("تم إيقاف توليد الموديل فوراً بواسطة المستخدم.") from sock_err
            raise
        finally:
            with self._conn_lock:
                if self._active_conn is conn:
                    self._active_conn = None
                if self._active_resp is resp:
                    self._active_resp = None
            if resp:
                try:
                    resp.close()
                except Exception:
                    pass
            if conn:
                try:
                    conn.close()
                except Exception:
                    pass

    # ------------------------------------------------------------ discovery
    async def check_connection(self) -> bool:
        """Verify the server is reachable and the configured model exists.

        If the configured model is not available, fall back to the first model
        currently loaded in LM Studio (and log it clearly).
        """
        loop = asyncio.get_running_loop()
        try:
            data = await loop.run_in_executor(self._executor, self._get, "/models")
        except Exception as e:
            logger.error(f"Cannot reach LLM server at {self.base_url}: {e}.")
            return False

        models = [m.get("id") for m in data.get("data", [])]
        if not models:
            logger.error("LLM server is reachable but no models found.")
            return False
        if self.model_name not in models:
            logger.warning(f"Configured model '{self.model_name}' is not loaded. "
                           f"Available: {models}. Using '{models[0]}'.")
            self.model_name = models[0]
        logger.info(f"Connected to LLM server {self.base_url} using model '{self.model_name}'.")
        return True

    @staticmethod
    def infer_context_window_from_name(model_id: str, base_url: str = "") -> int:
        """Infer model context window when provider /models endpoint omits numeric metadata."""
        m = (model_id or "").lower()
        b = (base_url or "").lower()

        # Explicit context suffix in model name (e.g., -8k, -16k, -32k, -64k, -128k, -1m)
        k_match = re.search(r"[-_](\d+)(k|m)\b", m)
        if k_match:
            val = int(k_match.group(1))
            unit = k_match.group(2)
            return val * 1000000 if unit == "m" else val * 1024

        if "gemini-1.5" in m or "gemini-2" in m or "gemini-3" in m or "gemini-pro" in m or "gemini-flash" in m:
            return 1048576
        if "claude-3" in m or "claude-4" in m or "sonnet" in m or "opus" in m or "haiku" in m:
            return 200000
        if "glm-4-long" in m:
            return 1000000
        if "glm-4" in m or "glm-5" in m:
            return 128000
        if "gpt-4.1" in m or "gpt-5" in m:
            return 1000000
        if "gpt-4o" in m or "gpt-4-turbo" in m or m.startswith("o1") or m.startswith("o3") or m.startswith("o4"):
            return 128000
        is_local_ep = ":1234" in b or ":11434" in b
        if is_local_ep:
            # Local LM Studio / Ollama default active context window if not reported by /api/v0/models
            if any(k in m for k in ("qwen", "deepseek", "mistral", "gemma-4", "gemma4", "gemma-3")):
                return 32768
            return 8192
        if "deepseek" in m:
            return 128000
        if "qwen" in m or "llama-3.1" in m or "llama-3.2" in m or "llama-3.3" in m or "llama-4" in m:
            return 131072
        if "llama-3" in m or "gemma-2" in m:
            return 8192
        if "mixtral" in m or "mistral-7b" in m:
            return 32768
        return 128000

    @staticmethod
    def extract_model_context_window(m: Any, base_url: str = "") -> int:
        """Extract exact context window from a provider's model metadata object."""
        if isinstance(m, dict):
            for key in (
                "loaded_context_length",
                "context_length",
                "context_window",
                "inputTokenLimit",
                "max_model_len",
                "max_context_length",
                "max_input_tokens",
                "n_ctx",
                "n_ctx_train",
            ):
                val = m.get(key)
                if isinstance(val, (int, float)) and val >= 512:
                    return int(val)
            for nested_key in ("top_provider", "architecture", "limits", "limit", "meta"):
                sub = m.get(nested_key)
                if isinstance(sub, dict):
                    for k2 in ("context_length", "context_window", "context", "n_ctx_train", "max_input_tokens"):
                        val = sub.get(k2)
                        if isinstance(val, (int, float)) and val >= 512:
                            return int(val)
            m_id = m.get("id") or m.get("name") or ""
            return LLMClient.infer_context_window_from_name(m_id, base_url)
        elif isinstance(m, str):
            return LLMClient.infer_context_window_from_name(m, base_url)
        return 128000

    @staticmethod
    async def fetch_model_context_window(base_url: str, api_key: str, model_name: str, timeout: float = 4.0) -> int:
        """Query the active provider for the exact context window of model_name."""
        clean_base = (base_url or "http://127.0.0.1:1234/v1").rstrip("/")
        clean_model = (model_name or "").replace("models/", "").strip()

        def _query_sync() -> int:
            import ssl
            ctx = ssl.create_default_context()
            headers = {
                "Content-Type": "application/json",
                "User-Agent": "TaliGent-NextGen/1.0"
            }
            if api_key:
                headers["Authorization"] = f"Bearer {api_key}"

            # 1. If LM Studio (:1234), query /api/v0/models first for exact loaded_context_length
            if ":1234" in clean_base:
                lm_root = clean_base[:-3] if clean_base.endswith("/v1") else clean_base
                for lm_path in ("/api/v0/models", "/api/v1/models"):
                    try:
                        req = urllib.request.Request(f"{lm_root}{lm_path}", headers=headers)
                        with urllib.request.urlopen(req, timeout=2.5, context=ctx) as resp:
                            data = json.loads(resp.read().decode("utf-8", errors="replace"))
                            items = data.get("data") or data.get("models") or []
                            for item in items:
                                if isinstance(item, dict):
                                    iid = (item.get("id") or item.get("key") or "").strip()
                                    if iid == clean_model or not clean_model:
                                        cw = LLMClient.extract_model_context_window(item, clean_base)
                                        if cw >= 512:
                                            return cw
                    except Exception:
                        pass

            # 2. If Ollama (:11434), query /api/show for model_info / num_ctx
            if ":11434" in clean_base and clean_model:
                ol_root = clean_base[:-3] if clean_base.endswith("/v1") else clean_base
                try:
                    body = json.dumps({"name": clean_model}).encode("utf-8")
                    req = urllib.request.Request(f"{ol_root}/api/show", data=body, headers=headers, method="POST")
                    with urllib.request.urlopen(req, timeout=2.5, context=ctx) as resp:
                        data = json.loads(resp.read().decode("utf-8", errors="replace"))
                        params_str = str(data.get("parameters") or "")
                        m_ctx = re.search(r"num_ctx\s+(\d+)", params_str)
                        if m_ctx:
                            return int(m_ctx.group(1))
                        mi = data.get("model_info") or {}
                        if isinstance(mi, dict):
                            for k, v in mi.items():
                                if "context_length" in k and isinstance(v, (int, float)) and v >= 512:
                                    return int(v)
                except Exception:
                    pass

            # 3. Query provider's /models (and Gemini native /v1beta/models if applicable)
            candidate_urls = [f"{clean_base}/models"]
            if "generativelanguage.googleapis.com" in clean_base.lower() and api_key:
                candidate_urls.insert(0, f"https://generativelanguage.googleapis.com/v1beta/models?key={urllib.parse.quote(api_key)}")

            for test_url in candidate_urls:
                try:
                    req = urllib.request.Request(test_url, headers=headers)
                    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
                        data = json.loads(resp.read().decode("utf-8", errors="replace"))
                        raw_list = data.get("data") or data.get("models") or []
                        for item in raw_list:
                            if isinstance(item, dict):
                                iid = (item.get("id") or item.get("name") or "").replace("models/", "").strip()
                                if iid == clean_model or not clean_model:
                                    return LLMClient.extract_model_context_window(item, clean_base)
                except Exception:
                    pass

            return LLMClient.infer_context_window_from_name(clean_model, clean_base)

        loop = asyncio.get_running_loop()
        with ThreadPoolExecutor(max_workers=1) as pool:
            return await loop.run_in_executor(pool, _query_sync)

    @staticmethod
    async def test_connection(base_url: str, api_key: str = "", timeout: float = 10.0) -> Tuple[bool, str, List[str]]:
        """Static connection test returning (success, message, model_list)."""
        clean_base = base_url.rstrip("/")
        url = clean_base + "/models"
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "TaliGent-NextGen/1.0"
        }
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
            if "anthropic.com" in clean_base.lower():
                headers["x-api-key"] = api_key
                headers["anthropic-version"] = "2023-06-01"

        def _parse_models_payload(data: Dict[str, Any]) -> List[str]:
            raw_list = data.get("data") or data.get("models") or []
            models: List[str] = []
            for m in raw_list:
                if isinstance(m, dict):
                    # Filter out embedding-only models on native Gemini list if supportedGenerationMethods is present
                    methods = m.get("supportedGenerationMethods")
                    if isinstance(methods, list) and "generateContent" not in methods:
                        continue
                    m_id = m.get("id") or m.get("name") or ""
                    if m_id.startswith("models/"):
                        m_id = m_id[len("models/"):]
                    if m_id and m_id not in models:
                        models.append(m_id)
                elif isinstance(m, str):
                    m_id = m[len("models/"):] if m.startswith("models/") else m
                    if m_id and m_id not in models:
                        models.append(m_id)
            return models

        def _do_test() -> Tuple[bool, str, List[str]]:
            import ssl
            ctx = ssl.create_default_context()

            # Build candidate URLs to test (primary OpenAI-compatible + native Gemini fallback if Google host)
            candidate_urls = [url]
            if "generativelanguage.googleapis.com" in clean_base.lower():
                if api_key:
                    candidate_urls.append(f"https://generativelanguage.googleapis.com/v1beta/models?key={urllib.parse.quote(api_key)}")
                if not clean_base.endswith("/openai"):
                    candidate_urls.insert(0, "https://generativelanguage.googleapis.com/v1beta/openai/models")

            last_err_msg = ""
            for test_url in candidate_urls:
                try:
                    req = urllib.request.Request(test_url, headers=headers)
                    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
                        data = json.loads(resp.read().decode("utf-8", errors="replace"))
                        models = _parse_models_payload(data)
                        return True, f"تم الاتصال بنجاح ({len(models)} موديل متاح)", models
                except urllib.error.HTTPError as e:
                    err_body = ""
                    try:
                        err_body = e.read().decode("utf-8", errors="replace")[:200]
                    except Exception:
                        pass
                    last_err_msg = f"خطأ HTTP {e.code}: {e.reason} {err_body}".strip()
                except Exception as e:
                    last_err_msg = f"فشل الاتصال: {str(e)}"

            return False, last_err_msg or "فشل الاتصال بالمزود", []

        loop = asyncio.get_running_loop()
        with ThreadPoolExecutor(max_workers=1) as pool:
            return await loop.run_in_executor(pool, _do_test)

    # ----------------------------------------------------------- completion
    async def chat_completion(
        self,
        messages: List[Dict[str, Any]],
        temperature: float = 0.0,
        response_format: Optional[Dict[str, Any]] = None,
        on_thought_update: Optional[Callable[[str], None]] = None,
    ) -> str:
        payload: Dict[str, Any] = {
            "model": self.model_name,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": getattr(self, "max_tokens", 16384),
        }
        if response_format:
            payload["response_format"] = response_format
        self._apply_reasoning_params(payload)
        loop = asyncio.get_running_loop()
        self.last_error = None
        with self._conn_lock:
            self._aborted = False
            my_gen = self._abort_generation
        try:
            # Prefer streaming: Enables instant GPU generation interruption when aborted
            content = await loop.run_in_executor(
                self._executor,
                self._post_stream,
                "/chat/completions",
                payload,
                on_thought_update,
                my_gen,
            )
            return content
        except Exception as e:
            err_str = str(e)
            if self._aborted or my_gen != self._abort_generation or "بواسطة المستخدم" in err_str:
                self.last_error = "تم إيقاف التوليد فوراً."
                logger.info("LLM generation aborted by user.")
                return ""

            # Auto-recover if model name is stale/unloaded on local server (e.g. "Safi-AI-1.0")
            if not self._aborted and my_gen == self._abort_generation and ("404" in err_str or "400" in err_str or "model" in err_str.lower()):
                try:
                    old_model = self.model_name
                    if await self.check_connection() and self.model_name != old_model and my_gen == self._abort_generation:
                        payload["model"] = self.model_name
                        content = await loop.run_in_executor(
                            self._executor,
                            self._post_stream,
                            "/chat/completions",
                            payload,
                            on_thought_update,
                            my_gen,
                        )
                        return content
                except Exception:
                    pass

            # Fallback to standard post ONLY IF NOT ABORTED and streaming or response_format/max_tokens is unsupported
            if not self._aborted and my_gen == self._abort_generation and ("stream" in err_str.lower() or "400" in err_str or "402" in err_str or "422" in err_str):
                try:
                    fallback_payload = dict(payload)
                    fallback_payload["model"] = self.model_name
                    fallback_payload.pop("response_format", None)
                    if "402" in err_str or "max_tokens" in err_str.lower() or "credits" in err_str.lower():
                        fallback_payload["max_tokens"] = 2048
                    for _k in ("reasoning_effort", "reasoning", "chat_template_kwargs", "think"):
                        fallback_payload.pop(_k, None)
                    result = await loop.run_in_executor(self._executor, self._post, "/chat/completions", fallback_payload)
                    choice = result.get("choices", [{}])[0]
                    msg = choice.get("message", {})
                    content = msg.get("content") or msg.get("reasoning_content") or ""
                    return content
                except Exception as post_err:
                    err_str = str(post_err)
                    if self._aborted or my_gen != self._abort_generation or "بواسطة المستخدم" in err_str:
                        self.last_error = "تم إيقاف التوليد فوراً."
                        return ""

            logger.error(f"LLM Request failed: {err_str}")
            self.last_error = self._format_llm_error(err_str)
            return ""

    def _apply_reasoning_params(self, payload: Dict[str, Any]) -> None:
        """Inject reasoning on/off and effort (low/medium/high) cleanly per provider and model."""
        enabled = getattr(self, "reasoning_enabled", None)
        effort = str(getattr(self, "reasoning_effort", "") or "").lower()
        if enabled is None and not effort:
            return
        url = (self.base_url or "").lower()
        model_low = str(getattr(self, "model_name", "") or "").lower()
        is_openrouter = "openrouter" in url
        is_gemini = "generativelanguage.googleapis.com" in url
        is_ollama = ":11434" in url or "ollama" in url
        is_local = any(h in url for h in ("127.0.0.1", "localhost", ":1234", ":11434", ":8000", ":8080"))
        if enabled is False:
            if is_openrouter:
                payload["reasoning"] = {"enabled": False}
            elif is_gemini:
                payload["reasoning_effort"] = "none"
            elif is_ollama:
                payload["think"] = False
            elif is_local:
                payload["chat_template_kwargs"] = {"enable_thinking": False}
                if "qwen3" in model_low:
                    msgs = payload.get("messages") or []
                    if msgs and msgs[0].get("role") == "system" and isinstance(msgs[0].get("content"), str) \
                            and "/no_think" not in msgs[0]["content"]:
                        msgs = [dict(msgs[0], content=msgs[0]["content"] + "\n/no_think")] + list(msgs[1:])
                        payload["messages"] = msgs
            return
        if effort in ("low", "medium", "high"):
            if is_openrouter:
                payload["reasoning"] = {"effort": effort}
            elif is_ollama:
                payload["think"] = True
            else:
                payload["reasoning_effort"] = effort

    def _format_llm_error(self, err_str: str) -> str:
        """Convert raw HTTP / socket / JSON provider errors into clean, human-readable Arabic messages."""
        if "No models loaded" in err_str or "Model unloaded" in err_str:
            return "لم يتم تحميل أي موديل ذكاء اصطناعي في الخادم المحلي. يرجى تحميل الموديل أو اختيار مزود آخر."
        if "Connection refused" in err_str or "WinError 10061" in err_str or "Cannot reach" in err_str:
            return f"تعذر الاتصال بخادم المزود ({self.base_url}). تأكد من تشغيل الخادم أو صحة عنوان Base URL."
        if "timed out" in err_str.lower():
            return f"انتهت مهلة انتظار استجابة الخادم ({int(self.timeout)} ثانية). قد يكون الخادم مشغولاً أو بطيئاً."

        # Extract HTTP status code and clean JSON message if present
        http_code = None
        m_code = re.search(r"HTTP\s+(\d{3})", err_str)
        if m_code:
            http_code = int(m_code.group(1))

        extracted_msg = ""
        json_idx = err_str.find("{")
        if json_idx != -1:
            try:
                parsed_err = json.loads(err_str[json_idx:])
                if isinstance(parsed_err, dict):
                    err_obj = parsed_err.get("error") or parsed_err.get("message") or parsed_err.get("detail")
                    if isinstance(err_obj, dict):
                        extracted_msg = str(err_obj.get("message") or err_obj.get("code") or "")
                    elif isinstance(err_obj, str):
                        extracted_msg = err_obj
            except Exception:
                pass
        if not extracted_msg:
            # Strip HTML tags if an HTML error page was returned (e.g., Cloudflare 502/404)
            clean_txt = re.sub(r"<[^>]+>", " ", err_str)
            clean_txt = re.sub(r"HTTP\s+\d{3}\s+from\s+LLM\s+server:\s*", "", clean_txt).strip()
            clean_txt = re.sub(r"\s+", " ", clean_txt)
            extracted_msg = clean_txt[:240]

        if http_code in (401, 403):
            return f"فشل التحقق من مفتاح API (HTTP {http_code}): تأكد من صحة مفتاح المزود وصلاحيته.{f' ({extracted_msg})' if extracted_msg else ''}"
        if http_code == 404:
            return f"الموديل `{self.model_name}` أو المسار غير موجود لدى هذا المزود (HTTP 404). جرّب جلب الموديلات من الإعدادات واختيار موديل متاح.{f' ({extracted_msg})' if extracted_msg else ''}"
        if http_code == 429:
            return f"تم تجاوز حد الطلبات أو نفاد الرصيد لدى المزود (HTTP 429 Rate Limit / Quota).{f' ({extracted_msg})' if extracted_msg else ''}"
        if http_code and http_code >= 500:
            return f"خطأ داخلي مؤقت في خادم المزود (HTTP {http_code}). يرجى المحاولة بعد قليل.{f' ({extracted_msg})' if extracted_msg else ''}"
        if http_code:
            return f"رفض خادم المزود الطلب (HTTP {http_code}): {extracted_msg or 'تحقق من إعدادات الموديل والمزود.'}"

        return f"تعذر إتمام الطلب من خادم الذكاء الاصطناعي: {extracted_msg or err_str[:200]}"

    @staticmethod
    def _extract_json(text: str) -> Optional[Dict[str, Any]]:
        """Parse JSON resiliently even if wrapped in <think> tags, markdown fences, or invalid escapes."""
        if not text or not text.strip():
            return None

        raw_text = text.strip()
        think_extracted = ""
        if "<think>" in raw_text:
            m_th = re.search(r"<think>(.*?)(?:</think>|$)", raw_text, re.DOTALL)
            if m_th:
                think_extracted = m_th.group(1).strip()
            after_think = re.sub(r"<think>.*?</think>", "", raw_text, flags=re.DOTALL).strip()
            if "<think>" in after_think:
                after_think = re.sub(r"<think>.*", "", after_think, flags=re.DOTALL).strip()
            cleaned = after_think if after_think else think_extracted
        else:
            cleaned = raw_text

        # Strip markdown fences
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.MULTILINE)
        cleaned = re.sub(r"\s*```$", "", cleaned, flags=re.MULTILINE)

        def _sanitize_control_chars(obj: Any) -> Any:
            if isinstance(obj, str):
                if "\x08" in obj or "\x0c" in obj:
                    return obj.replace("\x08", "\\b").replace("\x0c", "\\f")
                return obj
            if isinstance(obj, list):
                return [_sanitize_control_chars(v) for v in obj]
            if isinstance(obj, dict):
                return {k: _sanitize_control_chars(v) for k, v in obj.items()}
            return obj

        def _fix_invalid_json_escapes(s: str) -> str:
            """Preserve unescaped Windows backslashes inside JSON strings instead of dropping them."""
            def _repl(m: re.Match) -> str:
                slashes = m.group(1)
                nxt = m.group(2)
                if len(slashes) % 2 == 0:
                    return slashes + nxt
                if nxt in ('"', '\\', '/', 'n', 'r'):
                    return slashes + nxt
                if nxt == 'u':
                    after_u = s[m.end():m.end() + 4]
                    if len(after_u) == 4 and all(c in "0123456789abcdefABCDEF" for c in after_u):
                        return slashes + nxt
                    return slashes + '\\' + nxt
                if nxt == 't':
                    start = m.start()
                    line_start = s.rfind('\n', 0, start) + 1
                    segment = s[line_start:start]
                    last_quote = segment.rfind('"')
                    after_q = segment[last_quote + 1:] if last_quote >= 0 else segment
                    prev_ch = s[start - 1] if start > 0 else ''
                    next_ch = s[m.end()] if m.end() < len(s) else ''
                    if re.search(r'[A-Za-z]:\\', after_q) and re.match(r'[A-Za-z0-9_.\-]', prev_ch) and re.match(r'[A-Za-z0-9_.\-]', next_ch):
                        return slashes + '\\' + nxt
                    return slashes + nxt
                return slashes + '\\' + nxt
            return re.sub(r'(\\+)(.)', _repl, s)

        def _attach_thought(d: Dict[str, Any]) -> Dict[str, Any]:
            d = _sanitize_control_chars(d)
            if think_extracted and not d.get("thought"):
                d["thought"] = _sanitize_control_chars(think_extracted[:1500])
            return d

        # 1. Direct parse attempt
        try:
            parsed = json.loads(cleaned, strict=False)
            if isinstance(parsed, dict):
                return _attach_thought(parsed)
        except Exception:
            pass

        # 2. Extract outermost JSON object {...}
        match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if match:
            candidate = match.group(0)
            try:
                parsed = json.loads(candidate, strict=False)
                if isinstance(parsed, dict):
                    return _attach_thought(parsed)
            except Exception:
                pass

            # 3. Repair invalid backslashes (e.g. unescaped Windows paths) instead of stripping them
            try:
                fixed = _fix_invalid_json_escapes(candidate)
                parsed = json.loads(fixed, strict=False)
                if isinstance(parsed, dict):
                    return _attach_thought(parsed)
            except Exception:
                pass

            # 3b. Try ast.literal_eval if model used Python dictionary format (single quotes, True/False)
            try:
                import ast
                py_dict = ast.literal_eval(candidate)
                if isinstance(py_dict, dict):
                    return _attach_thought(py_dict)
            except Exception:
                pass

        # 4. Fallback: extract fields via regex if model generated malformed JSON (e.g. unescaped quotes inside text)
        def _extract_balanced_object(s: str, open_idx: int) -> Optional[str]:
            if open_idx < 0 or open_idx >= len(s) or s[open_idx] != "{":
                return None
            depth = 0
            in_str = False
            escape = False
            for idx in range(open_idx, len(s)):
                ch = s[idx]
                if in_str:
                    if escape:
                        escape = False
                    elif ch == "\\":
                        escape = True
                    elif ch == '"':
                        in_str = False
                    continue
                if ch == '"':
                    in_str = True
                elif ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        return s[open_idx:idx + 1]
            return None

        had_action_attempt = bool(re.search(r'"action"\s*:\s*\{', cleaned))
        try:
            def _clean_field(raw: Optional[str]) -> str:
                if not raw:
                    return ""
                s = raw
                try:
                    s = json.loads(f'"{raw}"', strict=False)
                except Exception:
                    try:
                        s = json.loads(f'"{_fix_invalid_json_escapes(raw)}"', strict=False)
                    except Exception:
                        s = raw.replace('\\"', '"').replace('\\n', '\n').replace('\\t', '\t').replace('\\\\', '\\')
                        s = re.sub(r'\\u([0-9a-fA-F]{4})', lambda m: chr(int(m.group(1), 16)), s)
                s = _sanitize_control_chars(re.sub(r'"\s*,\s*$', '', s.strip()))
                return s

            th_m = (
                re.search(r'"thought"\s*:\s*"(.*?)"\s*(?=,\s*"(?:response|done|action)"|\s*\})', cleaned, re.DOTALL)
                or re.search(r'"thought"\s*:\s*"((?:\\.|[^"\\])*)"', cleaned, re.DOTALL)
            )
            resp_m = (
                re.search(r'"response"\s*:\s*"(.*?)"\s*(?=,\s*"(?:done|action|thought)"|\s*\})', cleaned, re.DOTALL)
                or re.search(r'"response"\s*:\s*"((?:\\.|[^"\\])*)"', cleaned, re.DOTALL)
            )
            done_m = re.search(r'"done"\s*:\s*(true|false)', cleaned, re.IGNORECASE)
            act_val = None
            act_hdr = re.search(r'"action"\s*:\s*\{', cleaned)
            if act_hdr:
                bal_obj = _extract_balanced_object(cleaned, act_hdr.end() - 1)
                if bal_obj:
                    for _cand in (bal_obj, _fix_invalid_json_escapes(bal_obj)):
                        try:
                            parsed_act = json.loads(_cand, strict=False)
                            if isinstance(parsed_act, dict):
                                act_val = parsed_act
                                break
                        except Exception:
                            pass
                    if act_val is None:
                        try:
                            import ast
                            parsed_act = ast.literal_eval(bal_obj)
                            if isinstance(parsed_act, dict):
                                act_val = parsed_act
                        except Exception:
                            pass
                # Safe salvage for write_file ONLY when both path and closed content string are intact
                if act_val is None:
                    act_tail = cleaned[act_hdr.end() - 1 :]
                    nm_m = re.search(r'"name"\s*:\s*"write_file"', act_tail)
                    p_m = re.search(r'"path"\s*:\s*"((?:\\.|[^"\\])*)"', act_tail)
                    c_m = re.search(r'"content"\s*:\s*"((?:\\.|[^"\\])*)"\s*(?:,|\})', act_tail, re.DOTALL)
                    if nm_m and p_m and c_m:
                        act_val = {
                            "name": "write_file",
                            "args": {
                                "path": _clean_field(p_m.group(1)),
                                "content": _clean_field(c_m.group(1)),
                            },
                        }

            if had_action_attempt and act_val is None:
                th_val = _clean_field(th_m.group(1)) if th_m else think_extracted[:1500]
                return {
                    "thought": th_val,
                    "response": "",
                    "done": False,
                    "action": None,
                    "_parse_error": "truncated_or_malformed_action",
                }

            if th_m or resp_m or act_val:
                th_val = _clean_field(th_m.group(1)) if th_m else think_extracted[:1500]
                resp_val = _clean_field(resp_m.group(1)) if resp_m else ""
                done_val = (done_m.group(1).lower() == "true") if done_m else (act_val is None and bool(resp_val))
                return {
                    "thought": th_val,
                    "response": resp_val,
                    "done": done_val,
                    "action": act_val
                }
        except Exception:
            pass

        if had_action_attempt:
            return {
                "thought": think_extracted[:1500],
                "response": "",
                "done": False,
                "action": None,
                "_parse_error": "truncated_or_malformed_action",
            }

        # 5. Natural text fallback: If model responded in plain text/markdown without JSON
        if raw_text:
            resp_part = re.sub(r"<think>.*?(?:</think>|$)", "", raw_text, flags=re.DOTALL).strip()
            resp_part = re.sub(r'"\s*,\s*$', '', resp_part.strip())
            if resp_part:
                # Model wrote a direct natural answer without JSON wrapper — deliver it immediately as done=True!
                return {
                    "thought": think_extracted[:1500],
                    "response": resp_part,
                    "done": True,
                    "action": None
                }
            if think_extracted:
                # Only thinking tokens were generated before max_tokens cutoff
                return {
                    "thought": think_extracted[:1500],
                    "response": "جارٍ التحليل والتنفيذ...",
                    "done": False,
                    "action": None
                }

        return None

    # ------------------------------------------------------------------
    # Native Multi-Turn Tool Calling (OpenAI `tools=[...]` / `tool_calls`)
    # ------------------------------------------------------------------
    @staticmethod
    def _fix_invalid_escapes_text(s: str) -> str:
        """Preserve unescaped Windows backslashes inside JSON strings instead of dropping them."""
        def _repl(m: re.Match) -> str:
            slashes = m.group(1)
            nxt = m.group(2)
            if len(slashes) % 2 == 0 or nxt in ('"', '\\', '/', 'n', 'r'):
                return slashes + nxt
            if nxt == 'u':
                after_u = s[m.end():m.end() + 4]
                if len(after_u) == 4 and all(c in "0123456789abcdefABCDEF" for c in after_u):
                    return slashes + nxt
                return slashes + '\\' + nxt
            if nxt == 't':
                start = m.start()
                line_start = s.rfind('\n', 0, start) + 1
                segment = s[line_start:start]
                last_quote = segment.rfind('"')
                after_q = segment[last_quote + 1:] if last_quote >= 0 else segment
                prev_ch = s[start - 1] if start > 0 else ''
                next_ch = s[m.end()] if m.end() < len(s) else ''
                if re.search(r'[A-Za-z]:\\', after_q) and re.match(r'[A-Za-z0-9_.\-]', prev_ch) and re.match(r'[A-Za-z0-9_.\-]', next_ch):
                    return slashes + '\\' + nxt
                return slashes + nxt
            return slashes + '\\' + nxt
        return re.sub(r'(\\+)(.)', _repl, s)

    @staticmethod
    def _merge_user_contents(c1: Any, c2: Any) -> Any:
        def _to_blocks(c: Any) -> List[Dict[str, Any]]:
            if isinstance(c, list):
                return list(c)
            txt = str(c or "").strip()
            return [{"type": "text", "text": txt}] if txt else []

        if isinstance(c1, str) and isinstance(c2, str):
            a, b = c1.strip(), c2.strip()
            if a and b:
                return f"{a}\n\n{b}"
            return a or b
        blocks = _to_blocks(c1) + _to_blocks(c2)
        return blocks if blocks else ""

    @classmethod
    def sanitize_messages(cls, messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Normalize message list for strict Jinja chat templates (single system@0, merged users, paired tool_calls)."""
        sys_parts: List[str] = []
        non_sys: List[Dict[str, Any]] = []
        seen_non_sys = False
        for msg in (messages or []):
            if not isinstance(msg, dict):
                continue
            role = str(msg.get("role") or "user").strip().lower()
            content = msg.get("content")
            if role == "system":
                txt = str(content or "").strip()
                if not txt:
                    continue
                if not seen_non_sys:
                    sys_parts.append(txt)
                else:
                    non_sys.append({"role": "user", "content": f"[System Note]\n{txt}"})
            else:
                seen_non_sys = True
                non_sys.append(dict(msg))

        out: List[Dict[str, Any]] = []
        if sys_parts:
            out.append({"role": "system", "content": "\n\n".join(sys_parts)})

        active_tc_ids: List[str] = []
        pending_tc_names: Dict[str, str] = {}

        def _flush_open_tcs() -> None:
            for tid in active_tc_ids:
                out.append({
                    "role": "tool",
                    "tool_call_id": tid,
                    "name": pending_tc_names.get(tid, "tool"),
                    "content": "(skipped)",
                })
            active_tc_ids.clear()
            pending_tc_names.clear()

        for msg in non_sys:
            role = str(msg.get("role") or "user").strip().lower()
            if role != "tool" and active_tc_ids:
                _flush_open_tcs()
            if role == "assistant":
                tcs = msg.get("tool_calls")
                norm_tcs: List[Dict[str, Any]] = []
                if isinstance(tcs, list):
                    for idx, tc in enumerate(tcs):
                        if not isinstance(tc, dict):
                            continue
                        fn = tc.get("function") if isinstance(tc.get("function"), dict) else {}
                        fn_name = str(fn.get("name") or tc.get("name") or "").strip()
                        if not fn_name:
                            continue
                        tc_id = str(tc.get("id") or f"call_{idx}").strip() or f"call_{idx}"
                        raw_args = fn.get("arguments", tc.get("arguments", "{}"))
                        if isinstance(raw_args, dict):
                            args_str = json.dumps(raw_args, ensure_ascii=False)
                        else:
                            args_str = str(raw_args if raw_args is not None else "{}")
                        norm_tcs.append({
                            "id": tc_id,
                            "type": "function",
                            "function": {"name": fn_name, "arguments": args_str},
                        })
                clean_content = msg.get("content")
                if norm_tcs:
                    active_tc_ids = [t["id"] for t in norm_tcs]
                    pending_tc_names = {t["id"]: t["function"]["name"] for t in norm_tcs}
                    out.append({
                        "role": "assistant",
                        "content": clean_content if clean_content else None,
                        "tool_calls": norm_tcs,
                    })
                else:
                    active_tc_ids = []
                    pending_tc_names = {}
                    txt = str(clean_content or "").strip()
                    if txt:
                        out.append({"role": "assistant", "content": txt})
            elif role == "tool":
                tc_id = str(msg.get("tool_call_id") or "").strip()
                if not tc_id or tc_id not in active_tc_ids:
                    continue
                active_tc_ids.remove(tc_id)
                pending_tc_names.pop(tc_id, None)
                t_name = str(msg.get("name") or "").strip()
                t_content = str(msg.get("content") or "(empty)").strip() or "(empty)"
                tool_msg: Dict[str, Any] = {
                    "role": "tool",
                    "tool_call_id": tc_id,
                    "content": t_content,
                }
                if t_name:
                    tool_msg["name"] = t_name
                out.append(tool_msg)
            else:
                active_tc_ids = []
                pending_tc_names = {}
                c_val = msg.get("content")
                if not c_val and not isinstance(c_val, list):
                    continue
                if out and out[-1].get("role") == "user":
                    out[-1] = {"role": "user", "content": cls._merge_user_contents(out[-1].get("content"), c_val)}
                else:
                    out.append({"role": "user", "content": c_val})
        if active_tc_ids:
            _flush_open_tcs()
        return out

    def _post_stream_turn(
        self,
        path: str,
        payload: Dict[str, Any],
        on_thought_update: Optional[Callable[[str], None]] = None,
        my_gen: Optional[int] = None,
        concise_retry_level: int = 0,
    ) -> Dict[str, Any]:
        if my_gen is None:
            my_gen = self._abort_generation
        if self._aborted or my_gen != self._abort_generation:
            raise RuntimeError("تم إيقاف توليد الموديل فوراً بواسطة المستخدم.")
        full_url = f"{self.base_url}{path}"
        parsed = urllib.parse.urlsplit(full_url)
        scheme = parsed.scheme.lower() if parsed.scheme else "http"
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or (443 if scheme == "https" else 80)
        req_path = parsed.path + (f"?{parsed.query}" if parsed.query else "")

        stream_payload = dict(payload)
        stream_payload["stream"] = True
        body_bytes = json.dumps(stream_payload).encode("utf-8")
        headers = dict(self._get_headers())
        headers["Content-Length"] = str(len(body_bytes))

        conn = None
        resp = None
        try:
            sock_timeout = max(300.0, float(self.timeout or 600.0))
            if scheme == "https":
                import ssl
                conn = http.client.HTTPSConnection(host, port, timeout=sock_timeout, context=ssl.create_default_context())
            else:
                conn = http.client.HTTPConnection(host, port, timeout=sock_timeout)

            with self._conn_lock:
                if self._aborted or my_gen != self._abort_generation:
                    raise RuntimeError("تم إيقاف توليد الموديل فوراً بواسطة المستخدم.")
                self._active_conn = conn

            conn.request("POST", req_path, body=body_bytes, headers=headers)
            resp = conn.getresponse()
            with self._conn_lock:
                if self._aborted or my_gen != self._abort_generation:
                    raise RuntimeError("تم إيقاف توليد الموديل فوراً بواسطة المستخدم.")
                self._active_resp = resp

            if resp.status >= 400:
                raw_data = resp.read().decode("utf-8", errors="replace")
                raise RuntimeError(f"HTTP {resp.status} from LLM server: {raw_data}")

            content_parts: List[str] = []
            reasoning_parts: List[str] = []
            tc_acc: Dict[int, Dict[str, Any]] = {}
            finish_reason = ""
            stream_usage: Optional[Dict[str, Any]] = None
            last_emit_ts = 0.0
            last_emitted_thought = ""
            last_checked_kb = 0

            while True:
                if self._aborted or my_gen != self._abort_generation:
                    logger.info("LLM stream aborted by user. Disconnecting socket immediately.")
                    raise RuntimeError("تم إيقاف توليد الموديل فوراً بواسطة المستخدم.")
                line = resp.readline()
                if not line:
                    break
                line_str = line.decode("utf-8", errors="replace").strip()
                if not line_str or line_str.startswith(":"):
                    continue
                if line_str == "data: [DONE]":
                    break
                if line_str.startswith("data: "):
                    try:
                        chunk = json.loads(line_str[6:].strip())
                        if isinstance(chunk, dict) and isinstance(chunk.get("usage"), dict):
                            stream_usage = dict(chunk["usage"])
                        choices = chunk.get("choices") or []
                        if not choices:
                            continue
                        ch0 = choices[0]
                        if ch0.get("finish_reason"):
                            finish_reason = str(ch0["finish_reason"])
                        delta = ch0.get("delta") or {}
                        c = delta.get("content")
                        if c:
                            content_parts.append(c)
                        r = delta.get("reasoning_content") or delta.get("reasoning")
                        if r:
                            reasoning_parts.append(r)
                        for tc in (delta.get("tool_calls") or []):
                            idx = int(tc.get("index", 0) or 0)
                            entry = tc_acc.setdefault(idx, {
                                "id": f"call_{idx}",
                                "type": "function",
                                "function": {"name": "", "arguments": ""},
                            })
                            if tc.get("id"):
                                entry["id"] = str(tc["id"])
                            fn = tc.get("function") or {}
                            if fn.get("name"):
                                entry["function"]["name"] += str(fn["name"])
                            if fn.get("arguments"):
                                entry["function"]["arguments"] += str(fn["arguments"])

                        if on_thought_update is not None and (c or r or delta.get("tool_calls")):
                            now_ts = time.monotonic()
                            if now_ts - last_emit_ts >= 0.18:
                                r_txt = "".join(reasoning_parts).strip()[-1500:]
                                c_joined = "".join(content_parts)
                                if not r_txt and "<think>" in c_joined:
                                    m_th = re.search(r"<think>(.*?)(?:</think>|$)", c_joined, re.DOTALL)
                                    if m_th:
                                        r_txt = m_th.group(1).strip()[-1500:]
                                if not r_txt and tc_acc:
                                    first_name = next((v["function"]["name"] for v in tc_acc.values() if v["function"]["name"]), "")
                                    if first_name:
                                        from core.capabilities import capabilities
                                        from core.strings import t_msg
                                        r_txt = t_msg("preparing_tool", getattr(capabilities, "ui_language", "en") or "en", tool=first_name)
                                if r_txt and r_txt != last_emitted_thought:
                                    last_emitted_thought = r_txt
                                    last_emit_ts = now_ts
                                    try:
                                        on_thought_update(r_txt)
                                    except Exception:
                                        pass

                        # Circuit breaker: halt runaway reasoning loops before context/token exhaustion
                        if not tc_acc:
                            r_len = sum(len(x) for x in reasoning_parts)
                            c_cur = ""
                            if r_len == 0 and content_parts:
                                c_cur = "".join(content_parts)
                                if "<think>" in c_cur and "</think>" not in c_cur:
                                    r_len = len(c_cur) - c_cur.find("<think>")
                            if not content_parts or (c_cur and "<think>" in c_cur and "</think>" not in c_cur):
                                cur_kb = r_len // 1000
                                if cur_kb > last_checked_kb:
                                    last_checked_kb = cur_kb
                                    if concise_retry_level >= 1 and r_len >= 4500:
                                        logger.warning(f"Aborting runaway thinking on retry ({r_len} chars, level={concise_retry_level}).")
                                        finish_reason = "thinking_budget_exceeded"
                                        break
                                    if concise_retry_level == 0:
                                        r_joined = "".join(reasoning_parts) or c_cur
                                        if r_len >= 7000 and len(re.findall(r"(?m)^\s*\d+\.\s+", r_joined)) >= 35:
                                            logger.warning(f"Aborting runaway numbered-list thinking ({r_len} chars).")
                                            finish_reason = "thinking_budget_exceeded"
                                            break
                                        if r_len >= 24000:
                                            logger.warning(f"Aborting excessive thinking stream ({r_len} chars).")
                                            finish_reason = "thinking_budget_exceeded"
                                            break
                    except Exception:
                        pass

            content = "".join(content_parts)
            reasoning = "".join(reasoning_parts)
            raw_tool_calls = [tc_acc[k] for k in sorted(tc_acc.keys())]
            tc_chars = sum(len(str(t["function"]["name"]) + str(t["function"]["arguments"])) for t in raw_tool_calls)
            if stream_usage and stream_usage.get("total_tokens"):
                self.last_usage = stream_usage
                self.total_tokens_accumulated += int(stream_usage.get("total_tokens") or 0)
            else:
                comp_est = max(1, (len(content) + len(reasoning) + tc_chars) // 4)
                prompt_est = max(50, len(body_bytes) // 4)
                self.last_usage = {
                    "prompt_tokens": prompt_est,
                    "completion_tokens": comp_est,
                    "total_tokens": prompt_est + comp_est,
                }
                self.total_tokens_accumulated += comp_est

            return {
                "content": content,
                "reasoning_content": reasoning,
                "tool_calls": raw_tool_calls,
                "finish_reason": finish_reason,
                "usage": dict(self.last_usage),
            }
        except (http.client.RemoteDisconnected, ConnectionResetError, BrokenPipeError, OSError) as sock_err:
            if self._aborted or my_gen != self._abort_generation:
                logger.info("LLM socket closed due to abort.")
                raise RuntimeError("تم إيقاف توليد الموديل فوراً بواسطة المستخدم.") from sock_err
            raise
        finally:
            with self._conn_lock:
                if self._active_conn is conn:
                    self._active_conn = None
                if self._active_resp is resp:
                    self._active_resp = None
            for obj in (resp, conn):
                if obj:
                    try:
                        obj.close()
                    except Exception:
                        pass

    def _post_turn(self, path: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        result = self._post(path, payload)
        choice = (result.get("choices") or [{}])[0]
        msg = choice.get("message") or {}
        return {
            "content": str(msg.get("content") or ""),
            "reasoning_content": str(msg.get("reasoning_content") or msg.get("reasoning") or ""),
            "tool_calls": list(msg.get("tool_calls") or []),
            "finish_reason": str(choice.get("finish_reason") or ""),
            "usage": dict(result.get("usage") or self.last_usage or {}),
        }

    def _extract_text_tool_calls(self, text: str) -> Tuple[str, List[Dict[str, Any]]]:
        """Extract raw tool calls emitted in content text when the server fails to parse JSON into delta.tool_calls."""
        if not text:
            return "", []
        extracted: List[Dict[str, Any]] = []
        cleaned = text

        def _parse_json_obj(raw_s: str) -> Optional[Dict[str, Any]]:
            s = (raw_s or "").strip()
            if not s:
                return None
            for cand in (s, self._fix_invalid_escapes_text(s)):
                try:
                    obj = json.loads(cand, strict=False)
                    if isinstance(obj, dict):
                        return obj
                except Exception:
                    pass
            return None

        def _coerce_param_val(val_s: str) -> Any:
            s = val_s.strip()
            if s in ("true", "false"):
                return s == "true"
            if s == "null":
                return None
            if re.fullmatch(r"-?\d+", s):
                try:
                    return int(s)
                except Exception:
                    return s
            if re.fullmatch(r"-?\d+\.\d+", s):
                try:
                    return float(s)
                except Exception:
                    return s
            if (s.startswith("{") and s.endswith("}")) or (s.startswith("[") and s.endswith("]")):
                for cand in (s, self._fix_invalid_escapes_text(s)):
                    try:
                        return json.loads(cand, strict=False)
                    except Exception:
                        pass
            return s

        # Pattern 1: Qwen3 XML format (<tool_call><function=name><parameter=k>v</parameter></function></tool_call>)
        p1_full = re.compile(r"<tool_call>\s*<function=([a-zA-Z0-9_.\-]+)>([\s\S]*?)(?:</function>)?\s*(?:</tool_call>|$)")
        p1_bare = re.compile(r"<function=([a-zA-Z0-9_.\-]+)>([\s\S]*?)</function>")
        param_re = re.compile(r"<parameter=([a-zA-Z0-9_.\-]+)>([\s\S]*?)</parameter>")

        for pat in (p1_full, p1_bare):
            def _repl_p1(m: re.Match) -> str:
                fname = m.group(1).strip()
                body = m.group(2) or ""
                args_dict: Dict[str, Any] = {}
                params = param_re.findall(body)
                if params:
                    for pk, pv in params:
                        args_dict[pk.strip()] = _coerce_param_val(pv)
                elif body.strip().startswith("{"):
                    parsed = _parse_json_obj(body)
                    if parsed is not None:
                        args_dict = parsed
                idx = len(extracted)
                extracted.append({
                    "id": f"txt_call_{idx}",
                    "type": "function",
                    "function": {"name": fname, "arguments": json.dumps(args_dict, ensure_ascii=False)},
                })
                return ""
            cleaned = pat.sub(_repl_p1, cleaned)

        # Pattern 2: Qwen / Hermes JSON-in-XML (<tool_call>{...}</tool_call>)
        p2_closed = re.compile(r"<tool_call>\s*(\{[\s\S]*?\})\s*</tool_call>")
        p2_unclosed = re.compile(r"<tool_call>\s*(\{[\s\S]*\})\s*$")

        for pat in (p2_closed, p2_unclosed):
            def _repl_p2(m: re.Match) -> str:
                obj = _parse_json_obj(m.group(1))
                if not obj:
                    return m.group(0)
                fname = str(obj.get("name") or (obj.get("function") or {}).get("name") or "").strip()
                if not fname:
                    return m.group(0)
                raw_a = obj.get("arguments", obj.get("args", obj.get("parameters", {})))
                if isinstance(raw_a, str):
                    args_dict = _parse_json_obj(raw_a) or {}
                elif isinstance(raw_a, dict):
                    args_dict = dict(raw_a)
                else:
                    args_dict = {}
                idx = len(extracted)
                extracted.append({
                    "id": f"txt_call_{idx}",
                    "type": "function",
                    "function": {"name": fname, "arguments": json.dumps(args_dict, ensure_ascii=False)},
                })
                return ""
            cleaned = pat.sub(_repl_p2, cleaned)

        # Pattern 3: Standalone JSON tool call object in content (no "done" key)
        if not extracted:
            stripped = cleaned.strip()
            fence_m = re.fullmatch(r"```(?:json)?\s*([\s\S]*?)\s*```", stripped, flags=re.IGNORECASE)
            candidate = fence_m.group(1).strip() if fence_m else stripped
            if candidate.startswith("{") and candidate.endswith("}"):
                obj = _parse_json_obj(candidate)
                if obj and "done" not in obj:
                    fname = str(obj.get("name") or (obj.get("function") or {}).get("name") or "").strip()
                    has_args_key = any(k in obj for k in ("arguments", "args"))
                    if fname and re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*", fname) and has_args_key:
                        raw_a = obj.get("arguments", obj.get("args", {}))
                        if isinstance(raw_a, str):
                            args_dict = _parse_json_obj(raw_a) or {}
                        elif isinstance(raw_a, dict):
                            args_dict = dict(raw_a)
                        else:
                            args_dict = {}
                        extracted.append({
                            "id": "txt_call_0",
                            "type": "function",
                            "function": {"name": fname, "arguments": json.dumps(args_dict, ensure_ascii=False)},
                        })
                        cleaned = ""

        return cleaned.strip(), extracted

    def _parse_native_turn_result(self, raw: Dict[str, Any]) -> Dict[str, Any]:
        content = str(raw.get("content") or "")
        thought = str(raw.get("reasoning_content") or "").strip()
        if "<think>" in content:
            th_matches = re.findall(r"<think>(.*?)(?:</think>|(?=<tool_call\b)|(?=<function=)|$)", content, flags=re.DOTALL)
            if th_matches and not thought:
                thought = "\n".join(m.strip() for m in th_matches if m.strip())
            content = re.sub(r"<think>.*?(?:</think>|(?=<tool_call\b)|(?=<function=)|$)", "", content, flags=re.DOTALL).strip()
        else:
            content = content.strip()
        full_thought = thought[:24000]
        thought = thought[:1500]

        raw_tc_list = list(raw.get("tool_calls") or [])
        if not raw_tc_list and content:
            content, text_tcs = self._extract_text_tool_calls(content)
            if text_tcs:
                raw_tc_list = text_tcs

        parsed_calls: List[Dict[str, Any]] = []
        raw_tcs_out: List[Dict[str, Any]] = []
        for idx, tc in enumerate(raw_tc_list):
            if not isinstance(tc, dict):
                continue
            fn = tc.get("function") if isinstance(tc.get("function"), dict) else {}
            name = str(fn.get("name") or tc.get("name") or "").strip()
            if not name:
                continue
            tc_id = str(tc.get("id") or f"call_{idx}").strip() or f"call_{idx}"
            raw_args = fn.get("arguments", tc.get("arguments", "{}"))
            args_dict: Dict[str, Any] = {}
            parse_err = ""
            if isinstance(raw_args, dict):
                args_dict = dict(raw_args)
                raw_args_str = json.dumps(args_dict, ensure_ascii=False)
            else:
                raw_args_str = str(raw_args if raw_args is not None else "{}").strip() or "{}"
                parsed_ok = None
                for cand in (raw_args_str, self._fix_invalid_escapes_text(raw_args_str)):
                    try:
                        obj = json.loads(cand, strict=False)
                        if isinstance(obj, dict):
                            parsed_ok = obj
                            break
                    except Exception:
                        pass
                if parsed_ok is None:
                    parse_err = "invalid_tool_arguments_json"
                else:
                    args_dict = parsed_ok
            parsed_calls.append({
                "id": tc_id,
                "name": name,
                "args": args_dict,
                "raw_arguments": raw_args_str,
                "parse_error": parse_err,
            })
            raw_tcs_out.append({
                "id": tc_id,
                "type": "function",
                "function": {"name": name, "arguments": raw_args_str},
            })

        return {
            "thought": thought,
            "full_thought": full_thought,
            "content": content,
            "tool_calls": parsed_calls,
            "raw_tool_calls": raw_tcs_out,
            "finish_reason": str(raw.get("finish_reason") or ""),
            "usage": dict(raw.get("usage") or {}),
        }

    @staticmethod
    def _write_llm_trace(
        *,
        model: str,
        base_url: str,
        clean_msgs: List[Dict[str, Any]],
        tools: Optional[List[Dict[str, Any]]],
        temperature: float,
        parsed: Optional[Dict[str, Any]] = None,
        error: str = "",
    ) -> None:
        """Best-effort compact rolling trace (last 30 turns) in data/llm_trace.jsonl."""
        try:
            import os as _os
            trace_path = _os.path.join("data", "llm_trace.jsonl")
            _os.makedirs("data", exist_ok=True)
            msg_summary = []
            for m in clean_msgs:
                c = m.get("content")
                if isinstance(c, list):
                    c = " ".join(str(p.get("text", "")) for p in c if isinstance(p, dict))
                entry: Dict[str, Any] = {"role": m.get("role"), "preview": str(c or "")[:200]}
                if m.get("tool_calls"):
                    entry["tool_calls"] = [
                        (tc.get("function") or {}).get("name")
                        for tc in m["tool_calls"]
                        if isinstance(tc, dict)
                    ]
                msg_summary.append(entry)
            rec: Dict[str, Any] = {
                "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "model": model,
                "base_url": base_url,
                "tools_count": len(tools or []),
                "tool_names": [(t.get("function") or {}).get("name") for t in (tools or []) if isinstance(t, dict)],
                "temperature": temperature,
                "messages_summary": msg_summary,
                "parsed_tool_calls": [
                    {"name": tc.get("name"), "args": tc.get("args"), "parse_error": tc.get("parse_error")}
                    for tc in ((parsed or {}).get("tool_calls") or [])
                ],
                "content_preview": str((parsed or {}).get("content") or "")[:240],
                "error": str(error or "")[:300],
            }
            lines: List[str] = []
            if _os.path.isfile(trace_path):
                with open(trace_path, "r", encoding="utf-8", errors="replace") as rf:
                    lines = [ln for ln in rf.read().splitlines() if ln.strip()]
            lines.append(json.dumps(rec, ensure_ascii=False))
            lines = lines[-30:]
            with open(trace_path, "w", encoding="utf-8") as wf:
                wf.write("\n".join(lines) + "\n")
        except Exception:
            pass

    async def chat_turn(
        self,
        messages: List[Dict[str, Any]],
        tools: Optional[List[Dict[str, Any]]] = None,
        temperature: float = 0.0,
        on_thought_update: Optional[Callable[[str], None]] = None,
        concise_retry_level: int = 0,
    ) -> Optional[Dict[str, Any]]:
        """Execute a native multi-turn OpenAI chat/tool-calling step cleanly with automatic legacy fallback."""
        model_key = (self.base_url, self.model_name)
        if model_key in getattr(self, "_native_tools_unsupported", set()):
            return {"_fallback_legacy": True}

        clean_msgs = self.sanitize_messages(messages)
        payload: Dict[str, Any] = {
            "model": self.model_name,
            "messages": clean_msgs,
            "temperature": temperature,
            "max_tokens": getattr(self, "max_tokens", 16384),
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        self._apply_reasoning_params(payload)

        loop = asyncio.get_running_loop()
        self.last_error = None
        with self._conn_lock:
            self._aborted = False
            my_gen = self._abort_generation

        def _is_tools_unsupported(msg: str) -> bool:
            low = (msg or "").lower()
            if not any(code in low for code in ("400", "422", "501", "not supported", "unrecognized")):
                return False
            return bool(tools) and any(
                k in low for k in ("tool", "function", "tool_choice", "unsupported", "unrecognized", "template", "schema")
            )

        try:
            raw = await loop.run_in_executor(
                self._executor,
                self._post_stream_turn,
                "/chat/completions",
                payload,
                on_thought_update,
                my_gen,
                concise_retry_level,
            )
            parsed_turn = self._parse_native_turn_result(raw)
            self._write_llm_trace(
                model=self.model_name,
                base_url=self.base_url,
                clean_msgs=clean_msgs,
                tools=tools,
                temperature=temperature,
                parsed=parsed_turn,
            )
            return parsed_turn
        except Exception as e:
            err_str = str(e)
            if self._aborted or my_gen != self._abort_generation or "بواسطة المستخدم" in err_str:
                self.last_error = "تم إيقاف التوليد فوراً."
                raise asyncio.CancelledError("LLM generation was aborted by user.") from e

            # Auto-recover stale model name on local server
            if ("404" in err_str or "model" in err_str.lower()) and "tool" not in err_str.lower():
                try:
                    old_model = self.model_name
                    if await self.check_connection() and self.model_name != old_model and my_gen == self._abort_generation:
                        payload["model"] = self.model_name
                        raw = await loop.run_in_executor(
                            self._executor,
                            self._post_stream_turn,
                            "/chat/completions",
                            payload,
                            on_thought_update,
                            my_gen,
                        )
                        return self._parse_native_turn_result(raw)
                except Exception:
                    pass

            if _is_tools_unsupported(err_str):
                logger.warning(f"Model/server does not support native OpenAI tools ({err_str[:180]}); switching to legacy mode.")
                self._native_tools_unsupported.add(model_key)
                return {"_fallback_legacy": True}

            # Fallback to non-streaming POST turn if stream parameter/reasoning keys fail or stream stalls/times out
            is_timeout = "timed out" in err_str.lower() or isinstance(e, (TimeoutError, socket.timeout))
            if is_timeout or any(k in err_str.lower() for k in ("stream", "400", "402", "422")):
                try:
                    fb_payload = dict(payload)
                    if "402" in err_str or "max_tokens" in err_str.lower() or "credits" in err_str.lower():
                        fb_payload["max_tokens"] = 2048
                    for _k in ("reasoning_effort", "reasoning", "chat_template_kwargs", "think"):
                        fb_payload.pop(_k, None)
                    raw = await loop.run_in_executor(self._executor, self._post_turn, "/chat/completions", fb_payload)
                    return self._parse_native_turn_result(raw)
                except Exception as post_err:
                    err_str = str(post_err)
                    if self._aborted or my_gen != self._abort_generation or "بواسطة المستخدم" in err_str:
                        self.last_error = "تم إيقاف التوليد فوراً."
                        raise asyncio.CancelledError("LLM generation was aborted by user.") from post_err
                    if _is_tools_unsupported(err_str):
                        logger.warning(f"Model/server does not support native OpenAI tools ({err_str[:180]}); switching to legacy mode.")
                        self._native_tools_unsupported.add(model_key)
                        return {"_fallback_legacy": True}

            logger.error(f"LLM chat_turn failed: {err_str}")
            self.last_error = self._format_llm_error(err_str)
            self._write_llm_trace(
                model=self.model_name,
                base_url=self.base_url,
                clean_msgs=clean_msgs,
                tools=tools,
                temperature=temperature,
                error=err_str,
            )
            return None

    async def get_decision(
        self,
        system_prompt: str,
        user_content: Any,
        on_thought_update: Optional[Callable[[str], None]] = None,
    ) -> Optional[Dict[str, Any]]:
        messages: List[Dict[str, Any]] = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ]

        # For local OpenAI-compatible servers (LM Studio / Ollama / vLLM / llama.cpp),
        # prefilling the assistant turn with "{" bypasses 400+ redundant internal reasoning tokens
        # (since our JSON schema already starts with the "thought" field) and accelerates step latency by 5-10x.
        url_low = (self.base_url or "").lower()
        is_local_server = any(h in url_low for h in ("127.0.0.1", "localhost", ":1234", ":11434", ":8000", ":8080"))
        effort_low = str(getattr(self, "reasoning_effort", "") or "").lower() == "low"
        use_prefill = is_local_server and (not bool(getattr(self, "reasoning_enabled", False)) or effort_low)
        if use_prefill:
            messages.append({"role": "assistant", "content": "{"})

        response_text = await self.chat_completion(messages, response_format=None, on_thought_update=on_thought_update)
        if not response_text and use_prefill and not self._aborted:
            # Fallback if provider rejects trailing assistant message
            messages.pop()
            use_prefill = False
            response_text = await self.chat_completion(messages, response_format=None, on_thought_update=on_thought_update)

        if not response_text:
            if self._aborted:
                raise asyncio.CancelledError("LLM generation was aborted by user.")
            return None

        if use_prefill:
            stripped = response_text.lstrip()
            if not stripped.startswith("{") and not stripped.startswith("<think>"):
                response_text = "{" + response_text

        logger.debug(f"LLM Response: {response_text}")
        decision = self._extract_json(response_text)
        if decision is None:
            logger.error(f"Failed to parse LLM response as JSON: {response_text}")
        return decision