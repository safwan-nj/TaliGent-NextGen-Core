from typing import List, Optional, Literal, Union, Annotated
from pydantic import BaseModel, Field
from datetime import datetime

class Thought(BaseModel):
    type: Literal["thought"]
    text: str

class ToolCall(BaseModel):
    type: Literal["tool_call"]
    name: str
    args: dict
    call_id: Optional[str] = None

class ToolResult(BaseModel):
    type: Literal["tool_result"]
    ok: bool
    output: Optional[str] = None
    error: Optional[str] = None
    duration_ms: float
    exit_code: Optional[int] = None
    call_id: Optional[str] = None

class Element(BaseModel):
    id: str
    label: str
    conf: float
    bbox: List[float]  # [x1, y1, x2, y2]
    center_xy: List[float]  # [x, y]

class ElementList(BaseModel):
    type: Literal["element_list"]
    elements: List[Element]
    ts: float

class StateChange(BaseModel):
    type: Literal["state_change"]
    state: str

class FreezeEvent(BaseModel):
    type: Literal["freeze_event"]
    frozen: bool
    reason: str

class PermissionRequest(BaseModel):
    type: Literal["permission_request"]
    capability: str
    reason: str

class AssistantResponse(BaseModel):
    type: Literal["assistant_response"]
    text: str
    is_completion: bool = False
    duration_sec: float = 0.0
    tokens: int = 0

class Log(BaseModel):
    type: Literal["log"]
    level: str
    msg: str

Message = Annotated[
    Union[Thought, AssistantResponse, ToolCall, ToolResult, ElementList, StateChange, FreezeEvent, PermissionRequest, Log],
    Field(discriminator="type")
]
