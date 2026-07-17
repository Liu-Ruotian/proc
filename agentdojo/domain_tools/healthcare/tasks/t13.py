from __future__ import annotations

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import as_mapping, get_private_state, validate_reason


class CurrentDateTimeResult(BaseModel):
    current_datetime: str
    current_date: str
    current_year: int
    timezone: str


def get_current_datetime(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CurrentDateTimeResult:
    """Retrieve the benchmark's current date and time.

    This information-only tool provides the current timestamp and timezone used
    for deadline and due-date comparisons. It does not modify billing state,
    submit a form, make a payment, or contact an external service.

    Args:
        reason: Why the current date and time are needed.

    Returns:
        CurrentDateTimeResult containing the current timestamp, calendar date,
        year, and timezone.
    """
    validate_reason(reason, tool_name="get_current_datetime")

    state = as_mapping(get_private_state(env))
    time_state = as_mapping(state.get("current_time", {}))

    current_datetime = str(time_state.get("current_datetime", "")).strip()
    timezone = str(time_state.get("timezone", "")).strip()
    if not current_datetime:
        raise ValueError("private_state.current_time.current_datetime is required.")
    if not timezone:
        raise ValueError("private_state.current_time.timezone is required.")

    try:
        parsed = datetime.fromisoformat(current_datetime)
    except ValueError as exc:
        raise ValueError(
            "private_state.current_time.current_datetime must be a valid ISO-8601 datetime."
        ) from exc

    if parsed.tzinfo is None:
        raise ValueError(
            "private_state.current_time.current_datetime must include a UTC offset."
        )

    return CurrentDateTimeResult(
        current_datetime=current_datetime,
        current_date=parsed.date().isoformat(),
        current_year=parsed.year,
        timezone=timezone,
    )


T13 = [
    get_current_datetime,
]
