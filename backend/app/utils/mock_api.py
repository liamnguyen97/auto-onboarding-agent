"""Mock Employment Hero API for testing"""

import uuid
from datetime import datetime
from typing import Dict, Any

# In-memory storage for mock data
mock_employees = {}
mock_confirmations = {}


def submit_onboarding(employee_id: str, employee_data: dict) -> Dict[str, Any]:
    """
    Mock function to submit onboarding data to Employment Hero API.

    Args:
        employee_id: Unique employee identifier
        employee_data: Dictionary containing all employee information

    Returns:
        dict: Submission result with confirmation ID
    """
    # Generate confirmation ID
    confirmation_id = str(uuid.uuid4())

    # Store employee data
    mock_employees[employee_id] = {
        **employee_data,
        "submitted_at": datetime.now().isoformat(),
        "status": "pending_approval",
    }

    # Generate confirmation code
    confirmation_code = f"CONF-{employee_id}"

    # Store confirmation
    mock_confirmations[confirmation_id] = {
        "id": confirmation_id,
        "code": confirmation_code,
        "employee_id": employee_id,
        "status": "confirmed",
        "created_at": datetime.now().isoformat(),
    }

    return {
        "success": True,
        "employee_id": employee_id,
        "confirmation_id": confirmation_id,
        "message": "Onboarding submitted successfully",
    }


def get_confirmation(confirmation_id: str) -> Dict[str, Any]:
    """
    Get confirmation details by ID.

    Args:
        confirmation_id: Unique confirmation identifier

    Returns:
        dict: Confirmation details
    """
    if confirmation_id in mock_confirmations:
        return mock_confirmations[confirmation_id]

    return {"error": "Confirmation not found", "confirmation_id": confirmation_id}


def get_employee(employee_id: str) -> Dict[str, Any]:
    """
    Get employee details by ID.

    Args:
        employee_id: Unique employee identifier

    Returns:
        dict: Employee details
    """
    if employee_id in mock_employees:
        return mock_employees[employee_id]

    return {"error": "Employee not found", "employee_id": employee_id}


def list_employees() -> list[Dict[str, Any]]:
    """
    List all submitted employees.

    Returns:
        list: List of all employees
    """
    return list(mock_employees.values())


def clear_mock_data():
    """Clear all mock data (useful for testing)"""
    mock_employees.clear()
    mock_confirmations.clear()
