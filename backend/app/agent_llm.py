"""Multi-Turn Onboarding Agent with LLM Integration"""

import uuid
import asyncio
from collections import defaultdict
from typing import Dict, Any, AsyncIterator, Optional

from app.models.field_config import (
    get_field_config,
    get_required_field_names,
)
from app.utils.parser import (
    parse_employee_info_from_text,
    generate_employee_id,
    format_employee_data_for_display,
)
from app.llm_agent import LLMAgent
from app.models.agui_events import EventBuilder
from app.onboarding_plan import plan_onboarding_steps
from app.tools import ToolCallWrapper


# Global storage for multi-turn conversation state
conversation_states = defaultdict(dict)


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


class MultiTurnOnboardingAgentLLM:
    """LLM-powered agent for intelligent conversation"""

    def __init__(self, api_key: Optional[str] = None):
        self.states = conversation_states
        self.llm = LLMAgent(api_key=api_key)
        self.event_builder = None  # Will be initialized per run

    async def process_message(
        self,
        thread_id: str,
        message: str,
        file_content: str = None,
        run_id: str = None,
    ) -> AsyncIterator[Dict[str, Any]]:
        """Process user message with LLM intelligence and AG-UI protocol"""

        # Initialize EventBuilder (AG-UI protocol is always enabled)
        if not run_id:
            raise ValueError("run_id is required for AG-UI protocol")
        self.event_builder = EventBuilder(run_id=run_id, thread_id=thread_id)

        if thread_id not in self.states:
            self.states[thread_id] = ConversationState()

        state = self.states[thread_id]

        # Route based on stage
        if state.stage == "initial" and file_content:
            async for event in self._start_collection(thread_id, state, file_content):
                yield event

        elif state.stage == "collecting" and message:
            async for event in self._continue_collection_llm(thread_id, state, message):
                yield event

        elif state.stage == "complete":
            if self.event_builder:
                yield self.event_builder.text_message_content(
                    "✅ Onboarding đã hoàn tất! Upload file mới để bắt đầu lại."
                )

    async def _start_collection(
        self, thread_id: str, state: ConversationState, file_content: str
    ) -> AsyncIterator[Dict[str, Any]]:
        """Start collection with LLM-generated summary"""

        if self.event_builder:
            yield self.event_builder.text_message_content("📄 Đang đọc file của bạn...")
        await asyncio.sleep(0.5)

        parsed_data = None
        try:
            if self.event_builder:
                tool_wrapper = ToolCallWrapper(self.event_builder)
                result_captured = False
                async for tool_event in tool_wrapper.execute_tool(
                    tool_name="parse_employee_file",
                    tool_fn=parse_employee_info_from_text,
                    args={"text": file_content},
                    metadata={"file_size": len(file_content)},
                ):
                    yield tool_event
                    if tool_event.get("type") == "TOOL_RESULT" and not tool_event.get(
                        "error"
                    ):
                        parsed_data = tool_event.get("result")
                        result_captured = True

                if not result_captured or parsed_data is None:
                    parsed_data = parse_employee_info_from_text(file_content)
            else:
                parsed_data = parse_employee_info_from_text(file_content)
        except Exception as e:
            if self.event_builder:
                yield self.event_builder.text_message_content(
                    f"❌ Không thể đọc file: {str(e)}"
                )
            return

        # Identify missing fields
        required_fields = get_required_field_names()
        missing = [
            field
            for field in required_fields
            if field not in parsed_data or not parsed_data[field]
        ]

        state.employee_data = parsed_data
        state.missing_fields = missing
        state.current_field_index = 0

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
                if self.event_builder:
                    from app.models.agui_events import create_form_field_delta

                    delta = create_form_field_delta(
                        field_name, field_value, filled=True
                    )
                    yield self.event_builder.state_delta(delta)

        if not missing:
            # All complete
            if self.event_builder:
                yield self.event_builder.text_message_content(
                    "✅ File đầy đủ! Tất cả thông tin đều có."
                )
            state.stage = "complete"

            if self.event_builder:
                yield self.event_builder.text_message_content(
                    f"📋 **Thông tin đã đọc:**\n\n{format_employee_data_for_display(parsed_data)}"
                )

            async for event in self._fill_form_progressively(thread_id, state):
                yield event

        else:
            # Generate summary with LLM
            summary = None
            if self.event_builder:
                tool_wrapper = ToolCallWrapper(self.event_builder)
                async for tool_event in tool_wrapper.execute_tool(
                    tool_name="llm_generate_missing_fields_summary",
                    tool_fn=self.llm.generate_missing_fields_summary,
                    args={"available_fields": parsed_data, "missing_fields": missing},
                    metadata={"missing_count": len(missing)},
                ):
                    yield tool_event
                    if tool_event.get("type") == "TOOL_RESULT" and not tool_event.get(
                        "error"
                    ):
                        summary = tool_event.get("result")

                if summary is None:
                    summary = await self.llm.generate_missing_fields_summary(
                        parsed_data, missing
                    )
            else:
                summary = await self.llm.generate_missing_fields_summary(
                    parsed_data, missing
                )

            filled_count = len(required_fields) - len(missing)
            total_count = len(required_fields)

            available_display = format_employee_data_for_display(parsed_data)

            if self.event_builder:
                yield self.event_builder.text_message_content(
                    f"""📋 **Đã đọc được {filled_count}/{total_count} thông tin:**

✅ Có sẵn:
{available_display}

{summary}"""
                )

            state.stage = "collecting"

            # Generate first question with LLM
            await asyncio.sleep(0.5)

            first_question = None
            if self.event_builder:
                tool_wrapper = ToolCallWrapper(self.event_builder)
                async for tool_event in tool_wrapper.execute_tool(
                    tool_name="llm_generate_field_question",
                    tool_fn=self.llm.generate_field_question,
                    args={"field_name": missing[0]},
                    metadata={"field_name": missing[0]},
                ):
                    yield tool_event
                    if tool_event.get("type") == "TOOL_RESULT" and not tool_event.get(
                        "error"
                    ):
                        first_question = tool_event.get("result")

                if first_question is None:
                    first_question = await self.llm.generate_field_question(missing[0])
            else:
                first_question = await self.llm.generate_field_question(missing[0])
            if self.event_builder:
                yield self.event_builder.text_message_content(f"\n{first_question}")

    async def _continue_collection_llm(
        self, thread_id: str, state: ConversationState, user_input: str
    ) -> AsyncIterator[Dict[str, Any]]:
        """Continue collection using LLM for validation and extraction"""

        missing = state.missing_fields
        current_index = state.current_field_index

        if current_index >= len(missing):
            if self.event_builder:
                yield self.event_builder.text_message_content("✅ Đã thu thập xong!")
            return

        current_field_name = missing[current_index]
        field_config = get_field_config(current_field_name)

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
            # Use LLM to validate and extract
            validation_result = None
            if self.event_builder:
                tool_wrapper = ToolCallWrapper(self.event_builder)
                async for tool_event in tool_wrapper.execute_tool(
                    tool_name="llm_validate_and_extract",
                    tool_fn=self.llm.validate_and_extract,
                    args={"user_input": user_input, "field_name": current_field_name},
                    metadata={"field_name": current_field_name},
                ):
                    yield tool_event
                    if tool_event.get("type") == "TOOL_RESULT" and not tool_event.get(
                        "error"
                    ):
                        validation_result = tool_event.get("result")

                if validation_result is None:
                    validation_result = await self.llm.validate_and_extract(
                        user_input, current_field_name
                    )
            else:
                validation_result = await self.llm.validate_and_extract(
                    user_input, current_field_name
                )

            is_valid, extracted_value, error = validation_result

            if not is_valid:
                # LLM says invalid - generate friendly re-ask
                retry_question = None
                if self.event_builder:
                    tool_wrapper = ToolCallWrapper(self.event_builder)
                    async for tool_event in tool_wrapper.execute_tool(
                        tool_name="llm_generate_field_question",
                        tool_fn=self.llm.generate_field_question,
                        args={"field_name": current_field_name},
                        metadata={"field_name": current_field_name},
                    ):
                        yield tool_event
                        if tool_event.get("type") == "TOOL_RESULT" and not tool_event.get(
                            "error"
                        ):
                            retry_question = tool_event.get("result")

                    if retry_question is None:
                        retry_question = await self.llm.generate_field_question(
                            current_field_name
                        )
                else:
                    retry_question = await self.llm.generate_field_question(
                        current_field_name
                    )
                if self.event_builder:
                    yield self.event_builder.text_message_content(
                        f"❌ {error}\n\n{retry_question}"
                    )
                return

            # Valid! Save and acknowledge with LLM-generated message
            state.employee_data[current_field_name] = extracted_value

            # Update form immediately with STATE_DELTA
            if self.event_builder:
                from app.models.agui_events import create_form_field_delta

                delta = create_form_field_delta(
                    current_field_name, extracted_value, filled=True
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

            # Generate friendly acknowledgment
            ack_messages = [
                f"✅ Tuyệt! Đã lưu {field_config.label}: **{extracted_value}**",
                f"✅ Cảm ơn! {field_config.label} của bạn là **{extracted_value}**",
                f"✅ Perfect! Đã ghi nhận {field_config.label}: **{extracted_value}**",
            ]
            import random

            if self.event_builder:
                yield self.event_builder.text_message_content(
                    random.choice(ack_messages)
                )

        # Move to next
        state.current_field_index += 1

        required_count = len(get_required_field_names())
        current_progress = required_count - len(missing) + state.current_field_index

        if state.current_field_index < len(missing):
            # Ask next field with LLM
            next_field = missing[state.current_field_index]

            await asyncio.sleep(0.3)

            next_question = None
            if self.event_builder:
                tool_wrapper = ToolCallWrapper(self.event_builder)
                async for tool_event in tool_wrapper.execute_tool(
                    tool_name="llm_generate_field_question",
                    tool_fn=self.llm.generate_field_question,
                    args={"field_name": next_field},
                    metadata={"field_name": next_field},
                ):
                    yield tool_event
                    if tool_event.get("type") == "TOOL_RESULT" and not tool_event.get(
                        "error"
                    ):
                        next_question = tool_event.get("result")

                if next_question is None:
                    next_question = await self.llm.generate_field_question(next_field)
            else:
                next_question = await self.llm.generate_field_question(next_field)
            if self.event_builder:
                yield self.event_builder.text_message_content(
                    f"\n📊 Progress: {current_progress}/{required_count}\n\n{next_question}"
                )

        else:
            # All collected!
            if self.event_builder:
                yield self.event_builder.text_message_content(
                    f"""
🎉 **Hoàn tất thu thập thông tin!**

Tất cả {required_count} fields đã đủ. Bây giờ tôi sẽ điền vào form..."""
                )

            state.stage = "complete"

            if self.event_builder:
                from app.models.agui_events import create_onboarding_phase_status_delta

                yield self.event_builder.state_delta(
                    create_onboarding_phase_status_delta("collect", "done")
                )
                yield self.event_builder.state_delta(
                    create_onboarding_phase_status_delta("review", "active")
                )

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

            # Fill form silently
            await asyncio.sleep(0.3)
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

    def get_state(self, thread_id: str) -> Dict[str, Any]:
        """Get current state"""
        if thread_id in self.states:
            return self.states[thread_id].to_dict()
        return {"stage": "initial"}

    def clear_state(self, thread_id: str):
        """Clear state"""
        if thread_id in self.states:
            del self.states[thread_id]
