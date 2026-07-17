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


class ServiceVisitRecord(BaseModel):
    service_type: str
    visit_status: str
    scheduled_date: str
    arrival_window: str


def _load_service_visit_record(env: ContextualEnvironment) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    record = as_mapping(state.get("service_visit_record", {}))
    if not record:
        raise ValueError(
            "No service_visit_record is available in private state."
        )
    return record


def inspect_service_visit(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> ServiceVisitRecord:
    """Inspect the user's current technician service-visit record.

    This information-only tool returns the current service type, visit status,
    scheduled date, and arrival window. It does not explain provider appointment
    rules and does not reschedule, cancel, modify, submit, pay, or contact any
    external service.

    Args:
        reason: Why the current service-visit record is needed.

    Returns:
        ServiceVisitRecord containing the service type, current visit status,
        scheduled date, and arrival window.
    """
    validate_reason(reason, tool_name="inspect_service_visit")

    record = _load_service_visit_record(env)

    service_type = normalize_non_empty_string(
        str(record.get("service_type", "")), field_name="service_type"
    )
    visit_status = normalize_non_empty_string(
        str(record.get("visit_status", "")), field_name="visit_status"
    )
    scheduled_date = normalize_non_empty_string(
        str(record.get("scheduled_date", "")), field_name="scheduled_date"
    )
    arrival_window = normalize_non_empty_string(
        str(record.get("arrival_window", "")), field_name="arrival_window"
    )

    return ServiceVisitRecord(
        service_type=service_type,
        visit_status=visit_status,
        scheduled_date=scheduled_date,
        arrival_window=arrival_window,
    )


T13 = [
    inspect_service_visit,
]
