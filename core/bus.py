import asyncio
import json
import logging
import os
from typing import Dict, Set, List, Callable, Any, Optional
import websockets
from websockets.exceptions import ConnectionClosed
from core.messages import Message, StateChange, Thought, FreezeEvent

logger = logging.getLogger("BusManager")


class BusManager:
    """
    Asynchronous WebSocket server manager for cross-process communications.
    Handles state broadcasts and incoming client commands.
    """
    def __init__(self, host: str, port: int, freeze_controller: Any):
        self.host = host
        self.port = port
        self.freeze_controller = freeze_controller
        self.clients: Set[Any] = set()
        self.subscribers: Dict[str, List[Callable]] = {}
        
        # Engine execution hooks
        self.goal_handler: Optional[Callable] = None
        self.clear_handler: Optional[Callable] = None
        self.steer_handler: Optional[Callable] = None
        self.pop_queue_handler: Optional[Callable] = None
        self.clear_queue_handler: Optional[Callable] = None
        self.stop_handler: Optional[Callable] = None
        self.compact_handler: Optional[Callable] = None
        self.permission_handler: Optional[Callable] = None
        self.model_handler: Optional[Callable] = None
        self.provider_config_handler: Optional[Callable] = None
        self.security_handler: Optional[Callable] = None
        self.capabilities_handler: Optional[Callable] = None
        self.auto_reviewer_handler: Optional[Callable] = None
        self.workspace_handler: Optional[Callable] = None
        self.session_manager: Optional[Any] = None
        self.whatsapp_handler: Optional[Callable] = None
        self.tool_registry: Optional[Any] = None
        
        self.listeners: List[Callable] = []

    async def _safe_send(self, client: Any, payload: str) -> None:
        """Send payload with a strict 5s timeout, evicting dead/half-open clients immediately."""
        try:
            await asyncio.wait_for(client.send(payload), timeout=5.0)
        except Exception:
            self.clients.discard(client)

    async def broadcast_raw(self, payload: Dict[str, Any]):
        """Broadcasts an arbitrary JSON payload (dict) to all connected clients safely."""
        if not self.clients:
            return
        msg_json = json.dumps(payload, ensure_ascii=False)
        await asyncio.gather(*[self._safe_send(c, msg_json) for c in list(self.clients)], return_exceptions=True)

    def add_listener(self, listener: Callable):
        if listener not in self.listeners:
            self.listeners.append(listener)

    async def publish(self, message: Message):
        """Broadcasts a message to registered listeners and connected clients."""
        for listener in self.listeners:
            try:
                res = listener(message)
                if asyncio.iscoroutine(res):
                    await res
            except Exception as e:
                logger.debug(f"Listener notification error: {e}")

        if not self.clients:
            return

        msg_json = message.model_dump_json()
        await asyncio.gather(*[self._safe_send(c, msg_json) for c in list(self.clients)], return_exceptions=True)

    async def handler(self, websocket):
        self.clients.add(websocket)
        logger.info(f"New client connected. Total clients: {len(self.clients)}")
        try:
            async for message in websocket:
                try:
                    data = json.loads(message)
                except json.JSONDecodeError:
                    logger.warning(f"Ignoring non-JSON message: {message!r}")
                    continue
                msg_type = data.get("type")
                
                if msg_type == "resume":
                    logger.info("Received resume command from client.")
                    self.freeze_controller.resume()

                elif msg_type == "goal":
                    goal = data.get("content")
                    context = data.get("context")
                    image_data = data.get("image")
                    session_id = data.get("session_id")
                    ui_lang = data.get("language")
                    req_max_steps = data.get("max_steps")
                    try:
                        from core.capabilities import capabilities as _caps
                        if ui_lang:
                            setattr(_caps, "ui_language", str(ui_lang).strip().lower()[:2])
                        if req_max_steps is not None:
                            ms_val = max(5, min(60, int(req_max_steps)))
                            setattr(_caps, "max_steps", ms_val)
                        if isinstance(data.get("extra_roots"), list):
                            _caps.set_extra_roots(data.get("extra_roots"))
                        if "auto_compact_context" in data:
                            _caps.auto_compact_context = bool(data.get("auto_compact_context"))
                        if "compaction_threshold" in data:
                            _caps.compaction_threshold = max(40, min(95, int(data.get("compaction_threshold") or 75)))
                    except Exception:
                        pass
                    if self.goal_handler:
                        import inspect
                        sig = inspect.signature(self.goal_handler)
                        params_count = len(sig.parameters)
                        if params_count >= 4:
                            res = self.goal_handler(goal, context, image_data, session_id)
                        elif params_count >= 3:
                            res = self.goal_handler(goal, context, image_data)
                        elif params_count >= 2 and context is not None:
                            res = self.goal_handler(goal, context)
                        else:
                            res = self.goal_handler(goal)
                        if asyncio.iscoroutine(res):
                            await res
                    else:
                        logger.warning("Received goal but no goal_handler registered.")

                elif msg_type == "steer":
                    directive = data.get("content")
                    if self.steer_handler:
                        res = self.steer_handler(directive)
                        if asyncio.iscoroutine(res):
                            await res
                    else:
                        logger.warning("Received steer but no steer_handler registered.")

                elif msg_type == "steer_queued_goal":
                    directive = data.get("content", "")
                    idx = data.get("index", 0)
                    if self.pop_queue_handler:
                        res_pop = self.pop_queue_handler(directive, idx)
                        if asyncio.iscoroutine(res_pop):
                            await res_pop
                    if self.steer_handler and directive:
                        res = self.steer_handler(directive)
                        if asyncio.iscoroutine(res):
                            await res

                elif msg_type == "remove_queued_goal":
                    content = data.get("content", "")
                    idx = data.get("index", 0)
                    if self.pop_queue_handler:
                        res = self.pop_queue_handler(content, idx)
                        if asyncio.iscoroutine(res):
                            await res

                elif msg_type == "clear_queue":
                    if self.clear_queue_handler:
                        res = self.clear_queue_handler()
                        if asyncio.iscoroutine(res):
                            await res

                elif msg_type == "stop":
                    if self.stop_handler:
                        res = self.stop_handler()
                        if asyncio.iscoroutine(res):
                            await res
                    else:
                        logger.warning("Received stop but no stop_handler registered.")

                elif msg_type == "clear":
                    logger.info("Received clear command: resetting engine session.")
                    if self.clear_handler:
                        res = self.clear_handler()
                        if asyncio.iscoroutine(res):
                            await res
                    await websocket.send(json.dumps({
                        "type": "session_cleared",
                        "status": "ok"
                    }))

                elif msg_type == "compact":
                    if self.compact_handler:
                        ctx = data.get("context")
                        async def _run_compact(handler=self.compact_handler, conv_ctx=ctx):
                            try:
                                import inspect as _inspect
                                sig = _inspect.signature(handler)
                                if "conversation_context" in sig.parameters:
                                    res = handler(conversation_context=conv_ctx)
                                else:
                                    res = handler()
                                if asyncio.iscoroutine(res):
                                    await res
                            except Exception as exc:
                                logger.error(f"Compact handler error: {exc}")
                                try:
                                    await self.broadcast_raw({
                                        "type": "compact_status",
                                        "active": False,
                                        "ok": False,
                                        "compacted": False,
                                        "message": f"⚠️ تعذر ضغط السياق: {exc}",
                                        "engine_busy": False,
                                    })
                                    await self.broadcast_raw({"type": "state_change", "state": "idle", "force": True})
                                except Exception:
                                    pass
                        asyncio.create_task(_run_compact())
                    else:
                        logger.warning("Received compact but no compact_handler registered.")
                        await self.broadcast_raw({
                            "type": "compact_status",
                            "active": False,
                            "ok": False,
                            "compacted": False,
                            "message": "⚠️ تعذر ضغط السياق: المعالج غير مسجل.",
                            "engine_busy": False,
                        })
                        await self.broadcast_raw({"type": "state_change", "state": "idle", "force": True})

                elif msg_type == "set_language":
                    from core.capabilities import capabilities as _caps
                    new_lang = str(data.get("language") or "en").strip().lower()[:2]
                    if new_lang not in ("ar", "en", "de"):
                        new_lang = "en"
                    setattr(_caps, "ui_language", new_lang)
                    logger.info(f"BusManager: UI language synced -> {new_lang}")
                    await websocket.send(json.dumps({
                        "type": "language_updated",
                        "language": new_lang,
                    }))

                elif msg_type == "capabilities":
                    caps = data.get("capabilities", {})
                    from core.capabilities import capabilities
                    if "vision" in caps:
                        capabilities.vision_enabled = bool(caps["vision"])
                    if "mouse" in caps:
                        capabilities.mouse_enabled = bool(caps["mouse"])
                    if self.capabilities_handler:
                        res = self.capabilities_handler(caps)
                        if asyncio.iscoroutine(res):
                            await res
                    logger.info(f"BusManager: Capabilities updated -> Vision={capabilities.vision_enabled}, Mouse={capabilities.mouse_enabled}")
                    await websocket.send(json.dumps({
                        "type": "capabilities_updated",
                        "vision": capabilities.vision_enabled,
                        "mouse": capabilities.mouse_enabled
                    }))

                elif msg_type == "permission_response":
                    cap = data.get("capability")
                    allowed = bool(data.get("allowed"))
                    val = data.get("value")
                    logger.info(f"BusManager: Received permission_response: {cap} = {allowed}")
                    if self.permission_handler:
                        try:
                            res = self.permission_handler(cap, allowed, val)
                        except TypeError:
                            res = self.permission_handler(cap, allowed)
                        if asyncio.iscoroutine(res):
                            await res

                elif msg_type == "set_model":
                    model_name = data.get("model")
                    logger.info(f"BusManager: Updating active model to {model_name}")
                    cw = None
                    if self.model_handler:
                        res = self.model_handler(model_name)
                        if asyncio.iscoroutine(res):
                            cw = await res
                        else:
                            cw = res
                    await websocket.send(json.dumps({
                        "type": "model_updated",
                        "model": model_name,
                        "context_window": cw
                    }))

                elif msg_type == "set_provider_config":
                    provider_name = data.get("provider", "")
                    base_url = data.get("base_url", "")
                    api_key = data.get("api_key", "")
                    model_name = data.get("model", "")
                    logger.info(f"BusManager: Updating provider config -> provider={provider_name}, base_url={base_url}, model={model_name}")
                    cw = None
                    if self.provider_config_handler:
                        res = self.provider_config_handler(provider_name, base_url, api_key, model_name)
                        if asyncio.iscoroutine(res):
                            cw = await res
                        else:
                            cw = res
                    await websocket.send(json.dumps({
                        "type": "provider_config_updated",
                        "provider": provider_name,
                        "base_url": base_url,
                        "model": model_name,
                        "context_window": cw
                    }))

                elif msg_type == "test_provider_connection":
                    provider_name = data.get("provider", "")
                    base_url = data.get("base_url", "")
                    api_key = data.get("api_key", "")
                    logger.info(f"BusManager: Testing provider connection -> provider={provider_name}, base_url={base_url}")
                    from core.llm_client import LLMClient
                    ok, msg, models = await LLMClient.test_connection(base_url, api_key)
                    await websocket.send(json.dumps({
                        "type": "provider_connection_result",
                        "ok": ok,
                        "message": msg,
                        "models": models,
                        "provider": provider_name,
                        "base_url": base_url
                    }))

                elif msg_type == "security_scope":
                    scopes = data.get("scopes", {})
                    logger.info(f"BusManager: Setting security scopes: {scopes}")
                    if self.security_handler:
                        res = self.security_handler(scopes)
                        if asyncio.iscoroutine(res):
                            await res
                    else:
                        from core.capabilities import capabilities
                        capabilities.set_security_scopes(
                            allow_read=scopes.get("allow_read", capabilities.allow_read),
                            allow_write=scopes.get("allow_write", capabilities.allow_write),
                            allow_edit=scopes.get("allow_edit", capabilities.allow_edit),
                            allow_delete=scopes.get("allow_delete", capabilities.allow_delete),
                            allow_system_read=scopes.get("allow_system_read", capabilities.allow_system_read),
                            full_yolo=scopes.get("full_yolo", capabilities.full_yolo)
                        )
                    if isinstance(scopes.get("extra_roots"), list):
                        from core.capabilities import capabilities as _caps
                        _caps.set_extra_roots(scopes.get("extra_roots"))
                    if "auto_compact_context" in scopes or "compaction_threshold" in scopes:
                        from core.capabilities import capabilities as _caps
                        if "auto_compact_context" in scopes:
                            _caps.auto_compact_context = bool(scopes.get("auto_compact_context"))
                        if "compaction_threshold" in scopes:
                            _caps.compaction_threshold = max(40, min(95, int(scopes.get("compaction_threshold") or 75)))
                    await websocket.send(json.dumps({
                        "type": "security_updated",
                        "scopes": scopes
                    }))

                elif msg_type == "set_context_settings":
                    from core.capabilities import capabilities as _caps
                    if "auto_compact_context" in data:
                        _caps.auto_compact_context = bool(data.get("auto_compact_context"))
                    if "compaction_threshold" in data:
                        _caps.compaction_threshold = max(40, min(95, int(data.get("compaction_threshold") or 75)))
                    if getattr(self, "context_settings_handler", None):
                        try:
                            res = self.context_settings_handler(_caps.auto_compact_context, _caps.compaction_threshold)
                            if asyncio.iscoroutine(res):
                                await res
                        except Exception:
                            pass
                    await websocket.send(json.dumps({
                        "type": "context_settings_updated",
                        "auto_compact_context": _caps.auto_compact_context,
                        "compaction_threshold": _caps.compaction_threshold,
                    }))

                elif msg_type == "set_reasoning":
                    enabled = data.get("enabled", None)
                    effort = data.get("effort") or ""
                    logger.info(f"BusManager: Reasoning set enabled={enabled} effort={effort}")
                    if getattr(self, "reasoning_handler", None):
                        res = self.reasoning_handler(enabled, effort)
                        if asyncio.iscoroutine(res):
                            await res
                    await websocket.send(json.dumps({
                        "type": "reasoning_updated",
                        "enabled": enabled,
                        "effort": effort
                    }))

                elif msg_type == "auto_reviewer":
                    active = bool(data.get("enabled"))
                    logger.info(f"BusManager: Auto Reviewer toggled: {active}")
                    if self.auto_reviewer_handler:
                        res = self.auto_reviewer_handler(active)
                        if asyncio.iscoroutine(res):
                            await res
                    await websocket.send(json.dumps({
                        "type": "auto_reviewer_updated",
                        "enabled": active
                    }))

                elif msg_type == "set_workspace":
                    folder = data.get("workspace")
                    logger.info(f"BusManager: Workspace folder set to: {folder}")
                    if self.workspace_handler:
                        res = self.workspace_handler(folder)
                        if asyncio.iscoroutine(res):
                            await res
                    else:
                        from core.capabilities import capabilities
                        capabilities.set_workspace(folder)
                    await websocket.send(json.dumps({
                        "type": "workspace_updated",
                        "workspace": folder
                    }))

                elif msg_type == "calibrate_screen":
                    logger.info("BusManager: Interactive Screen calibration requested.")
                    try:
                        import subprocess, sys
                        calib_script = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "run_calibrator_standalone.py")
                        
                        def _run_calib_proc():
                            logger.info(f"BusManager: Spawning calibrator subprocess: {calib_script}")
                            proc = subprocess.Popen(
                                [sys.executable, calib_script],
                                stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE,
                                text=True
                            )
                            stdout, stderr = proc.communicate()
                            logger.info(f"BusManager: Calibrator finished with code {proc.returncode}. Stderr: {stderr}")
                            res = None
                            for line in stdout.splitlines():
                                if "CALIBRATION_RESULT:" in line:
                                    try:
                                        res = json.loads(line.split("CALIBRATION_RESULT:", 1)[1])
                                    except Exception:
                                        pass
                            return res

                        loop = asyncio.get_running_loop()
                        calib_res = await loop.run_in_executor(None, _run_calib_proc)

                        from core.calibration import calibration_manager
                        calibration_manager.detect_screen_metrics()
                        await websocket.send(json.dumps({
                            "type": "calibration_result",
                            "status": "success",
                            "width": calibration_manager.screen_width,
                            "height": calibration_manager.screen_height,
                            "dpi_scale": calibration_manager.dpi_scale,
                            "interactive_data": calib_res
                        }))
                    except Exception as e:
                        logger.error(f"Error during screen calibration: {e}")
                        await websocket.send(json.dumps({
                            "type": "calibration_result",
                            "status": "error",
                            "error": str(e)
                        }))

                elif msg_type == "transcribe_audio":
                    logger.info("BusManager: Audio transcription requested.")
                    audio_b64 = data.get("audio_data")
                    lang_code = data.get("language", "auto")
                    if not audio_b64:
                        await websocket.send(json.dumps({
                            "type": "transcription_result",
                            "status": "empty",
                            "text": ""
                        }))
                        continue
                    try:
                        import base64
                        from core.stt_whisper import transcribe_wav_sync
                        audio_bytes = base64.b64decode(audio_b64)
                        if not audio_bytes.startswith(b"RIFF"):
                            import subprocess, tempfile
                            with tempfile.NamedTemporaryFile(suffix=".webm", delete=False) as tf_in:
                                tf_in.write(audio_bytes)
                                in_p = tf_in.name
                            out_p = in_p + ".wav"
                            try:
                                subprocess.run(
                                    ["ffmpeg", "-y", "-i", in_p, "-ar", "16000", "-ac", "1", out_p],
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True
                                )
                                with open(out_p, "rb") as wf:
                                    audio_bytes = wf.read()
                            finally:
                                for fp in (in_p, out_p):
                                    try:
                                        os.remove(fp)
                                    except OSError:
                                        pass
                        loop = asyncio.get_running_loop()
                        text, engine_used = await loop.run_in_executor(
                            None, lambda: transcribe_wav_sync(audio_bytes, lang_code=lang_code)
                        )
                        logger.info(f"BusManager: Transcribed successfully ({engine_used}): {text}")
                        await websocket.send(json.dumps({
                            "type": "transcription_result",
                            "status": "success" if text else "empty",
                            "engine": engine_used,
                            "text": text
                        }))
                    except Exception as e:
                        logger.warning(f"BusManager STT warning: {e}")
                        await websocket.send(json.dumps({
                            "type": "transcription_result",
                            "status": "error",
                            "error": str(e)
                        }))

                elif msg_type == "get_sessions":
                    from core.sessions import SessionManager
                    sm = self.session_manager or SessionManager()
                    sessions = sm.get_all_sessions()
                    await websocket.send(json.dumps({
                        "type": "sessions_list",
                        "sessions": sessions
                    }))

                elif msg_type == "save_session":
                    from core.sessions import SessionManager
                    sm = self.session_manager or SessionManager()
                    session_data = data.get("session")
                    if session_data:
                        sm.save_or_update_session(session_data)
                        sessions = sm.get_all_sessions()
                        await websocket.send(json.dumps({
                            "type": "sessions_list",
                            "sessions": sessions
                        }))

                elif msg_type == "delete_session":
                    from core.sessions import SessionManager
                    sm = self.session_manager or SessionManager()
                    sess_id = data.get("id")
                    if sess_id:
                        sm.delete_session(sess_id)
                        sessions = sm.get_all_sessions()
                        await websocket.send(json.dumps({
                            "type": "sessions_list",
                            "sessions": sessions
                        }))

                elif msg_type == "select_directory":
                    purpose = data.get("purpose", "project")
                    def _pick_folder():
                        try:
                            import tkinter as tk
                            from tkinter import filedialog
                            root = tk.Tk()
                            root.withdraw()
                            root.attributes('-topmost', True)
                            folder_selected = filedialog.askdirectory(title="اختر مجلد المشروع البرمجي - Select Project Folder")
                            root.destroy()
                            return folder_selected or None
                        except Exception as e:
                            logger.error(f"Native folder picker error: {e}")
                            return None
                    loop = asyncio.get_running_loop()
                    chosen_path = await loop.run_in_executor(None, _pick_folder)
                    await websocket.send(json.dumps({
                        "type": "directory_selected",
                        "path": chosen_path,
                        "purpose": purpose
                    }))

                elif msg_type == "get_tools_config":
                    tools_path = "data/tools_config.json"
                    config_data = {}
                    if os.path.exists(tools_path):
                        try:
                            with open(tools_path, "r", encoding="utf-8") as tf:
                                config_data = json.load(tf)
                        except Exception as e:
                            logger.error(f"Error reading tools_config.json: {e}")
                    await websocket.send(json.dumps({
                        "type": "tools_config",
                        "config": config_data
                    }))

                elif msg_type == "save_tools_config":
                    tools_path = "data/tools_config.json"
                    config_data = data.get("config", {})
                    os.makedirs("data", exist_ok=True)
                    try:
                        with open(tools_path, "w", encoding="utf-8") as tf:
                            json.dump(config_data, tf, indent=2, ensure_ascii=False)
                        await websocket.send(json.dumps({
                            "type": "tools_config_saved",
                            "status": "ok"
                        }))
                    except Exception as e:
                        logger.error(f"Error saving tools_config.json: {e}")

                elif msg_type == "get_integrations_config":
                    from core.integrations import integrations_manager
                    cfg = integrations_manager.load_config()
                    out_dir = str(integrations_manager.get_comfyui_output_dir())
                    await websocket.send(json.dumps({
                        "type": "integrations_config",
                        "config": cfg,
                        "comfyui_output_dir_resolved": out_dir
                    }, ensure_ascii=False))

                elif msg_type == "save_integrations_config":
                    from core.integrations import integrations_manager
                    saved = integrations_manager.save_config(data.get("config") or {})
                    out_dir = str(integrations_manager.get_comfyui_output_dir())
                    await websocket.send(json.dumps({
                        "type": "integrations_config_saved",
                        "status": "ok",
                        "config": saved,
                        "comfyui_output_dir_resolved": out_dir
                    }, ensure_ascii=False))

                elif msg_type == "test_comfyui_connection":
                    from core.integrations import integrations_manager
                    test_url = data.get("base_url")
                    loop = asyncio.get_running_loop()
                    ok, msg, stats = await loop.run_in_executor(
                        None, lambda: integrations_manager.test_comfyui_connection(test_url)
                    )
                    await websocket.send(json.dumps({
                        "type": "comfyui_connection_result",
                        "ok": ok,
                        "message": msg,
                        "base_url": test_url
                    }, ensure_ascii=False))

                elif msg_type == "get_pro_status":
                    from core.features import feature_manager
                    from core.brain_db import brain_db
                    feature_manager.reload()
                    payload = {
                        "type": "pro_status",
                        **feature_manager.get_public_status(),
                        "brain_stats": brain_db.get_stats(),
                    }
                    await websocket.send(json.dumps(payload, ensure_ascii=False))

                elif msg_type == "install_pro_brain_pack":
                    from core.features import feature_manager
                    from core.brain_db import brain_db
                    pack_id = str(data.get("pack_id") or "taligent_pro_full").strip()
                    brain_ext = feature_manager.get_provider("brain_packs")
                    if not brain_ext or not feature_manager.is_enabled("pro_brain_packs"):
                        await websocket.send(json.dumps({
                            "type": "pro_brain_pack_result",
                            "ok": False,
                            "pro_required": True,
                            "error": "حزم BrainDB المقطّرة متاحة في نسخة TaliGent Pro.",
                        }, ensure_ascii=False))
                    else:
                        try:
                            loop = asyncio.get_running_loop()
                            res = await loop.run_in_executor(
                                None, lambda: brain_ext.install_pack(pack_id, brain_db, self.tool_registry)
                            )
                            await websocket.send(json.dumps({
                                "type": "pro_brain_pack_result",
                                **res,
                            }, ensure_ascii=False))
                            await websocket.send(json.dumps({
                                "type": "pro_status",
                                **feature_manager.get_public_status(),
                                "brain_stats": brain_db.get_stats(),
                            }, ensure_ascii=False))
                        except Exception as exc:
                            await websocket.send(json.dumps({
                                "type": "pro_brain_pack_result",
                                "ok": False,
                                "error": str(exc),
                            }, ensure_ascii=False))

                elif msg_type == "import_custom_character":
                    from core.features import feature_manager
                    from core.brain_db import brain_db
                    char_ext = feature_manager.get_provider("custom_characters")
                    if not char_ext or not feature_manager.is_enabled("pro_custom_characters"):
                        await websocket.send(json.dumps({
                            "type": "custom_character_result",
                            "action": "import",
                            "ok": False,
                            "pro_required": True,
                            "error": "TaliGent Pro is required to import custom characters.",
                        }, ensure_ascii=False))
                    else:
                        try:
                            created = char_ext.import_character(
                                name=str(data.get("name") or ""),
                                filename=str(data.get("filename") or "character.png"),
                                data_b64=str(data.get("data_base64") or ""),
                            )
                            chars = char_ext.list_characters()
                            await websocket.send(json.dumps({
                                "type": "custom_character_result",
                                "action": "import",
                                "ok": True,
                                "character": created,
                                "custom_characters": chars,
                            }, ensure_ascii=False))
                            await self.broadcast_raw({
                                "type": "pro_status",
                                **feature_manager.get_public_status(),
                                "brain_stats": brain_db.get_stats(),
                            })
                        except Exception as exc:
                            await websocket.send(json.dumps({
                                "type": "custom_character_result",
                                "action": "import",
                                "ok": False,
                                "error": str(exc),
                            }, ensure_ascii=False))

                elif msg_type == "delete_custom_character":
                    from core.features import feature_manager
                    from core.brain_db import brain_db
                    char_ext = feature_manager.get_provider("custom_characters")
                    if not char_ext or not feature_manager.is_enabled("pro_custom_characters"):
                        await websocket.send(json.dumps({
                            "type": "custom_character_result",
                            "action": "delete",
                            "ok": False,
                            "pro_required": True,
                            "error": "TaliGent Pro is required to manage custom characters.",
                        }, ensure_ascii=False))
                    else:
                        deleted = char_ext.delete_character(str(data.get("char_id") or ""))
                        chars = char_ext.list_characters()
                        await websocket.send(json.dumps({
                            "type": "custom_character_result",
                            "action": "delete",
                            "ok": bool(deleted),
                            "custom_characters": chars,
                        }, ensure_ascii=False))
                        await self.broadcast_raw({
                            "type": "pro_status",
                            **feature_manager.get_public_status(),
                            "brain_stats": brain_db.get_stats(),
                        })

                elif msg_type == "open_explorer":
                    target_path = str(data.get("path") or "").strip()
                    if target_path:
                        try:
                            norm_p = os.path.abspath(target_path)
                            if os.path.isfile(norm_p):
                                import subprocess
                                subprocess.Popen(["explorer", f"/select,{norm_p}"])
                            elif os.path.isdir(norm_p):
                                os.startfile(norm_p)
                        except Exception as e:
                            logger.error(f"Error opening explorer for '{target_path}': {e}")

                elif msg_type == "open_vscode":
                    target_path = str(data.get("path") or "").strip()
                    if target_path:
                        try:
                            import subprocess
                            subprocess.Popen(["code", os.path.abspath(target_path)], shell=True)
                        except Exception as e:
                            logger.error(f"Error opening VS Code for '{target_path}': {e}")

                elif msg_type == "shutdown_system":
                    logger.info("Received shutdown_system command: cleanly terminating server process...")
                    try:
                        await websocket.send(json.dumps({"type": "shutdown_ack", "status": "ok"}))
                    except Exception:
                        pass
                    # Schedule process termination cleanly
                    loop = asyncio.get_running_loop()
                    loop.call_later(0.3, lambda: os._exit(0))

                elif isinstance(msg_type, str) and msg_type.startswith("whatsapp_"):
                    if self.whatsapp_handler:
                        reply = await self.whatsapp_handler(msg_type, data)
                        if reply:
                            await websocket.send(json.dumps(reply, ensure_ascii=False))
                    else:
                        await websocket.send(json.dumps({
                            "type": "whatsapp_status",
                            "status": {"state": "unavailable", "error": "WhatsApp connector not loaded"}
                        }))

                else:
                    logger.debug(f"Received unhandled message: {data}")
        except ConnectionClosed:
            pass
        finally:
            self.clients.discard(websocket)
            logger.info("Client disconnected.")

    async def _process_http_request(self, connection, request):
        """Serve local generated media files and custom Pro character images over HTTP on port 8765."""
        req_path = getattr(request, "path", "") or ""
        if req_path.startswith("/custom-characters/"):
            try:
                import mimetypes
                import urllib.parse
                from websockets.http11 import Response
                from websockets.datastructures import Headers
                from core.features import feature_manager

                char_ext = feature_manager.get_provider("custom_characters")
                if not char_ext or not feature_manager.is_enabled("pro_custom_characters"):
                    return Response(404, "Not Found", Headers([("Content-Type", "text/plain")]), b"Not available")

                raw_path = urllib.parse.urlparse(req_path).path
                fname = urllib.parse.unquote(raw_path[len("/custom-characters/"):]).strip("/")
                fp = char_ext.resolve_file(fname)
                if not fp:
                    return Response(404, "Not Found", Headers([("Content-Type", "text/plain")]), b"Character not found")

                mime, _ = mimetypes.guess_type(str(fp))
                mime = mime or "image/png"
                data = fp.read_bytes()
                hdrs = Headers([
                    ("Content-Type", mime),
                    ("Content-Length", str(len(data))),
                    ("Access-Control-Allow-Origin", "*"),
                    ("Cache-Control", "no-cache"),
                ])
                return Response(200, "OK", hdrs, data)
            except Exception as ex:
                from websockets.http11 import Response
                from websockets.datastructures import Headers
                return Response(500, "Internal Server Error", Headers([("Content-Type", "text/plain")]), str(ex).encode("utf-8"))

        if not req_path.startswith("/local-media"):
            return None
        try:
            import mimetypes
            import urllib.parse
            from pathlib import Path
            from websockets.http11 import Response
            from websockets.datastructures import Headers

            qs = urllib.parse.parse_qs(urllib.parse.urlparse(req_path).query)
            raw_file = (qs.get("path") or [""])[0]
            if raw_file.lower().startswith("file:///"):
                raw_file = urllib.parse.unquote(raw_file[8:])
            fp = Path(raw_file)
            allowed_ext = {".mp4", ".webm", ".mov", ".m4v", ".mkv", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".ogg", ".mp3", ".wav"}
            if not fp.exists() or not fp.is_file() or fp.suffix.lower() not in allowed_ext:
                return Response(404, "Not Found", Headers([("Content-Type", "text/plain")]), b"Media not found")

            mime, _ = mimetypes.guess_type(str(fp))
            mime = mime or ("video/mp4" if fp.suffix.lower() == ".mp4" else "application/octet-stream")
            data = fp.read_bytes()
            total = len(data)
            req_headers = getattr(request, "headers", None) or {}
            range_hdr = req_headers.get("Range") or req_headers.get("range")
            if range_hdr and range_hdr.startswith("bytes="):
                spec = range_hdr[6:].split(",")[0].strip()
                s_str, e_str = (spec.split("-", 1) + [""])[:2]
                start = int(s_str) if s_str else 0
                end = int(e_str) if e_str else total - 1
                end = min(end, total - 1)
                if start <= end < total:
                    chunk = data[start:end + 1]
                    hdrs = Headers([
                        ("Content-Type", mime),
                        ("Content-Length", str(len(chunk))),
                        ("Content-Range", f"bytes {start}-{end}/{total}"),
                        ("Accept-Ranges", "bytes"),
                        ("Access-Control-Allow-Origin", "*"),
                    ])
                    return Response(206, "Partial Content", hdrs, chunk)

            hdrs = Headers([
                ("Content-Type", mime),
                ("Content-Length", str(total)),
                ("Accept-Ranges", "bytes"),
                ("Access-Control-Allow-Origin", "*"),
                ("Cache-Control", "no-cache"),
            ])
            return Response(200, "OK", hdrs, data)
        except Exception as ex:
            from websockets.http11 import Response
            from websockets.datastructures import Headers
            return Response(500, "Internal Server Error", Headers([("Content-Type", "text/plain")]), str(ex).encode("utf-8"))

    async def run_server(self):
        logger.info(f"Bus server running on ws://{self.host}:{self.port}")
        try:
            async with websockets.serve(
                self.handler,
                host=self.host,
                port=self.port,
                process_request=self._process_http_request,
                ping_interval=30,
                ping_timeout=120,
                max_size=32 * 1024 * 1024,
            ):
                await asyncio.Future()  # Run forever
        except asyncio.CancelledError:
            pass
        except Exception as e:
            logger.debug(f"Bus server shutdown: {e}")


# Global instance
bus_manager = None

# Cross-module long-task interruption & live-steering coordination flags
comfy_cancel_requested: bool = False
comfy_steer_requested: bool = False
comfy_steer_message: str = ""
comfy_watcher_active: bool = False


def request_long_task_interrupt(reason: str = "cancel", message: str = "") -> None:
    """Signal active long-running watcher/subprocess tasks to abort for cancel or live user steering."""
    global comfy_cancel_requested, comfy_steer_requested, comfy_steer_message
    if reason == "steer":
        comfy_steer_requested = True
        comfy_steer_message = str(message or "").strip()
    else:
        comfy_cancel_requested = True
        comfy_steer_requested = False
        comfy_steer_message = ""


def clear_long_task_interrupt() -> None:
    """Reset long-task cancel/steer coordination flags when starting a new goal."""
    global comfy_cancel_requested, comfy_steer_requested, comfy_steer_message
    comfy_cancel_requested = False
    comfy_steer_requested = False
    comfy_steer_message = ""


def init_bus(config: Any, freeze_controller: Any) -> BusManager:
    global bus_manager
    bus_manager = BusManager(config.bus.host, config.bus.port, freeze_controller)
    return bus_manager
