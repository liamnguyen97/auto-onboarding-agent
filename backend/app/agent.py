"""Multi-Turn Onboarding Agent with State Machine"""

import uuid
import asyncio
from collections import defaultdict
from typing import Dict, Any, AsyncIterator

from app.models.field_config import (
    REQUIRED_FIELDS,
    get_field_config,
    get_required_field_names,
    get_all_field_names,
)
from app.utils.parser import (
    parse_employee_info_from_text,
    generate_employee_id,
    format_employee_data_for_display,
)
from app.models.agui_events import EventBuilder
from app.tools import ToolCallWrapper
from app.onboarding_plan import plan_onboarding_steps


# Global storage for multi-turn conversation state
conversation_states = defaultdict(dict)

# Pending approvals for form confirmation
pending_approvals = {}


class ConversationState:
    """Conversation state for multi-turn collection"""

    def __init__(self):
        self.stage = "initial"  # initial, collecting, complete
        self.employee_data = {}
        self.missing_fields = []
        self.current_field_index = 0

    def to_dict(self) -> dict:
        return {
            "stage": self.stage,
            "employee_data": self.employee_data,
            "missing_fields": self.missing_fields,
            "current_field_index": self.current_field_index,
        }


class MultiTurnOnboardingAgent:
    """Agent that can detect missing fields and collect them through conversation"""

    def __init__(self):
        self.states = conversation_states
        self.event_builder = None  # Will be initialized per run

    def _create_initial_snapshot(self, state: ConversationState) -> Dict[str, Any]:
        """Create initial STATE_SNAPSHOT with form structure"""
        form_data = {}

        # Initialize all fields with empty values
        for field_config in REQUIRED_FIELDS:
            form_data[field_config.name] = {
                "name": field_config.name,
                "label": field_config.label,
                "value": state.employee_data.get(field_config.name, ""),
                "filled": field_config.name in state.employee_data,
            }

        return {
            "conversation": {
                "stage": state.stage,
                "current_field_index": state.current_field_index,
                "missing_fields": state.missing_fields,
            },
            "form_data": form_data,
            "ui": {"show_confirm_button": False, "submission_ready": False},
        }

    async def process_message(
        self,
        thread_id: str,
        message: str,
        file_content: str = None,
        run_id: str = None,
    ) -> AsyncIterator[Dict[str, Any]]:
        """
        Process user message and yield AG-UI protocol events.

        Args:
            thread_id: Unique conversation thread ID
            message: User's message
            file_content: Optional file content if uploaded
            run_id: Run ID for AG-UI protocol (required)

        Yields:
            dict: AG-UI protocol events

        Raises:
            ValueError: If run_id is not provided
        """
        # Initialize EventBuilder (AG-UI protocol is always enabled)
        if not run_id:
            raise ValueError("run_id is required for AG-UI protocol")
        self.event_builder = EventBuilder(run_id=run_id, thread_id=thread_id)
        # Get or create state
        if thread_id not in self.states:
            self.states[thread_id] = ConversationState()

        state = self.states[thread_id]

        # Emit STATE_SNAPSHOT if AG-UI protocol is enabled and this is a new conversation
        if self.event_builder and state.stage == "initial":
            snapshot = self._create_initial_snapshot(state)
            snapshot_event = self.event_builder.state_snapshot(snapshot)
            yield snapshot_event

        # Route based on current stage
        if state.stage == "initial" and file_content:
            async for event in self._start_collection(thread_id, state, file_content):
                yield event

        elif state.stage == "collecting" and message:
            async for event in self._continue_collection(thread_id, state, message):
                yield event

        elif state.stage == "complete":
            if self.event_builder:
                yield self.event_builder.text_message_content(
                    "✅ Onboarding đã hoàn tất! Upload file mới để bắt đầu lại."
                )

    async def _start_collection(
        self, thread_id: str, state: ConversationState, file_content: str
    ) -> AsyncIterator[Dict[str, Any]]:
        """Start the data collection process"""

        # Step 1: File Parsing
        step_id = None
        if self.event_builder:
            step_id, step_event = self.event_builder.step_started(
                "file_parsing",
                metadata={
                    "file_size": len(file_content),
                    "description": "Parsing employee information from uploaded file",
                },
            )
            yield step_event

        # Emit AG-UI text message
        if self.event_builder:
            yield self.event_builder.text_message_content("📄 Đang đọc file của bạn...")

        await asyncio.sleep(0.5)

        # Execute file parsing with tool call wrapper
        parsed_data = None
        try:
            if self.event_builder:
                # Emit tool call events and execute parsing
                tool_wrapper = ToolCallWrapper(self.event_builder)
                result_captured = False
                async for tool_event in tool_wrapper.execute_tool(
                    tool_name="parse_employee_file",
                    tool_fn=parse_employee_info_from_text,
                    args={"text": file_content},
                    metadata={"file_size": len(file_content)},
                ):
                    yield tool_event
                    # Capture result from TOOL_RESULT event
                    if tool_event.get("type") == "TOOL_RESULT" and not tool_event.get(
                        "error"
                    ):
                        parsed_data = tool_event.get("result")
                        result_captured = True

                # If we didn't capture result (shouldn't happen), parse directly as fallback
                if not result_captured or parsed_data is None:
                    parsed_data = parse_employee_info_from_text(file_content)
            else:
                # No event builder, just parse directly
                parsed_data = parse_employee_info_from_text(file_content)

        except Exception as e:
            # Emit step error and text message
            if self.event_builder and step_id:
                yield self.event_builder.step_error(
                    step_id,
                    "file_parsing",
                    str(e),
                    error_type="ParseError",
                    recoverable=False,
                )
                yield self.event_builder.text_message_content(
                    f"❌ Không thể đọc file: {str(e)}"
                )
            return

        # Emit step finished for file parsing
        if self.event_builder and step_id:
            yield self.event_builder.step_finished(
                step_id, "file_parsing", metadata={"fields_found": len(parsed_data)}
            )

        # Step 2: Missing Field Detection
        detection_step_id = None
        if self.event_builder:
            detection_step_id, detection_event = self.event_builder.step_started(
                "missing_detection",
                metadata={"description": "Identifying missing required fields"},
            )
            yield detection_event

        # Identify missing required fields
        required_fields = get_required_field_names()
        missing = [
            field
            for field in required_fields
            if field not in parsed_data or not parsed_data[field]
        ]

        # Update state
        state.employee_data = parsed_data
        state.missing_fields = missing
        state.current_field_index = 0

        # Emit step finished for missing detection
        if self.event_builder and detection_step_id:
            yield self.event_builder.step_finished(
                detection_step_id,
                "missing_detection",
                metadata={
                    "missing_count": len(missing),
                    "found_count": len(parsed_data),
                    "total_required": len(required_fields),
                },
            )

        # Build and publish onboarding plan (checklist/timeline)
        if self.event_builder:
            tool_wrapper = ToolCallWrapper(self.event_builder)
            plan = None
            async for tool_event in tool_wrapper.execute_tool(
                tool_name="plan_onboarding_steps",
                tool_fn=plan_onboarding_steps,
                args={
                    "employee_data": parsed_data,
                    "required_fields": required_fields,
                    "missing_fields": missing,
                },
                metadata={
                    "required_total": len(required_fields),
                    "missing_count": len(missing),
                },
            ):
                yield tool_event
                if tool_event.get("type") == "TOOL_RESULT" and not tool_event.get(
                    "error"
                ):
                    plan = tool_event.get("result")

            if plan is not None:
                from app.models.agui_events import create_onboarding_plan_delta

                yield self.event_builder.state_delta(create_onboarding_plan_delta(plan))

        # Fill form immediately with available data using STATE_DELTA
        for field_name, field_value in parsed_data.items():
            field_config = get_field_config(field_name)
            if field_config:
                await asyncio.sleep(0.1)

                # Emit STATE_DELTA for form update
                if self.event_builder:
                    from app.models.agui_events import create_form_field_delta

                    delta = create_form_field_delta(
                        field_name, field_value, filled=True
                    )
                    yield self.event_builder.state_delta(delta)

        if not missing:
            # All fields present - proceed to form filling
            if self.event_builder:
                yield self.event_builder.text_message_content(
                    "✅ File đầy đủ! Tất cả thông tin đều có."
                )
            state.stage = "complete"

            # Show complete data
            if self.event_builder:
                yield self.event_builder.text_message_content(
                    f"📋 **Thông tin đã đọc được:**\n\n{format_employee_data_for_display(parsed_data)}"
                )

            # Start form filling
            async for event in self._fill_form_progressively(thread_id, state):
                yield event

        else:
            # Missing fields - start collection
            filled_count = len(required_fields) - len(missing)
            total_count = len(required_fields)

            available_display = format_employee_data_for_display(parsed_data)
            missing_labels = [
                get_field_config(f).label for f in missing if get_field_config(f)
            ]

            if self.event_builder:
                yield self.event_builder.text_message_content(
                    f"""📋 **Đã đọc được {filled_count}/{total_count} thông tin:**

✅ Có sẵn:
{available_display}

❌ Còn thiếu {len(missing)} thông tin:
{chr(10).join([f"• {label}" for label in missing_labels])}

💬 Không sao! Tôi sẽ hỏi từng cái một nhé."""
                )

            state.stage = "collecting"

            # Ask first missing field
            await asyncio.sleep(0.5)

            field_prompt = self._get_field_prompt(missing[0])
            if self.event_builder:
                yield self.event_builder.text_message_content(f"\n{field_prompt}")

    async def _continue_collection(
        self, thread_id: str, state: ConversationState, user_input: str
    ) -> AsyncIterator[Dict[str, Any]]:
        """Continue collecting missing fields"""

        missing = state.missing_fields
        current_index = state.current_field_index

        if current_index >= len(missing):
            if self.event_builder:
                yield self.event_builder.text_message_content(
                    "✅ Đã thu thập xong tất cả thông tin!"
                )
            return

        current_field_name = missing[current_index]
        field_config = get_field_config(current_field_name)

        # Start step for field collection
        required_count = len(get_required_field_names())
        current_progress = required_count - len(missing) + current_index + 1

        collect_step_id = None
        if self.event_builder:
            collect_step_id, collect_event = self.event_builder.step_started(
                f"collect_field_{current_field_name}",
                metadata={
                    "field_name": current_field_name,
                    "field_label": field_config.label,
                    "progress": {"current": current_progress, "total": required_count},
                },
            )
            yield collect_event

        # Check for skip
        if (
            user_input.lower() in ["skip", "bỏ qua", "next"]
            and not field_config.required
        ):
            if self.event_builder:
                yield self.event_builder.text_message_content(
                    f"⏭️ Đã bỏ qua {field_config.label}"
                )
            state.employee_data[current_field_name] = "TBD"

        else:
            # Validate input with tool call wrapper
            is_valid = False
            error_msg = ""

            if self.event_builder:
                # Emit tool call events for validation
                tool_wrapper = ToolCallWrapper(self.event_builder)
                async for tool_event in tool_wrapper.execute_tool(
                    tool_name="validate_field",
                    tool_fn=field_config.validate,
                    args={"value": user_input},
                    metadata={
                        "field_name": current_field_name,
                        "field_label": field_config.label,
                    },
                ):
                    yield tool_event
                    # Capture validation result
                    if tool_event.get("type") == "TOOL_RESULT" and not tool_event.get(
                        "error"
                    ):
                        result = tool_event.get("result")
                        if isinstance(result, tuple) and len(result) == 2:
                            is_valid, error_msg = result
            else:
                # No event builder, validate directly
                is_valid, error_msg = field_config.validate(user_input)

            if not is_valid:
                # Emit INTERRUPT for validation error (optional, for visibility)
                if self.event_builder:
                    interrupt_event = self.event_builder.interrupt(
                        interrupt_type="validation_error",
                        message=f"Invalid input: {error_msg}",
                        resumable=True,
                        context={
                            "field_name": current_field_name,
                            "field_label": field_config.label,
                            "provided_value": user_input,
                            "error_message": error_msg,
                        },
                    )
                    yield interrupt_event

                # Re-ask with error message
                if self.event_builder:
                    yield self.event_builder.text_message_content(
                        f"❌ {error_msg}\n\n{self._get_field_prompt(current_field_name)}"
                    )
                return

            # Save valid input
            state.employee_data[current_field_name] = user_input

            # Update form immediately with STATE_DELTA
            if self.event_builder:
                from app.models.agui_events import create_form_field_delta

                delta = create_form_field_delta(
                    current_field_name, user_input, filled=True
                )
                yield self.event_builder.state_delta(delta)

                from app.models.agui_events import (
                    create_onboarding_collect_item_status_delta,
                )

                yield self.event_builder.state_delta(
                    create_onboarding_collect_item_status_delta(
                        current_field_name, status="done"
                    )
                )

            # Confirm save
            if self.event_builder:
                yield self.event_builder.text_message_content(
                    f"✅ Đã lưu {field_config.label}: **{user_input}**"
                )

            # Emit step finished for successful collection
            if self.event_builder and collect_step_id:
                yield self.event_builder.step_finished(
                    collect_step_id,
                    f"collect_field_{current_field_name}",
                    metadata={"value_collected": True},
                )

        # Move to next field
        state.current_field_index += 1

        required_count = len(get_required_field_names())
        current_progress = required_count - len(missing) + state.current_field_index

        if state.current_field_index < len(missing):
            # Ask next field
            next_field = missing[state.current_field_index]

            await asyncio.sleep(0.3)

            if self.event_builder:
                yield self.event_builder.text_message_content(
                    f"\n📊 Progress: {current_progress}/{required_count}\n\n{self._get_field_prompt(next_field)}"
                )

        else:
            # All fields collected!
            if self.event_builder:
                yield self.event_builder.text_message_content(
                    f"""
🎉 **Hoàn tất thu thập thông tin!**

Tất cả {required_count} fields đã đủ. Bây giờ tôi sẽ điền vào form..."""
                )

            state.stage = "complete"

            # Auto-generate employee_id silently
            if (
                "employee_id" not in state.employee_data
                or not state.employee_data["employee_id"]
            ):
                emp_id = generate_employee_id(
                    state.employee_data.get("full_name", "Unknown"),
                    state.employee_data.get("start_date", "01/01/2024"),
                )
                state.employee_data["employee_id"] = emp_id

            await asyncio.sleep(0.3)

            # Fill form silently
            async for event in self._fill_form_progressively(thread_id, state):
                yield event

    async def _fill_form_progressively(
        self, thread_id: str, state: ConversationState
    ) -> AsyncIterator[Dict[str, Any]]:
        """Fill form progressively and silently using STATE_DELTA"""

        # Fill form silently - no chat messages, only STATE_DELTA updates
        if self.event_builder:
            from app.models.agui_events import create_form_field_delta

            for field_name, field_value in state.employee_data.items():
                field_config = get_field_config(field_name)
                if field_config:
                    await asyncio.sleep(0.15)
                    delta = create_form_field_delta(
                        field_name, field_value, filled=True
                    )
                    yield self.event_builder.state_delta(delta)

        # Mark as ready for submission
        state.stage = "awaiting_confirmation"

        if self.event_builder:
            from app.models.agui_events import create_onboarding_phase_status_delta

            yield self.event_builder.state_delta(
                create_onboarding_phase_status_delta("collect", "done")
            )
            yield self.event_builder.state_delta(
                create_onboarding_phase_status_delta("review", "active")
            )

        # Emit INTERRUPT for approval
        if self.event_builder:
            yield self.event_builder.interrupt(
                interrupt_type="approval",
                message="🎉 All information collected! Please review and confirm to submit.",
                resumable=True,
                context={
                    "employee_data": state.employee_data,
                    "total_fields": len(state.employee_data),
                    "action_required": "confirm_submission",
                },
            )

    def _get_field_prompt(self, field_name: str) -> str:
        """Get chat prompt for a field"""
        field = get_field_config(field_name)
        if not field:
            return f"❓ {field_name}?"

        prompt = f"{field.prompt}"
        if field.example:
            prompt += f"\n💡 Ví dụ: {field.example}"
        return prompt

    def get_state(self, thread_id: str) -> Dict[str, Any]:
        """Get current state for a thread"""
        if thread_id in self.states:
            return self.states[thread_id].to_dict()
        return {"stage": "initial"}

    def clear_state(self, thread_id: str):
        """Clear state for a thread"""
        if thread_id in self.states:
            del self.states[thread_id]
