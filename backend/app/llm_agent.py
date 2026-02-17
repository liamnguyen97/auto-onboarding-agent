"""LLM-powered agent using OpenAI for intelligent conversation"""

import json
import os
from typing import Optional, Dict, Any
from openai import OpenAI

from app.models.field_config import (
    get_field_config,
    get_required_field_names,
    REQUIRED_FIELDS,
)


class LLMAgent:
    """Agent powered by OpenAI LLM for natural conversation"""

    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize LLM agent with OpenAI.

        Args:
            api_key: OpenAI API key (if None, will load from env)
        """
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError(
                "OpenAI API key not found. Set OPENAI_API_KEY environment variable."
            )

        self.client = OpenAI(api_key=self.api_key)
        self.model = "gpt-4o-mini"  # Fast and cost-effective

    def generate_system_prompt(self, context: Dict[str, Any]) -> str:
        """
        Generate system prompt based on current context.

        Args:
            context: Current conversation context

        Returns:
            str: System prompt for LLM
        """
        required_fields_info = []
        for field in REQUIRED_FIELDS:
            required_fields_info.append(
                f"- {field.name} ({field.label}): {field.prompt}"
            )

        available_fields = context.get("employee_data", {})
        missing_fields = context.get("missing_fields", [])

        system_prompt = f"""You are a friendly AI assistant helping with employee onboarding.

Your task: Collect missing employee information through natural conversation.

REQUIRED FIELDS:
{chr(10).join(required_fields_info)}

CURRENT STATUS:
- Available fields: {", ".join(available_fields.keys()) if available_fields else "None"}
- Missing fields: {", ".join(missing_fields) if missing_fields else "None"}

INSTRUCTIONS:
1. Be conversational and friendly (use Vietnamese naturally)
2. Ask for ONE field at a time
3. Provide examples when asking
4. Validate the format based on field type
5. If user provides invalid format, explain gently and ask again
6. Extract data from freeform text (e.g., "mình sinh ngày 20 tháng 5" -> "20/05/YYYY")
7. Use emojis appropriately: 📅 for dates, 📧 for email, 📱 for phone, etc.

VALIDATION RULES:
- Dates: DD/MM/YYYY format (e.g., 15/03/1990)
- Email: Valid email format
- Phone: At least 10 digits

RESPONSE FORMAT:
Return JSON with:
{{
  "message": "Your conversational response to user",
  "extracted_data": {{"field_name": "value"}} or null,
  "validation_passed": true/false,
  "error": "Error message if validation failed" or null,
  "next_action": "ask_next_field" | "re_ask_current" | "complete"
}}
"""
        return system_prompt

    async def process_user_input(
        self,
        user_input: str,
        context: Dict[str, Any],
        current_field: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Process user input using LLM.

        Args:
            user_input: User's message
            context: Current conversation context
            current_field: Current field being collected

        Returns:
            dict: LLM response with action
        """
        system_prompt = self.generate_system_prompt(context)

        # Build user prompt with context
        user_prompt = f"""User said: "{user_input}"

Current field being collected: {current_field}

Task:
1. Extract the value for "{current_field}" from user's input
2. Validate the format
3. Generate a friendly response
4. Determine next action

Remember: Be conversational in Vietnamese!"""

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                response_format={"type": "json_object"},
                temperature=0.7,
            )

            result = json.loads(response.choices[0].message.content)
            return result

        except Exception as e:
            return {
                "message": f"❌ Có lỗi xảy ra với AI: {str(e)}",
                "extracted_data": None,
                "validation_passed": False,
                "error": str(e),
                "next_action": "re_ask_current",
            }

    async def generate_missing_fields_summary(
        self, available_fields: Dict[str, str], missing_fields: list[str]
    ) -> str:
        """
        Generate conversational summary of missing fields.

        Args:
            available_fields: Fields already available
            missing_fields: Fields that are missing

        Returns:
            str: Conversational summary
        """
        required_count = len(get_required_field_names())
        filled_count = len(available_fields)

        missing_labels = [
            get_field_config(f).label for f in missing_fields if get_field_config(f)
        ]

        system_prompt = """You are a friendly AI assistant.
Generate a warm, conversational message in Vietnamese telling the user:
1. How many fields are complete vs total
2. Which fields are missing
3. Encourage them that you'll help collect the missing information

Use emojis appropriately. Keep it brief (2-3 sentences)."""

        user_prompt = f"""Total required: {required_count}
Already have: {filled_count}
Missing: {", ".join(missing_labels)}

Generate friendly Vietnamese message."""

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.8,
            )

            return response.choices[0].message.content.strip()

        except Exception as e:
            # Fallback to template
            return f"""📋 **Đã có {filled_count}/{required_count} thông tin!**

❌ Còn thiếu: {", ".join(missing_labels)}

💬 Không sao! Tôi sẽ hỏi từng cái nhé."""

    async def generate_field_question(self, field_name: str) -> str:
        """
        Generate natural question for a field using LLM.

        Args:
            field_name: Field to ask about

        Returns:
            str: Natural question
        """
        field_config = get_field_config(field_name)
        if not field_config:
            return f"❓ {field_name}?"

        system_prompt = """You are a friendly AI assistant asking for employee information.
Generate a natural, conversational question in Vietnamese.
Include the emoji and example if provided.
Keep it brief and friendly."""

        user_prompt = f"""Field: {field_config.label}
Emoji: Extract from "{field_config.prompt}"
Example: {field_config.example if field_config.example else "None"}

Generate friendly Vietnamese question."""

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.8,
            )

            return response.choices[0].message.content.strip()

        except Exception as e:
            # Fallback to original prompt
            prompt = f"{field_config.prompt}"
            if field_config.example:
                prompt += f"\n💡 Ví dụ: {field_config.example}"
            return prompt

    async def validate_and_extract(
        self, user_input: str, field_name: str
    ) -> tuple[bool, str, Optional[str]]:
        """
        Validate and extract field value from user input using LLM.

        Args:
            user_input: User's message
            field_name: Field to extract

        Returns:
            tuple: (is_valid, extracted_value, error_message)
        """
        field_config = get_field_config(field_name)
        if not field_config:
            return False, user_input, "Unknown field"

        system_prompt = f"""You are a data extraction assistant.

Task: Extract and validate {field_config.label} from user input.

RULES:
- Field: {field_config.label} ({field_config.field_type.value})
- Required format: {field_config.validation_pattern if field_config.validation_pattern else "Any text"}
- Example: {field_config.example if field_config.example else "N/A"}

Extract the value and validate format.
Handle natural Vietnamese input (e.g., "ngày 20 tháng 5 năm 1995" -> "20/05/1995")

Return JSON:
{{
  "valid": true/false,
  "extracted_value": "extracted value in correct format",
  "error": "error message if invalid" or null
}}
"""

        user_prompt = f'User said: "{user_input}"\n\nExtract {field_config.label}.'

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                response_format={"type": "json_object"},
                temperature=0.3,  # Lower temp for extraction
            )

            result = json.loads(response.choices[0].message.content)

            if result.get("valid"):
                return True, result.get("extracted_value"), None
            else:
                return False, user_input, result.get("error")

        except Exception as e:
            # Fallback to basic validation
            is_valid, error = field_config.validate(user_input)
            return (
                is_valid,
                user_input if is_valid else None,
                error if not is_valid else None,
            )
