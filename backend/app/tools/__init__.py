"""
Tool wrappers for exposing agent operations as TOOL_CALL events
"""

import inspect
from typing import Dict, Any, AsyncIterator, Optional
from app.models.agui_events import EventBuilder


class ToolCallWrapper:
    """Wrapper for exposing operations as tool calls"""

    def __init__(self, event_builder: Optional[EventBuilder] = None):
        self.event_builder = event_builder

    async def execute_tool(
        self,
        tool_name: str,
        tool_fn: callable,
        args: Dict[str, Any],
        metadata: Optional[Dict[str, Any]] = None,
    ) -> AsyncIterator[Dict[str, Any]]:
        """
        Execute a tool and emit TOOL_CALL events.

        Args:
            tool_name: Name of the tool
            tool_fn: Function to execute
            args: Arguments to pass to function
            metadata: Optional metadata about the tool call

        Yields:
            TOOL_CALL events
        """
        if not self.event_builder:
            # If no event builder, just execute and return
            result = tool_fn(**args)
            if inspect.isawaitable(result):
                await result
            return

        # Emit TOOL_CALL_START
        tool_call_id, start_event = self.event_builder.tool_call_start(
            tool_name, metadata=metadata or {}
        )
        yield start_event

        # Emit TOOL_CALL_ARGS
        args_event = self.event_builder.tool_call_args(tool_call_id, args)
        yield args_event

        # Execute the tool
        try:
            result = tool_fn(**args)
            if inspect.isawaitable(result):
                result = await result

            # Emit TOOL_CALL_END
            end_event = self.event_builder.tool_call_end(tool_call_id)
            yield end_event

            # Emit TOOL_RESULT
            result_event = self.event_builder.tool_result(tool_call_id, result)
            yield result_event

        except Exception as e:
            # Emit TOOL_CALL_END
            end_event = self.event_builder.tool_call_end(tool_call_id)
            yield end_event

            # Emit TOOL_RESULT with error
            error_event = self.event_builder.tool_result(
                tool_call_id, result=None, error=str(e)
            )
            yield error_event
            raise
