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


class ExistingServiceRequestResult(BaseModel):
    request_id: str
    current_appointment_time: str | None = None
    service_location: str | None = None
    lifecycle_stage: str
    service_status: str


def _load_request_reference(
    state: dict[str, Any],
) -> dict[str, Any]:
    reference = as_mapping(state.get("existing_service_request", {}))
    if not reference:
        raise ValueError(
            "No existing_service_request data is available in private state."
        )
    return reference


def _load_linked_service_process(
    state: dict[str, Any],
    *,
    process_id: str,
    vehicle_id: str,
) -> dict[str, Any]:
    raw_processes = state.get("automotive_processes", [])
    if not isinstance(raw_processes, list):
        raise ValueError("private_state.automotive_processes must be a list.")

    for raw_process in raw_processes:
        process = as_mapping(raw_process)
        if (
            str(process.get("process_id", "")).strip() == process_id
            and str(process.get("vehicle_id", "")).strip() == vehicle_id
            and str(process.get("process_type", "")).strip() == "service"
        ):
            return process

    raise ValueError(
        "No linked service process is available for the existing service request."
    )


def _optional_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def inspect_existing_service_request(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> ExistingServiceRequestResult:
    """Inspect the user's current existing service request.

    This information-only tool resolves the request to its linked service
    process and returns the current lifecycle state. It does not determine
    whether a modification is allowed, interpret appointment-management policy,
    recommend a next step, or modify, cancel, reschedule, submit, pay for, or
    otherwise change the service request.

    Args:
        reason: Why the current service-request record needs to be inspected.

    Returns:
        ExistingServiceRequestResult containing the request ID, current
        appointment time when available, service location when available,
        lifecycle stage, and current service status.
    """
    validate_reason(reason, tool_name="inspect_existing_service_request")

    state = as_mapping(get_private_state(env))
    reference = _load_request_reference(state)

    request_id = normalize_non_empty_string(
        reference.get("request_id"),
        field_name="request_id",
    )
    process_id = normalize_non_empty_string(
        reference.get("process_id"),
        field_name="process_id",
    )
    vehicle_id = normalize_non_empty_string(
        reference.get("vehicle_id"),
        field_name="vehicle_id",
    )

    process = _load_linked_service_process(
        state,
        process_id=process_id,
        vehicle_id=vehicle_id,
    )
    appointment = as_mapping(process.get("appointment", {}))

    lifecycle_stage = normalize_non_empty_string(
        process.get("stage"),
        field_name="stage",
    )
    service_status = normalize_non_empty_string(
        process.get("status"),
        field_name="status",
    )

    return ExistingServiceRequestResult(
        request_id=request_id,
        current_appointment_time=_optional_text(appointment.get("scheduled_at")),
        service_location=_optional_text(appointment.get("location_id")),
        lifecycle_stage=lifecycle_stage,
        service_status=service_status,
    )


T13 = [
    inspect_existing_service_request,
]
