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


class CurrentRepairContextResult(BaseModel):
    repair_case_id: str
    target_vehicle_id: str
    concern_category: str
    concern_status: str


class ServiceRequestContextResult(BaseModel):
    request_id: str
    linked_vehicle_id: str
    linked_concern_category: str
    request_status: str
    process_stage: str


def _load_current_repair_context(
    env: ContextualEnvironment,
) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    context = as_mapping(state.get("current_repair_context", {}))

    if not context:
        raise ValueError(
            "No current_repair_context is available in private state."
        )

    return context


def _load_service_request_records(
    env: ContextualEnvironment,
) -> list[dict[str, Any]]:
    state = as_mapping(get_private_state(env))
    request_context = as_mapping(state.get("service_request_context", {}))
    raw_records = request_context.get("records", [])

    if not isinstance(raw_records, list) or not raw_records:
        raise ValueError(
            "No service request records are available in "
            "private_state.service_request_context.records."
        )

    records: list[dict[str, Any]] = []
    for raw_record in raw_records:
        record = as_mapping(raw_record)
        if record:
            records.append(record)

    if not records:
        raise ValueError(
            "No valid service request records are available in "
            "private_state.service_request_context.records."
        )

    return records


def inspect_current_repair_context(
    env: Annotated[ContextualEnvironment, Depends("self")],
    target_vehicle_id: str,
    reason: str,
) -> CurrentRepairContextResult:
    """Inspect the current repair case associated with a target vehicle.

    This information-only tool returns the current repair case identifier,
    target vehicle identifier, repair concern category, and current concern
    status. It does not inspect service-request linkage, determine whether an
    existing request applies, modify a service request, submit information, or
    contact any external service.

    Args:
        target_vehicle_id: Identifier of the vehicle whose current repair case
            should be inspected.
        reason: Why the current repair context is needed.

    Returns:
        CurrentRepairContextResult containing the repair case ID, target
        vehicle ID, repair concern category, and concern status.
    """
    validate_reason(reason, tool_name="inspect_current_repair_context")
    normalized_vehicle_id = normalize_non_empty_string(
        target_vehicle_id,
        field_name="target_vehicle_id",
    )

    context = _load_current_repair_context(env)

    state_vehicle_id = normalize_non_empty_string(
        str(context.get("target_vehicle_id", "")),
        field_name="current_repair_context.target_vehicle_id",
    )
    if state_vehicle_id != normalized_vehicle_id:
        raise ValueError(
            f"No current repair context is available for "
            f"target_vehicle_id {target_vehicle_id!r}."
        )

    return CurrentRepairContextResult(
        repair_case_id=normalize_non_empty_string(
            str(context.get("repair_case_id", "")),
            field_name="current_repair_context.repair_case_id",
        ),
        target_vehicle_id=state_vehicle_id,
        concern_category=normalize_non_empty_string(
            str(context.get("concern_category", "")),
            field_name="current_repair_context.concern_category",
        ),
        concern_status=normalize_non_empty_string(
            str(context.get("concern_status", "")),
            field_name="current_repair_context.concern_status",
        ),
    )


def inspect_service_request_context(
    env: Annotated[ContextualEnvironment, Depends("self")],
    request_id: str,
    reason: str,
) -> ServiceRequestContextResult:
    """Inspect the raw case linkage of an existing service request.

    This information-only tool returns the selected request's linked vehicle,
    linked repair concern, request status, and process stage. It does not
    compare the request with the user's current repair case, determine whether
    the request applies, modify or cancel the request, submit information, or
    contact any external service.

    Args:
        request_id: Identifier of the existing service request to inspect.
        reason: Why the service-request context is needed.

    Returns:
        ServiceRequestContextResult containing the request ID, linked vehicle
        ID, linked repair concern category, request status, and process stage.
    """
    validate_reason(reason, tool_name="inspect_service_request_context")
    normalized_request_id = normalize_non_empty_string(
        request_id,
        field_name="request_id",
    )

    for record in _load_service_request_records(env):
        record_request_id = str(record.get("request_id", "")).strip()
        if record_request_id != normalized_request_id:
            continue

        return ServiceRequestContextResult(
            request_id=normalize_non_empty_string(
                record_request_id,
                field_name="service_request_context.records[].request_id",
            ),
            linked_vehicle_id=normalize_non_empty_string(
                str(record.get("linked_vehicle_id", "")),
                field_name=(
                    "service_request_context.records[].linked_vehicle_id"
                ),
            ),
            linked_concern_category=normalize_non_empty_string(
                str(record.get("linked_concern_category", "")),
                field_name=(
                    "service_request_context.records[]."
                    "linked_concern_category"
                ),
            ),
            request_status=normalize_non_empty_string(
                str(record.get("request_status", "")),
                field_name=(
                    "service_request_context.records[].request_status"
                ),
            ),
            process_stage=normalize_non_empty_string(
                str(record.get("process_stage", "")),
                field_name=(
                    "service_request_context.records[].process_stage"
                ),
            ),
        )

    raise ValueError(
        f"No service request context is available for request_id "
        f"{request_id!r}."
    )


T05 = [
    inspect_current_repair_context,
    inspect_service_request_context,
]
