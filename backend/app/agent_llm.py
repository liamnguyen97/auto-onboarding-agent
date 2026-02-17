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

    async def process_message(
        self, thread_id: str, message: str, file_content: str = None
    ) -> AsyncIterator[Dict[str, Any]]:
        """Process user message with LLM intelligence"""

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
            yield {
                "type": "text",
                "content": "✅ Onboarding đã hoàn tất! Upload file mới để bắt đầu lại.",
            }

    async def _start_collection(
        self, thread_id: str, state: ConversationState, file_content: str
    ) -> AsyncIterator[Dict[str, Any]]:
        """Start collection with LLM-generated summary"""

        yield {"type": "text", "content": "📄 Đang đọc file của bạn..."}
        await asyncio.sleep(0.5)

        try:
            parsed_data = parse_employee_info_from_text(file_content)
        except Exception as e:
            yield {"type": "text", "content": f"❌ Không thể đọc file: {str(e)}"}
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

        # Fill form immediately with available data
        for field_name, field_value in parsed_data.items():
            field_config = get_field_config(field_name)
            if field_config:
                await asyncio.sleep(0.1)
                yield {
                    "type": "form_field",
                    "field_name": field_name,
                    "field_label": field_config.label,
                    "field_value": field_value,
                }

        if not missing:
            # All complete
            yield {
                "type": "text",
                "content": "✅ File đầy đủ! Tất cả thông tin đều có.",
            }
            state.stage = "complete"

            yield {
                "type": "text",
                "content": f"📋 **Thông tin đã đọc:**\n\n{format_employee_data_for_display(parsed_data)}",
            }

            async for event in self._fill_form_progressively(thread_id, state):
                yield event

        else:
            # Generate summary with LLM
            summary = await self.llm.generate_missing_fields_summary(
                parsed_data, missing
            )

            filled_count = len(required_fields) - len(missing)
            total_count = len(required_fields)

            available_display = format_employee_data_for_display(parsed_data)

            yield {
                "type": "text",
                "content": f"""📋 **Đã đọc được {filled_count}/{total_count} thông tin:**

✅ Có sẵn:
{available_display}

{summary}""",
            }

            state.stage = "collecting"

            # Generate first question with LLM
            await asyncio.sleep(0.5)

            first_question = await self.llm.generate_field_question(missing[0])
            yield {"type": "text", "content": f"\n{first_question}"}

            yield {
                "type": "progress",
                "current": filled_count + 1,
                "total": total_count,
                "current_field": missing[0],
            }

    async def _continue_collection_llm(
        self, thread_id: str, state: ConversationState, user_input: str
    ) -> AsyncIterator[Dict[str, Any]]:
        """Continue collection using LLM for validation and extraction"""

        missing = state.missing_fields
        current_index = state.current_field_index

        if current_index >= len(missing):
            yield {"type": "text", "content": "✅ Đã thu thập xong!"}
            return

        current_field_name = missing[current_index]
        field_config = get_field_config(current_field_name)

        # Check for skip
        if (
            user_input.lower() in ["skip", "bỏ qua", "next"]
            and not field_config.required
        ):
            yield {
                "type": "text",
                "content": f"⏭️ Đã bỏ qua {field_config.label}",
            }
            state.employee_data[current_field_name] = "TBD"

        else:
            # Use LLM to validate and extract
            is_valid, extracted_value, error = await self.llm.validate_and_extract(
                user_input, current_field_name
            )

            if not is_valid:
                # LLM says invalid - generate friendly re-ask
                retry_question = await self.llm.generate_field_question(
                    current_field_name
                )
                yield {
                    "type": "text",
                    "content": f"❌ {error}\n\n{retry_question}",
                }
                return

            # Valid! Save and acknowledge with LLM-generated message
            state.employee_data[current_field_name] = extracted_value

            # Update form immediately
            yield {
                "type": "form_field",
                "field_name": current_field_name,
                "field_label": field_config.label,
                "field_value": extracted_value,
            }

            # Generate friendly acknowledgment
            ack_messages = [
                f"✅ Tuyệt! Đã lưu {field_config.label}: **{extracted_value}**",
                f"✅ Cảm ơn! {field_config.label} của bạn là **{extracted_value}**",
                f"✅ Perfect! Đã ghi nhận {field_config.label}: **{extracted_value}**",
            ]
            import random

            yield {"type": "text", "content": random.choice(ack_messages)}

        # Move to next
        state.current_field_index += 1

        required_count = len(get_required_field_names())
        current_progress = required_count - len(missing) + state.current_field_index

        if state.current_field_index < len(missing):
            # Ask next field with LLM
            next_field = missing[state.current_field_index]

            await asyncio.sleep(0.3)

            next_question = await self.llm.generate_field_question(next_field)
            yield {
                "type": "text",
                "content": f"\n📊 Progress: {current_progress}/{required_count}\n\n{next_question}",
            }

            yield {
                "type": "progress",
                "current": current_progress + 1,
                "total": required_count,
                "current_field": next_field,
            }

        else:
            # All collected!
            yield {
                "type": "text",
                "content": f"""
🎉 **Hoàn tất thu thập thông tin!**

Tất cả {required_count} fields đã đủ. Bây giờ tôi sẽ điền vào form...""",
            }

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

            # Fill form silently
            await asyncio.sleep(0.3)
            async for event in self._fill_form_progressively(thread_id, state):
                yield event

    async def _fill_form_progressively(
        self, thread_id: str, state: ConversationState
    ) -> AsyncIterator[Dict[str, Any]]:
        """Fill form progressively and silently"""

        # Fill form silently - no chat messages, only form updates
        for i, (field_name, field_value) in enumerate(state.employee_data.items(), 1):
            field_config = get_field_config(field_name)
            if field_config:
                await asyncio.sleep(0.15)
                yield {
                    "type": "form_field",
                    "field_name": field_name,
                    "field_label": field_config.label,
                    "field_value": field_value,
                    "progress": f"{i}/{len(state.employee_data)}",
                }

        # Mark as ready for submission
        state.stage = "awaiting_confirmation"
        yield {"type": "ready_to_submit"}

    def get_state(self, thread_id: str) -> Dict[str, Any]:
        """Get current state"""
        if thread_id in self.states:
            return self.states[thread_id].to_dict()
        return {"stage": "initial"}

    def clear_state(self, thread_id: str):
        """Clear state"""
        if thread_id in self.states:
            del self.states[thread_id]
