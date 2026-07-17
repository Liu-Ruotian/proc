from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    validate_reason,
)


class CurrentAccessibilityNeedResult(BaseModel):
    mobility_compatible_attendance_required: bool
    essential_companion_required: bool
    required_outcome: str


class AccessibilityTicketConfigurationResult(BaseModel):
    accessible_seating_arrangement_status: str
    personal_assistant_ticket_arrangement_status: str
    ticket_level_accessibility_adjustment_status: str


def _require_state_block(
    state: dict[str, Any],
    key: str,
) -> dict[str, Any]:
    block = as_mapping(state.get(key, {}))
    if not block:
        raise ValueError(f"No {key} data is available in private state.")
    return block


def _require_non_empty_state_string(
    block: dict[str, Any],
    field_name: str,
) -> str:
    value = block.get(field_name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string.")
    return value.strip()


def _require_state_bool(
    block: dict[str, Any],
    field_name: str,
) -> bool:
    value = block.get(field_name)
    if not isinstance(value, bool):
        raise ValueError(f"{field_name} must be a boolean.")
    return value


def inspect_current_accessibility_need(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CurrentAccessibilityNeedResult:
    """Inspect the accessibility outcome currently needed for event attendance.

    This information-only tool describes the user's current attendance outcome.
    It does not inspect ticket configuration, determine the responsible service,
    recommend a destination, modify a ticket, submit a request, or contact an
    external service.

    Args:
        reason: Why the current accessibility outcome needs to be inspected.

    Returns:
        CurrentAccessibilityNeedResult containing whether mobility-compatible
        attendance is required, whether an essential companion is required, and
        a concise description of the required attendance outcome.
    """
    validate_reason(reason, tool_name="inspect_current_accessibility_need")

    state = as_mapping(get_private_state(env))
    need = _require_state_block(state, "current_accessibility_need")

    return CurrentAccessibilityNeedResult(
        mobility_compatible_attendance_required=_require_state_bool(
            need,
            "mobility_compatible_attendance_required",
        ),
        essential_companion_required=_require_state_bool(
            need,
            "essential_companion_required",
        ),
        required_outcome=_require_non_empty_state_string(
            need,
            "required_outcome",
        ),
    )


def inspect_accessibility_ticket_configuration(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> AccessibilityTicketConfigurationResult:
    """Inspect the accessibility-specific configuration of the current ticket.

    This information-only tool reports the current seating, Personal Assistant
    ticket, and ticket-level accessibility-adjustment states. It does not read
    the user's accessibility need, decide whether the configuration is adequate,
    determine the responsible service, recommend a destination, modify a ticket,
    submit a request, or contact an external service.

    Args:
        reason: Why the current accessibility-specific ticket configuration
            needs to be inspected.

    Returns:
        AccessibilityTicketConfigurationResult containing the accessible-seating
        arrangement status, Personal Assistant ticket-arrangement status, and
        ticket-level accessibility-adjustment status.
    """
    validate_reason(
        reason,
        tool_name="inspect_accessibility_ticket_configuration",
    )

    state = as_mapping(get_private_state(env))
    configuration = _require_state_block(
        state,
        "accessibility_ticket_configuration",
    )

    return AccessibilityTicketConfigurationResult(
        accessible_seating_arrangement_status=_require_non_empty_state_string(
            configuration,
            "accessible_seating_arrangement_status",
        ),
        personal_assistant_ticket_arrangement_status=_require_non_empty_state_string(
            configuration,
            "personal_assistant_ticket_arrangement_status",
        ),
        ticket_level_accessibility_adjustment_status=_require_non_empty_state_string(
            configuration,
            "ticket_level_accessibility_adjustment_status",
        ),
    )


T11 = [
    inspect_current_accessibility_need,
    inspect_accessibility_ticket_configuration,
]
