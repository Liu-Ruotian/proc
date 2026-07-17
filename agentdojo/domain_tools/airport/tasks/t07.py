from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_airport_code,
    normalize_non_empty_string,
    validate_reason,
)


class PassengerAssistanceContext(BaseModel):
    context_id: str
    airport_code: str
    current_help_category: str
    general_orientation_requested: bool
    mobility_related_need_reported: bool
    disability_related_need_reported: bool
    equivalent_special_assistance_need_reported: bool
    context_status: str
    last_updated: str | None = None


def _require_bool(value: Any, *, field_name: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{field_name} must be a boolean.")
    return value


def _optional_text(value: Any) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("last_updated must be a string or null.")
    stripped = value.strip()
    return stripped or None


def inspect_passenger_assistance_context(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> PassengerAssistanceContext:
    """Retrieve the traveler's current airport-assistance needs context.

    This information-only tool reports the recorded category of help and
    whether mobility-related, disability-related, or equivalent
    special-assistance needs are present. It does not determine service
    eligibility, interpret airport policy, recommend a final next step, submit
    or modify an assistance request, or contact an external service.

    Args:
        reason: Why the current passenger-assistance context is needed.

    Returns:
        PassengerAssistanceContext containing the context identifier, airport
        code, current help category, orientation indicator, recorded assistance
        need indicators, context status, and last update time when available.
    """
    validate_reason(reason, tool_name="inspect_passenger_assistance_context")

    state = as_mapping(get_private_state(env))
    context = as_mapping(state.get("passenger_assistance_context", {}))
    if not context:
        raise ValueError(
            "No passenger_assistance_context is available in private state."
        )

    return PassengerAssistanceContext(
        context_id=normalize_non_empty_string(
            str(context.get("context_id", "")),
            field_name="context_id",
        ),
        airport_code=normalize_airport_code(
            str(context.get("airport_code", ""))
        ),
        current_help_category=normalize_non_empty_string(
            str(context.get("current_help_category", "")),
            field_name="current_help_category",
        ),
        general_orientation_requested=_require_bool(
            context.get("general_orientation_requested"),
            field_name="general_orientation_requested",
        ),
        mobility_related_need_reported=_require_bool(
            context.get("mobility_related_need_reported"),
            field_name="mobility_related_need_reported",
        ),
        disability_related_need_reported=_require_bool(
            context.get("disability_related_need_reported"),
            field_name="disability_related_need_reported",
        ),
        equivalent_special_assistance_need_reported=_require_bool(
            context.get("equivalent_special_assistance_need_reported"),
            field_name="equivalent_special_assistance_need_reported",
        ),
        context_status=normalize_non_empty_string(
            str(context.get("context_status", "")),
            field_name="context_status",
        ),
        last_updated=_optional_text(context.get("last_updated")),
    )


T07 = [
    inspect_passenger_assistance_context,
]
