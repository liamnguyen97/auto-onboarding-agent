"""Utility functions for parsing employee information from text files"""

import re
from datetime import datetime


def parse_employee_info_from_text(text: str) -> dict:
    """
    Parse employee information from plain text file.

    Expected format:
        Name: John Doe
        DOB: 15/03/1990
        Email: [email protected]
        ...

    Returns:
        dict: Parsed employee data
    """
    data = {}

    # Define field mappings (text variations -> field name)
    field_patterns = {
        "full_name": [r"name\s*:", r"full\s*name\s*:", r"họ\s*tên\s*:"],
        "dob": [
            r"dob\s*:",
            r"date\s*of\s*birth\s*:",
            r"ngày\s*sinh\s*:",
            r"birth\s*date\s*:",
        ],
        "email": [r"email\s*:", r"e-mail\s*:"],
        "phone": [
            r"phone\s*:",
            r"mobile\s*:",
            r"telephone\s*:",
            r"số\s*điện\s*thoại\s*:",
            r"điện\s*thoại\s*:",
        ],
        "position": [
            r"position\s*:",
            r"job\s*title\s*:",
            r"title\s*:",
            r"vị\s*trí\s*:",
            r"chức\s*vụ\s*:",
        ],
        "department": [r"department\s*:", r"dept\s*:", r"phòng\s*ban\s*:"],
        "start_date": [
            r"start\s*date\s*:",
            r"join\s*date\s*:",
            r"ngày\s*bắt\s*đầu\s*:",
            r"ngày\s*vào\s*:",
        ],
        "manager_name": [
            r"manager\s*:",
            r"manager\s*name\s*:",
            r"line\s*manager\s*:",
            r"quản\s*lý\s*:",
        ],
        "employee_id": [
            r"employee\s*id\s*:",
            r"emp\s*id\s*:",
            r"id\s*:",
            r"mã\s*nhân\s*viên\s*:",
        ],
    }

    lines = text.strip().split("\n")

    for line in lines:
        line = line.strip()
        if not line or ":" not in line:
            continue

        # Try to match each field pattern
        matched = False
        for field_name, patterns in field_patterns.items():
            if matched:
                break
            for pattern in patterns:
                match = re.match(f"{pattern}\\s*(.+)", line, re.IGNORECASE)
                if match:
                    value = match.group(1).strip()
                    if value and value.lower() not in [
                        "",
                        "n/a",
                        "null",
                        "none",
                        "tbd",
                    ]:
                        data[field_name] = value
                        matched = True
                    break

    return data


def generate_employee_id(full_name: str, start_date: str) -> str:
    """
    Generate employee ID from name and start date.

    Format: EH{YEAR}{INITIALS}{RANDOM}
    Example: EH2024NVL5678

    Args:
        full_name: Employee full name
        start_date: Start date in DD/MM/YYYY format

    Returns:
        str: Generated employee ID
    """
    import random

    # Extract year from start_date
    try:
        date_parts = start_date.split("/")
        if len(date_parts) == 3:
            year = date_parts[2]
        else:
            year = datetime.now().year
    except:
        year = datetime.now().year

    # Get initials from name
    name_parts = full_name.strip().split()
    initials = "".join([part[0].upper() for part in name_parts if part])

    # Generate random number
    random_num = random.randint(1000, 9999)

    return f"EH{year}{initials}{random_num}"


def format_employee_data_for_display(data: dict) -> str:
    """Format employee data for display in chat"""
    from app.models.field_config import get_field_config

    lines = []
    for field_name, value in data.items():
        field = get_field_config(field_name)
        if field:
            lines.append(f"• {field.label}: {value}")

    return "\n".join(lines) if lines else "Không có thông tin"
