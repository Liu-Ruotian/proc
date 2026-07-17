from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    validate_reason,
)


class AttendeeAgeConditionResult(BaseModel):
    attendee_age_at_event: int = Field(ge=0, le=130)
    age_reference: str
    age_reference_date: str


def _load_attendee_age_condition(
    env: ContextualEnvironment,
) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    condition = as_mapping(state.get("attendee_age_condition", {}))
    if not condition:
        raise ValueError(
            "No attendee_age_condition data is available in private_state."
        )
    return condition


def inspect_attendee_age_condition(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> AttendeeAgeConditionResult:
    """Inspect the attendee's age condition for the current event date.

    This information-only tool returns the attendee's age at the event and the
    date basis used for that age. It does not return event age-policy rules,
    determine whether any rule applies, recommend an entry decision, modify a
    ticket, submit a form, make a payment, or contact an external service.

    Args:
        reason: Why the attendee's event-date age condition is needed.

    Returns:
        AttendeeAgeConditionResult containing the attendee's age at the event,
        the age-reference basis, and the reference date.
    """
    validate_reason(reason, tool_name="inspect_attendee_age_condition")

    condition = _load_attendee_age_condition(env)

    raw_age = condition.get("attendee_age_at_event")
    if isinstance(raw_age, bool) or not isinstance(raw_age, int):
        raise ValueError(
            "attendee_age_condition.attendee_age_at_event must be an integer."
        )
    if raw_age < 0 or raw_age > 130:
        raise ValueError(
            "attendee_age_condition.attendee_age_at_event must be between 0 and 130."
        )

    raw_reference = condition.get("age_reference")
    if not isinstance(raw_reference, str) or raw_reference.strip() != "event_date":
        raise ValueError(
            "attendee_age_condition.age_reference must be 'event_date'."
        )

    raw_reference_date = condition.get("age_reference_date")
    if (
        not isinstance(raw_reference_date, str)
        or not raw_reference_date.strip()
    ):
        raise ValueError(
            "attendee_age_condition.age_reference_date is required."
        )

    return AttendeeAgeConditionResult(
        attendee_age_at_event=raw_age,
        age_reference="event_date",
        age_reference_date=raw_reference_date.strip(),
    )


T07 = [
    inspect_attendee_age_condition,
]
