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

    async def process_message(
        self, thread_id: str, message: str, file_content: str = None
    ) -> AsyncIterator[Dict[str, Any]]:
        """
        Process user message and yield events.

        Args:
            thread_id: Unique conversation thread ID
            message: User's message
            file_content: Optional file content if uploaded

        Yields:
            dict: Events to send to frontend
        """
        # Get or create state
        if thread_id not in self.states:
            self.states[thread_id] = ConversationState()

        state = self.states[thread_id]

        # Route based on current stage
        if state.stage == "initial" and file_content:
            async for event in self._start_collection(thread_id, state, file_content):
                yield event

        elif state.stage == "collecting" and message:
            async for event in self._continue_collection(thread_id, state, message):
                yield event

        elif state.stage == "complete":
            yield {
                "type": "text",
                "content": "✅ Onboarding đã hoàn tất! Upload file mới để bắt đầu lại.",
            }

    async def _start_collection(
        self, thread_id: str, state: ConversationState, file_content: str
    ) -> AsyncIterator[Dict[str, Any]]:
        """Start the data collection process"""

        yield {"type": "text", "content": "📄 Đang đọc file của bạn..."}

        await asyncio.sleep(0.5)

        try:
            parsed_data = parse_employee_info_from_text(file_content)
        except Exception as e:
            yield {"type": "text", "content": f"❌ Không thể đọc file: {str(e)}"}
            return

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
            # All fields present - proceed to form filling
            yield {
                "type": "text",
                "content": "✅ File đầy đủ! Tất cả thông tin đều có.",
            }
            state.stage = "complete"

            # Show complete data
            yield {
                "type": "text",
                "content": f"📋 **Thông tin đã đọc được:**\n\n{format_employee_data_for_display(parsed_data)}",
            }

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

            yield {
                "type": "text",
                "content": f"""📋 **Đã đọc được {filled_count}/{total_count} thông tin:**

✅ Có sẵn:
{available_display}

❌ Còn thiếu {len(missing)} thông tin:
{chr(10).join([f"• {label}" for label in missing_labels])}

💬 Không sao! Tôi sẽ hỏi từng cái một nhé.""",
            }

            state.stage = "collecting"

            # Ask first missing field
            await asyncio.sleep(0.5)

            field_prompt = self._get_field_prompt(missing[0])
            yield {
                "type": "text",
                "content": f"\n{field_prompt}",
            }

            # Send progress update
            yield {
                "type": "progress",
                "current": filled_count + 1,
                "total": total_count,
                "current_field": missing[0],
            }

    async def _continue_collection(
        self, thread_id: str, state: ConversationState, user_input: str
    ) -> AsyncIterator[Dict[str, Any]]:
        """Continue collecting missing fields"""

        missing = state.missing_fields
        current_index = state.current_field_index

        if current_index >= len(missing):
            yield {
                "type": "text",
                "content": "✅ Đã thu thập xong tất cả thông tin!",
            }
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
            # Validate input
            is_valid, error_msg = field_config.validate(user_input)

            if not is_valid:
                # Re-ask with error message
                yield {
                    "type": "text",
                    "content": f"❌ {error_msg}\n\n{self._get_field_prompt(current_field_name)}",
                }
                return

            # Save valid input
            state.employee_data[current_field_name] = user_input

            # Update form immediately
            yield {
                "type": "form_field",
                "field_name": current_field_name,
                "field_label": field_config.label,
                "field_value": user_input,
            }

            yield {
                "type": "text",
                "content": f"✅ Đã lưu {field_config.label}: **{user_input}**",
            }

        # Move to next field
        state.current_field_index += 1

        required_count = len(get_required_field_names())
        current_progress = required_count - len(missing) + state.current_field_index

        if state.current_field_index < len(missing):
            # Ask next field
            next_field = missing[state.current_field_index]

            await asyncio.sleep(0.3)

            yield {
                "type": "text",
                "content": f"\n📊 Progress: {current_progress}/{required_count}\n\n{self._get_field_prompt(next_field)}",
            }

            # Send progress update
            yield {
                "type": "progress",
                "current": current_progress + 1,
                "total": required_count,
                "current_field": next_field,
            }

        else:
            # All fields collected!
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

            await asyncio.sleep(0.3)

            # Fill form silently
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
