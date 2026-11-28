import asyncio
from enum import Enum
import threading
from typing import Optional
import logging

logger = logging.getLogger("StateManager")

class EngineState(Enum):
    IDLE = "IDLE"
    THINKING = "THINKING"
    EXECUTING = "EXECUTING"
    INTERRUPTED = "INTERRUPTED"
    RESTRICTED = "RESTRICTED"

class FreezeController:
    """
    Thread-safe controller to manage the frozen state of the agent.
    Triggered by user interruption (mouse movement/hotkeys).
    """
    def __init__(self):
        # Set while the agent is allowed to run; cleared while frozen.
        self._running_event = threading.Event()
        self._running_event.set()
        self._frozen_reason: Optional[str] = None
        self._lock = threading.Lock()
        self._is_frozen = False

    def freeze(self, reason: str):
        with self._lock:
            if self._is_frozen:
                return
            self._frozen_reason = reason
            self._is_frozen = True
            self._running_event.clear()
            logger.warning(f"AGENT_FROZEN: {reason}")

    def resume(self):
        with self._lock:
            self._is_frozen = False
            self._frozen_reason = None
            self._running_event.set()
            logger.info("AGENT_RESUMED")

    @property
    def is_frozen(self) -> bool:
        # NOTE: must be a property – callers use `controller.is_frozen` as a bool.
        with self._lock:
            return self._is_frozen

    @property
    def reason(self) -> Optional[str]:
        return self._frozen_reason

    async def wait_if_frozen(self):
        """Block (without blocking the event loop) until the agent is resumed."""
        while self.is_frozen:
            await asyncio.sleep(0.1)
