"""
AG-UI Protocol Event Models

Defines Pydantic models for all AG-UI protocol event types.
See: https://github.com/anthropics/ag-ui for full specification.
"""

from datetime import datetime, UTC
from enum import Enum
from typing import Any, Dict, List, Literal, Optional, Union
from pydantic import BaseModel, ConfigDict, Field
import uuid


# ============================================================================
# Base Event Types
# ============================================================================


class EventType(str, Enum):
    """AG-UI event type enumeration"""

    # Lifecycle events
    RUN_STARTED = "RUN_STARTED"
    RUN_FINISHED = "RUN_FINISHED"
    RUN_ERROR = "RUN_ERROR"
    STEP_STARTED = "STEP_STARTED"
    STEP_FINISHED = "STEP_FINISHED"
    STEP_ERROR = "STEP_ERROR"

    # Text streaming events
    TEXT_MESSAGE_START = "TEXT_MESSAGE_START"
    TEXT_MESSAGE_CONTENT = "TEXT_MESSAGE_CONTENT"
    TEXT_MESSAGE_END = "TEXT_MESSAGE_END"

    # State management events
    STATE_SNAPSHOT = "STATE_SNAPSHOT"
    STATE_DELTA = "STATE_DELTA"

    # Tool call events
    TOOL_CALL_START = "TOOL_CALL_START"
    TOOL_CALL_ARGS = "TOOL_CALL_ARGS"
    TOOL_CALL_END = "TOOL_CALL_END"
    TOOL_RESULT = "TOOL_RESULT"

    # Interrupt events
    INTERRUPT = "INTERRUPT"


class BaseEvent(BaseModel):
    """Base class for all AG-UI events"""

    model_config = ConfigDict(use_enum_values=True)

    type: EventType
    run_id: str
    thread_id: str
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


# ============================================================================
# Lifecycle Events
# ============================================================================


class RunStartedEvent(BaseEvent):
    """Emitted when a run begins"""

    type: Literal[EventType.RUN_STARTED] = EventType.RUN_STARTED
    metadata: Optional[Dict[str, Any]] = None


class RunFinishedEvent(BaseEvent):
    """Emitted when a run completes successfully"""

    type: Literal[EventType.RUN_FINISHED] = EventType.RUN_FINISHED
    metadata: Optional[Dict[str, Any]] = None


class RunErrorEvent(BaseEvent):
    """Emitted when a run encounters an error"""

    type: Literal[EventType.RUN_ERROR] = EventType.RUN_ERROR
    error: str
    error_type: Optional[str] = None
    traceback: Optional[str] = None
    recoverable: bool = False


class StepStartedEvent(BaseEvent):
    """Emitted when a step begins"""

    type: Literal[EventType.STEP_STARTED] = EventType.STEP_STARTED
    step_id: str
    step_name: str
    metadata: Optional[Dict[str, Any]] = None


class StepFinishedEvent(BaseEvent):
    """Emitted when a step completes successfully"""

    type: Literal[EventType.STEP_FINISHED] = EventType.STEP_FINISHED
    step_id: str
    step_name: str
    metadata: Optional[Dict[str, Any]] = None


class StepErrorEvent(BaseEvent):
    """Emitted when a step encounters an error"""

    type: Literal[EventType.STEP_ERROR] = EventType.STEP_ERROR
    step_id: str
    step_name: str
    error: str
    error_type: Optional[str] = None
    recoverable: bool = False


# ============================================================================
# Text Streaming Events
# ============================================================================


class TextMessageStartEvent(BaseEvent):
    """Emitted when a text message begins streaming"""

    type: Literal[EventType.TEXT_MESSAGE_START] = EventType.TEXT_MESSAGE_START
    message_id: str
    role: Literal["assistant", "user", "system"] = "assistant"


class TextMessageContentEvent(BaseEvent):
    """Emitted for each chunk of text content"""

    type: Literal[EventType.TEXT_MESSAGE_CONTENT] = EventType.TEXT_MESSAGE_CONTENT
    message_id: Optional[str] = None
    content: str
    role: Literal["assistant", "user", "system"] = "assistant"


class TextMessageEndEvent(BaseEvent):
    """Emitted when a text message finishes streaming"""

    type: Literal[EventType.TEXT_MESSAGE_END] = EventType.TEXT_MESSAGE_END
    message_id: str


# ============================================================================
# State Management Events
# ============================================================================


class StateSnapshotEvent(BaseEvent):
    """Emitted to broadcast complete state snapshot"""

    type: Literal[EventType.STATE_SNAPSHOT] = EventType.STATE_SNAPSHOT
    snapshot: Dict[str, Any]


class JsonPatchOperation(BaseModel):
    """JSON Patch operation (RFC 6902)"""

    op: Literal["add", "remove", "replace", "move", "copy", "test"]
    path: str
    value: Optional[Any] = None
    from_: Optional[str] = Field(None, alias="from")  # For move/copy operations


class StateDeltaEvent(BaseEvent):
    """Emitted for incremental state updates using JSON Patch"""

    type: Literal[EventType.STATE_DELTA] = EventType.STATE_DELTA
    delta: List[JsonPatchOperation]


# ============================================================================
# Tool Call Events
# ============================================================================


class ToolCallStartEvent(BaseEvent):
    """Emitted when a tool call begins"""

    type: Literal[EventType.TOOL_CALL_START] = EventType.TOOL_CALL_START
    tool_call_id: str
    tool_name: str
    metadata: Optional[Dict[str, Any]] = None


class ToolCallArgsEvent(BaseEvent):
    """Emitted with tool call arguments"""

    type: Literal[EventType.TOOL_CALL_ARGS] = EventType.TOOL_CALL_ARGS
    tool_call_id: str
    args: Dict[str, Any]


class ToolCallEndEvent(BaseEvent):
    """Emitted when a tool call completes execution"""

    type: Literal[EventType.TOOL_CALL_END] = EventType.TOOL_CALL_END
    tool_call_id: str


class ToolResultEvent(BaseEvent):
    """Emitted with tool call result"""

    type: Literal[EventType.TOOL_RESULT] = EventType.TOOL_RESULT
    tool_call_id: str
    result: Any
    error: Optional[str] = None


# ============================================================================
# Interrupt Events
# ============================================================================


class InterruptEvent(BaseEvent):
    """Emitted when human input or approval is needed"""

    type: Literal[EventType.INTERRUPT] = EventType.INTERRUPT
    interrupt_type: str  # e.g., "approval", "validation_error", "user_input"
    message: str
    resumable: bool = True
    context: Optional[Dict[str, Any]] = None


# ============================================================================
# Union Type for All Events
# ============================================================================

AgentEvent = Union[
    RunStartedEvent,
    RunFinishedEvent,
    RunErrorEvent,
    StepStartedEvent,
    StepFinishedEvent,
    StepErrorEvent,
    TextMessageStartEvent,
    TextMessageContentEvent,
    TextMessageEndEvent,
    StateSnapshotEvent,
    StateDeltaEvent,
    ToolCallStartEvent,
    ToolCallArgsEvent,
    ToolCallEndEvent,
    ToolResultEvent,
    InterruptEvent,
]


# ============================================================================
# Event Builder Utilities
# ============================================================================


class EventBuilder:
    """Utility class for building AG-UI events"""

    def __init__(self, run_id: str, thread_id: str):
        self.run_id = run_id
        self.thread_id = thread_id
        self._step_counter = 0
        self._message_counter = 0
        self._tool_call_counter = 0

    def _base_event(self) -> Dict[str, Any]:
        """Generate base event fields"""
        return {
            "run_id": self.run_id,
            "thread_id": self.thread_id,
            "timestamp": datetime.now(UTC).isoformat(),
        }

    def generate_step_id(self, step_name: str) -> str:
        """Generate unique step ID"""
        self._step_counter += 1
        return f"{self.run_id}:step_{self._step_counter}:{step_name}"

    def generate_message_id(self) -> str:
        """Generate unique message ID"""
        self._message_counter += 1
        return f"{self.run_id}:msg_{self._message_counter}"

    def generate_tool_call_id(self) -> str:
        """Generate unique tool call ID"""
        self._tool_call_counter += 1
        return f"{self.run_id}:tc_{self._tool_call_counter}"

    # Lifecycle events
    def run_started(self, metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        return {**self._base_event(), "type": "RUN_STARTED", "metadata": metadata or {}}

    def run_finished(self, metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        return {
            **self._base_event(),
            "type": "RUN_FINISHED",
            "metadata": metadata or {},
        }

    def run_error(
        self,
        error: str,
        error_type: Optional[str] = None,
        traceback: Optional[str] = None,
        recoverable: bool = False,
    ) -> Dict[str, Any]:
        return {
            **self._base_event(),
            "type": "RUN_ERROR",
            "error": error,
            "error_type": error_type,
            "traceback": traceback,
            "recoverable": recoverable,
        }

    def step_started(
        self, step_name: str, metadata: Optional[Dict[str, Any]] = None
    ) -> tuple[str, Dict[str, Any]]:
        """Returns (step_id, event)"""
        step_id = self.generate_step_id(step_name)
        return step_id, {
            **self._base_event(),
            "type": "STEP_STARTED",
            "step_id": step_id,
            "step_name": step_name,
            "metadata": metadata or {},
        }

    def step_finished(
        self, step_id: str, step_name: str, metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        return {
            **self._base_event(),
            "type": "STEP_FINISHED",
            "step_id": step_id,
            "step_name": step_name,
            "metadata": metadata or {},
        }

    def step_error(
        self,
        step_id: str,
        step_name: str,
        error: str,
        error_type: Optional[str] = None,
        recoverable: bool = False,
    ) -> Dict[str, Any]:
        return {
            **self._base_event(),
            "type": "STEP_ERROR",
            "step_id": step_id,
            "step_name": step_name,
            "error": error,
            "error_type": error_type,
            "recoverable": recoverable,
        }

    # Text streaming events
    def text_message_start(self, role: str = "assistant") -> tuple[str, Dict[str, Any]]:
        """Returns (message_id, event)"""
        message_id = self.generate_message_id()
        return message_id, {
            **self._base_event(),
            "type": "TEXT_MESSAGE_START",
            "message_id": message_id,
            "role": role,
        }

    def text_message_content(
        self, content: str, message_id: Optional[str] = None, role: str = "assistant"
    ) -> Dict[str, Any]:
        event = {
            **self._base_event(),
            "type": "TEXT_MESSAGE_CONTENT",
            "content": content,
            "role": role,
        }
        if message_id:
            event["message_id"] = message_id
        return event

    def text_message_end(self, message_id: str) -> Dict[str, Any]:
        return {
            **self._base_event(),
            "type": "TEXT_MESSAGE_END",
            "message_id": message_id,
        }

    # State management events
    def state_snapshot(self, snapshot: Dict[str, Any]) -> Dict[str, Any]:
        return {**self._base_event(), "type": "STATE_SNAPSHOT", "snapshot": snapshot}

    def state_delta(self, delta: List[Dict[str, Any]]) -> Dict[str, Any]:
        return {**self._base_event(), "type": "STATE_DELTA", "delta": delta}

    # Tool call events
    def tool_call_start(
        self, tool_name: str, metadata: Optional[Dict[str, Any]] = None
    ) -> tuple[str, Dict[str, Any]]:
        """Returns (tool_call_id, event)"""
        tool_call_id = self.generate_tool_call_id()
        return tool_call_id, {
            **self._base_event(),
            "type": "TOOL_CALL_START",
            "tool_call_id": tool_call_id,
            "tool_name": tool_name,
            "metadata": metadata or {},
        }

    def tool_call_args(self, tool_call_id: str, args: Dict[str, Any]) -> Dict[str, Any]:
        return {
            **self._base_event(),
            "type": "TOOL_CALL_ARGS",
            "tool_call_id": tool_call_id,
            "args": args,
        }

    def tool_call_end(self, tool_call_id: str) -> Dict[str, Any]:
        return {
            **self._base_event(),
            "type": "TOOL_CALL_END",
            "tool_call_id": tool_call_id,
        }

    def tool_result(
        self, tool_call_id: str, result: Any, error: Optional[str] = None
    ) -> Dict[str, Any]:
        return {
            **self._base_event(),
            "type": "TOOL_RESULT",
            "tool_call_id": tool_call_id,
            "result": result,
            "error": error,
        }

    # Interrupt events
    def interrupt(
        self,
        interrupt_type: str,
        message: str,
        resumable: bool = True,
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        return {
            **self._base_event(),
            "type": "INTERRUPT",
            "interrupt_type": interrupt_type,
            "message": message,
            "resumable": resumable,
            "context": context or {},
        }


# ============================================================================
# Helper Functions
# ============================================================================


def create_form_field_delta(
    field_name: str, value: Any, filled: bool = True
) -> List[Dict[str, Any]]:
    """Helper to create JSON Patch operations for form field updates"""
    return [
        {"op": "replace", "path": f"/form_data/{field_name}/value", "value": value},
        {"op": "replace", "path": f"/form_data/{field_name}/filled", "value": filled},
    ]


def create_stage_delta(stage: str) -> List[Dict[str, Any]]:
    """Helper to create JSON Patch operation for stage update"""
    return [{"op": "replace", "path": "/conversation/stage", "value": stage}]


def create_ui_delta(
    show_confirm_button: bool, submission_ready: bool
) -> List[Dict[str, Any]]:
    """Helper to create JSON Patch operations for UI state updates"""
    return [
        {
            "op": "replace",
            "path": "/ui/show_confirm_button",
            "value": show_confirm_button,
        },
        {"op": "replace", "path": "/ui/submission_ready", "value": submission_ready},
    ]


def create_onboarding_plan_delta(plan: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Create JSON Patch operations to upsert onboarding plan into UI state."""
    return [{"op": "add", "path": "/ui/onboarding_plan", "value": plan}]


def create_onboarding_phase_status_delta(phase_id: str, status: str) -> List[Dict[str, Any]]:
    """Create JSON Patch operation to update a phase status."""
    return [
        {
            "op": "replace",
            "path": f"/ui/onboarding_plan/phases/{phase_id}/status",
            "value": status,
        }
    ]


def create_onboarding_collect_item_status_delta(
    field_name: str, status: str = "done"
) -> List[Dict[str, Any]]:
    """Create JSON Patch operation to update a collect checklist item status."""
    return [
        {
            "op": "replace",
            "path": f"/ui/onboarding_plan/phases/collect/items/{field_name}/status",
            "value": status,
        }
    ]
