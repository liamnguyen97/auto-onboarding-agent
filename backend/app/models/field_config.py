from dataclasses import dataclass
from typing import Optional, Callable
from enum import Enum
import re


class FieldType(Enum):
    TEXT = "text"
    EMAIL = "email"
    PHONE = "phone"
    DATE = "date"
    SELECT = "select"


@dataclass
class FieldConfig:
    """Configuration for each onboarding field"""

    name: str
    label: str
    field_type: FieldType
    required: bool
    prompt: str  # Chat prompt to ask user
    validation_pattern: Optional[str] = None
    validation_fn: Optional[Callable] = None
    error_message: str = "Invalid format"
    example: Optional[str] = None

    def validate(self, value: str) -> tuple[bool, str]:
        """Validate user input"""
        if not value or not value.strip():
            if self.required:
                return False, f"{self.label} không được để trống"
            return True, ""  # Optional field can be empty

        # Use custom validation function if provided
        if self.validation_fn:
            return self.validation_fn(value)

        # Use regex pattern
        if self.validation_pattern:
            if not re.match(self.validation_pattern, value.strip()):
                return False, self.error_message

        return True, ""


# Validation functions
def validate_phone(value: str) -> tuple[bool, str]:
    """Validate phone number - must have at least 10 digits"""
    digits_only = re.sub(r"\D", "", value)
    if len(digits_only) >= 10:
        return True, ""
    return False, "Số điện thoại phải có ít nhất 10 chữ số"


# Define all required fields
REQUIRED_FIELDS = [
    FieldConfig(
        name="full_name",
        label="Họ và tên",
        field_type=FieldType.TEXT,
        required=True,
        prompt="📝 Họ và tên đầy đủ của bạn?",
        example="Nguyễn Văn Liam",
    ),
    FieldConfig(
        name="dob",
        label="Ngày sinh",
        field_type=FieldType.DATE,
        required=True,
        prompt="📅 Ngày sinh của bạn? (DD/MM/YYYY)",
        validation_pattern=r"^\d{2}/\d{2}/\d{4}$",
        error_message="Format phải là DD/MM/YYYY (VD: 15/03/1990)",
        example="15/03/1990",
    ),
    FieldConfig(
        name="email",
        label="Email",
        field_type=FieldType.EMAIL,
        required=True,
        prompt="📧 Email của bạn?",
        validation_pattern=r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$",
        error_message="Email không hợp lệ",
        example="[email protected]",
    ),
    FieldConfig(
        name="phone",
        label="Số điện thoại",
        field_type=FieldType.PHONE,
        required=True,
        prompt="📱 Số điện thoại của bạn?",
        validation_fn=validate_phone,
        example="+84 912 345 678 hoặc 0912345678",
    ),
    FieldConfig(
        name="position",
        label="Vị trí công việc",
        field_type=FieldType.TEXT,
        required=True,
        prompt="💼 Vị trí công việc của bạn?",
        example="Senior AI Engineer",
    ),
    FieldConfig(
        name="department",
        label="Phòng ban",
        field_type=FieldType.TEXT,
        required=True,
        prompt="🏢 Phòng ban nào?",
        example="Engineering",
    ),
    FieldConfig(
        name="start_date",
        label="Ngày bắt đầu",
        field_type=FieldType.DATE,
        required=True,
        prompt="📆 Ngày bắt đầu làm việc? (DD/MM/YYYY)",
        validation_pattern=r"^\d{2}/\d{2}/\d{4}$",
        error_message="Format phải là DD/MM/YYYY",
        example="01/03/2024",
    ),
    FieldConfig(
        name="manager_name",
        label="Tên Manager",
        field_type=FieldType.TEXT,
        required=False,  # Optional field
        prompt="👔 Tên Manager của bạn? (Hoặc gõ 'skip' để bỏ qua)",
        example="Aaron Paulus",
    ),
    FieldConfig(
        name="employee_id",
        label="Employee ID",
        field_type=FieldType.TEXT,
        required=False,  # Auto-generated if missing
        prompt="🆔 Employee ID? (Hoặc để tôi tự tạo)",
        example="EH2024001",
    ),
]


def get_field_config(field_name: str) -> Optional[FieldConfig]:
    """Get config for a specific field"""
    return next((f for f in REQUIRED_FIELDS if f.name == field_name), None)


def get_required_field_names() -> list[str]:
    """Get list of required field names"""
    return [f.name for f in REQUIRED_FIELDS if f.required]


def get_all_field_names() -> list[str]:
    """Get list of all field names"""
    return [f.name for f in REQUIRED_FIELDS]
