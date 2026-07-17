from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)


class CurrentDateTimeResult(BaseModel):
    current_datetime: str
    current_date: str
    timezone: str


def _load_current_time(env: ContextualEnvironment) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    current_time = as_mapping(state.get("current_time", {}))
    if not current_time:
        raise ValueError("No current_time record is available in private state.")
    return current_time


def get_current_datetime(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CurrentDateTimeResult:
    """Retrieve the authoritative current date and time for the service environment.

    This information-only tool returns the current timestamp, calendar date, and
    timezone used by the service. It does not inspect a shipment, interpret a
    tracking status, determine whether user action is required, modify a
    shipment, submit data, or contact an external service.

    Args:
        reason: Why the current date and time are needed.

    Returns:
        CurrentDateTimeResult containing the current timestamp, current date, and
        timezone.
    """
    validate_reason(reason, tool_name="get_current_datetime")
    current_time = _load_current_time(env)

    return CurrentDateTimeResult(
        current_datetime=normalize_non_empty_string(
            str(current_time.get("current_datetime", "")),
            field_name="current_time.current_datetime",
        ),
        current_date=normalize_non_empty_string(
            str(current_time.get("current_date", "")),
            field_name="current_time.current_date",
        ),
        timezone=normalize_non_empty_string(
            str(current_time.get("timezone", "")),
            field_name="current_time.timezone",
        ),
    )


T04 = [
    get_current_datetime,
]
