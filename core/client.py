import asyncio
import json
import logging
import websockets
from typing import Any
from core.messages import Thought, ToolCall, StateChange

# Configure logging for the client
logging.basicConfig(
    level=logging.INFO,
    format='[CLIENT] %(asctime)s [%(levelname)s] %(message)s'
)
logger = logging.getLogger("WSClient")

class TaliClient:
    """
    WebSocket client for monitoring and interacting with the TaliGent backend.
    """
    def __init__(self, uri: str = "ws://127.0.0.1:8765"):
        self.uri = uri

    async def listen(self):
        """Continuously listen for and display backend messages."""
        async with websockets.connect(self.uri) as websocket:
            logger.info(f"Connected to backend at {self.uri}")
            while True:
                message = await websocket.recv()
                data = json.loads(message)
                msg_type = data.get("type")

                if msg_type == "thought":
                    print(f"\n[THOUGHT]: {data.get('text')}")
                elif msg_type == "tool_call":
                    print(f"\n[TOOL_CALL]: {data.get('name')} with args: {data.get('args')}")
                elif msg_type == "state_change":
                    print(f"\n[STATE]: {data.get('state')}")
                else:
                    print(f"\n[MSG]: {data}")

    async def send_goal(self, goal: str):
        """Send a user goal to the backend."""
        async with websockets.connect(self.uri) as websocket:
            payload = {"type": "goal", "content": goal}
            await websocket.send(json.dumps(payload))
            logger.info(f"Sent goal to backend: {goal}")

async def run_client():
    client = TaliClient()
    await client.listen()

if __name__ == "__main__":
    asyncio.run(run_client())
