"""
Onboarding plan utilities.

This module generates a UI-friendly "todo list" plan that can be streamed to the
frontend and updated incrementally via JSON Patch.
"""

from __future__ import annotations

from datetime import datetime, UTC
from typing import Any, Dict, List

from app.models.field_config import get_field_config


PhaseStatus = str  # "pending" | "active" | "done" | "error"


def plan_onboarding_steps(
    employee_data: Dict[str, Any],
    required_fields: List[str],
    missing_fields: List[str],
) -> Dict[str, Any]:
    """
    Build a UI-friendly onboarding plan.

    The plan is intentionally deterministic (demo-friendly) and is meant to be
    displayed as a checklist/timeline in the chat session.
    """
    now = datetime.now(UTC).isoformat()

    items: Dict[str, Dict[str, Any]] = {}
    for field_name in required_fields:
        cfg = get_field_config(field_name)
        has_value = bool(employee_data.get(field_name))
        items[field_name] = {
            "label": cfg.label if cfg else field_name,
            "status": "done" if has_value else "pending",
        }

    collect_status: PhaseStatus = "done" if not missing_fields else "active"
    review_status: PhaseStatus = "active" if not missing_fields else "pending"

    phases: Dict[str, Dict[str, Any]] = {
        "parse": {"label": "Parse file", "status": "done"},
        "collect": {
            "label": "Collect missing info",
            "status": collect_status,
            "items": items,
            "metadata": {
                "required_total": len(required_fields),
                "missing_count": len(missing_fields),
            },
        },
        "review": {"label": "Review & confirm", "status": review_status},
        "submit": {"label": "Submit onboarding", "status": "pending"},
        "provision": {"label": "Provision accounts", "status": "pending"},
    }

    return {
        "version": 1,
        "generated_at": now,
        "order": ["parse", "collect", "review", "submit", "provision"],
        "phases": phases,
    }

