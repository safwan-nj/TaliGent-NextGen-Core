"""
TaliGent-NextGen Headless Web Server / Bus Runner.
Runs the Bus WebSocket server at ws://127.0.0.1:8765 and the CoreEngine,
allowing the React Web UI to connect, execute autonomous tasks, and interact in real-time
without requiring the PyQt6 desktop GUI.
"""

import sys
import os
import asyncio
import logging

# Ensure project root is in sys.path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Ensure UTF-8 output on Windows
if sys.platform == "win32":
    try:
        if sys.stdout and hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        if sys.stderr and hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

# Windows DPI Awareness
if sys.platform == "win32":
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            import ctypes
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

from core.config import AppConfig
from core.paths import suppress_windows_dll_popups
suppress_windows_dll_popups()
from core.vision import init_vision
from core.tools import init_tools
from core.bus import init_bus
from core.engine import CoreEngine
from core.state import FreezeController
from core.llm_client import LLMClient

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s'
)
logger = logging.getLogger("HeadlessServer")


def _free_port_on_windows(port: int = 8765) -> None:
    """Terminate any stale previous headless_server.py process holding the WebSocket port on Windows."""
    if sys.platform != "win32":
        return
    try:
        import subprocess
        my_pid = os.getpid()
        out = subprocess.check_output(
            ["netstat", "-ano", "-p", "TCP"],
            text=True,
            stderr=subprocess.DEVNULL,
            creationflags=0x08000000
        )
        stale_pids = set()
        for line in out.splitlines():
            parts = line.split()
            if len(parts) >= 5 and f":{port}" in parts[1] and parts[3].upper() == "LISTENING":
                try:
                    pid = int(parts[4])
                    if pid != my_pid and pid > 0:
                        stale_pids.add(pid)
                except ValueError:
                    pass
        for pid in stale_pids:
            logger.info(f"Terminating stale process on port {port} (PID {pid})...")
            subprocess.run(
                ["taskkill", "/F", "/PID", str(pid)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=0x08000000
            )
    except Exception as e:
        logger.debug(f"Port check warning: {e}")


async def main():
    _free_port_on_windows(8765)
    config = AppConfig.load_config("config/default.yaml")
    freeze_controller = FreezeController()
    vision_provider = init_vision(config)
    tool_registry = init_tools(config, freeze_controller)
    bus_manager = init_bus(config, freeze_controller)
    llm_client = LLMClient(config.llm.base_url, config.llm.model)
    await llm_client.check_connection()

    engine = CoreEngine(
        config=config,
        bus_client=bus_manager,
        vision_provider=vision_provider,
        tool_registry=tool_registry,
        freeze_controller=freeze_controller,
        llm_client=llm_client
    )

    # Link incoming WebSocket client commands directly to engine methods
    from core.sessions import SessionManager
    bus_manager.session_manager = SessionManager()
    bus_manager.tool_registry = tool_registry
    bus_manager.goal_handler = engine.set_goal
    bus_manager.clear_handler = engine.clear_session
    bus_manager.steer_handler = engine.inject_steering_directive
    bus_manager.pop_queue_handler = engine.remove_queued_goal_by_text
    bus_manager.clear_queue_handler = engine.clear_goal_queue
    bus_manager.stop_handler = engine.cancel_current_goal
    bus_manager.compact_handler = engine.manual_compact_context
    bus_manager.permission_handler = engine.resolve_permission

    def on_workspace_update(folder: str):
        from core.capabilities import capabilities as _caps
        prev_ws = os.path.normcase(os.path.abspath(_caps.workspace_root)) if _caps.workspace_root else ""
        new_ws = os.path.normcase(os.path.abspath(folder)) if folder else ""
        _caps.set_workspace(folder)
        if new_ws != prev_ws:
            engine.clear_session()
            logger.info(f"Workspace switched ({prev_ws!r} -> {new_ws!r}); session state cleared cleanly.")
    bus_manager.workspace_handler = on_workspace_update
    
    async def on_model_update(new_model: str):
        if new_model:
            llm_client.model_name = new_model
            logger.info(f"LLM model switched dynamically to: {new_model}")
        cw = await LLMClient.fetch_model_context_window(llm_client.base_url, llm_client.api_key, llm_client.model_name)
        if getattr(config, "llm", None) and cw:
            config.llm.context_window = cw
        logger.info(f"Resolved context window for '{llm_client.model_name}': {cw} tokens")
        return cw
    bus_manager.model_handler = on_model_update

    async def on_provider_config_update(provider: str, base_url: str, api_key: str, model_name: str):
        if base_url:
            clean_url = base_url.rstrip("/")
            if "generativelanguage.googleapis.com" in clean_url.lower() and not clean_url.endswith("/openai"):
                clean_url = "https://generativelanguage.googleapis.com/v1beta/openai"
            llm_client.base_url = clean_url
        if api_key is not None:
            llm_client.api_key = api_key
        if model_name:
            llm_client.model_name = model_name
        cw = await LLMClient.fetch_model_context_window(llm_client.base_url, llm_client.api_key, llm_client.model_name)
        if getattr(config, "llm", None) and cw:
            config.llm.context_window = cw
        logger.info(f"LLM Provider Config dynamically updated -> Provider: {provider} | URL: {llm_client.base_url} | Model: {llm_client.model_name} | Context: {cw}")
        return cw
    bus_manager.provider_config_handler = on_provider_config_update

    def on_auto_reviewer_toggle(enabled: bool):
        engine.auto_reviewer_enabled = enabled
        logger.info(f"Engine auto-reviewer set to: {enabled}")
    bus_manager.auto_reviewer_handler = on_auto_reviewer_toggle

    def on_capabilities_update(caps: dict):
        if "mouse" in caps and not bool(caps["mouse"]):
            engine.mouse_permission_granted = False
            logger.info("Engine mouse permission revoked by user capability toggle.")
    bus_manager.capabilities_handler = on_capabilities_update

    def on_security_update(scopes: dict):
        from core.capabilities import capabilities as _caps
        allow_sys = scopes.get("allow_system_read", _caps.allow_system_read)
        if scopes.get("project_only") is True and "allow_system_read" not in scopes:
            allow_sys = False
        _caps.set_security_scopes(
            allow_read=scopes.get("allow_read", _caps.allow_read),
            allow_write=scopes.get("allow_write", _caps.allow_write),
            allow_edit=scopes.get("allow_edit", _caps.allow_edit),
            allow_delete=scopes.get("allow_delete", _caps.allow_delete),
            allow_system_read=allow_sys,
            full_yolo=scopes.get("full_yolo", _caps.full_yolo),
        )
        engine.yolo_mode = "full" if _caps.full_yolo else "safe"
        if "auto_compact_context" in scopes:
            engine.auto_compact_context = bool(scopes.get("auto_compact_context"))
        logger.info(f"Engine security & yolo_mode synced -> yolo_mode={engine.yolo_mode}")
    bus_manager.security_handler = on_security_update

    def on_context_settings_update(auto_compact: bool, threshold: int):
        engine.auto_compact_context = bool(auto_compact)
        logger.info(f"Engine auto_compact_context synced -> enabled={engine.auto_compact_context}, threshold={threshold}%")
    bus_manager.context_settings_handler = on_context_settings_update

    def on_reasoning_update(enabled, effort):
        llm_client.reasoning_enabled = None if enabled is None else bool(enabled)
        llm_client.reasoning_effort = str(effort or '').lower()
        logger.info(f"LLM reasoning: enabled={llm_client.reasoning_enabled} effort={llm_client.reasoning_effort}")
    bus_manager.reasoning_handler = on_reasoning_update

    # WhatsApp connector (optional — the server keeps running if it fails to load)
    whatsapp_manager = None
    try:
        from connectors.whatsapp.whatsapp_manager import WhatsAppManager
        whatsapp_manager = WhatsAppManager(broadcast=bus_manager.broadcast_raw,
                                           session_manager=bus_manager.session_manager,
                                           llm_client=llm_client,
                                           engine=engine)
        whatsapp_manager.goal_handler = engine.set_goal
        bus_manager.whatsapp_handler = whatsapp_manager.handle_command
        tool_registry.whatsapp_manager = whatsapp_manager
        engine.whatsapp_manager = whatsapp_manager

        # Link engine assistant responses directly back to WhatsApp when an engine goal was triggered from WhatsApp
        async def on_bus_message_for_whatsapp(msg_obj):
            if hasattr(msg_obj, "type") and getattr(msg_obj, "type", None) == "assistant_response":
                resp_text = getattr(msg_obj, "text", "")
                if resp_text and whatsapp_manager:
                    await whatsapp_manager.on_engine_assistant_response(resp_text)
        bus_manager.add_listener(on_bus_message_for_whatsapp)
    except Exception as e:
        logger.warning(f"WhatsApp connector unavailable: {e}")

    logger.info("=" * 60)
    logger.info(f"TaliGent Headless Server starting...")
    logger.info(f"Bus WebSocket: ws://{config.bus.host}:{config.bus.port}")
    logger.info(f"Active LLM: {llm_client.model_name} @ {llm_client.base_url}")
    logger.info("=" * 60)

    # Run Bus WebSocket server and Core Engine concurrently
    bus_task = asyncio.create_task(bus_manager.run_server())
    engine_task = asyncio.create_task(engine.start())
    if whatsapp_manager:
        asyncio.create_task(whatsapp_manager.start())

    try:
        await asyncio.gather(bus_task, engine_task)
    except (asyncio.CancelledError, KeyboardInterrupt):
        logger.info("Server shutting down...")
    finally:
        if not bus_task.done():
            bus_task.cancel()
        if not engine_task.done():
            engine_task.cancel()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass

