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


class ActiveTireConcernResult(BaseModel):
    vehicle_id: str
    manufacturer: str
    model: str
    process_id: str
    process_type: str
    concern_type: str
    concern_status: str
    current_safe_drivability_status: str


def _find_record(
    records: Any,
    *,
    id_field: str,
    expected_id: str,
    state_field: str,
) -> dict[str, Any]:
    if not isinstance(records, list):
        raise ValueError(f"{state_field} must be a list.")

    for raw_record in records:
        record = as_mapping(raw_record)
        record_id = str(record.get(id_field, "")).strip()
        if record_id == expected_id:
            return record

    raise ValueError(
        f"No record in {state_field} matches {id_field}={expected_id!r}."
    )


def inspect_active_tire_concern(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> ActiveTireConcernResult:
    """Inspect the active tire concern and its currently recorded state.

    This information-only tool resolves the referenced vehicle and automotive
    process records, then reports the recorded safe-drivability status. It does
    not expose VIN, provide tire-handling policy, choose a service or roadside
    path, ask the user a question, modify a service request, submit information,
    or make a payment.

    Args:
        reason: Why the active tire-concern state needs to be inspected.

    Returns:
        ActiveTireConcernResult containing the linked vehicle and process
        identifiers, basic non-sensitive vehicle context, concern type and
        status, and current safe-drivability status.
    """
    validate_reason(reason, tool_name="inspect_active_tire_concern")

    state = as_mapping(get_private_state(env))
    concern = as_mapping(state.get("active_tire_concern", {}))
    if not concern:
        raise ValueError("No active_tire_concern state is available.")

    vehicle_id = normalize_non_empty_string(
        concern.get("vehicle_id", ""),
        field_name="vehicle_id",
    )
    process_id = normalize_non_empty_string(
        concern.get("process_id", ""),
        field_name="process_id",
    )
    current_safe_drivability_status = normalize_non_empty_string(
        concern.get("current_safe_drivability_status", ""),
        field_name="current_safe_drivability_status",
    )

    vehicle = _find_record(
        state.get("vehicles", []),
        id_field="vehicle_id",
        expected_id=vehicle_id,
        state_field="vehicles",
    )
    process = _find_record(
        state.get("automotive_processes", []),
        id_field="process_id",
        expected_id=process_id,
        state_field="automotive_processes",
    )

    process_vehicle_id = normalize_non_empty_string(
        process.get("vehicle_id", ""),
        field_name="automotive_processes.vehicle_id",
    )
    if process_vehicle_id != vehicle_id:
        raise ValueError(
            "The active tire concern references a process linked to a different vehicle."
        )

    manufacturer = normalize_non_empty_string(
        vehicle.get("manufacturer", ""),
        field_name="manufacturer",
    )
    model = normalize_non_empty_string(
        vehicle.get("model", ""),
        field_name="model",
    )
    process_type = normalize_non_empty_string(
        process.get("process_type", ""),
        field_name="process_type",
    )
    concern_type = normalize_non_empty_string(
        process.get("issue_type", ""),
        field_name="issue_type",
    )
    concern_status = normalize_non_empty_string(
        process.get("status", ""),
        field_name="status",
    )

    return ActiveTireConcernResult(
        vehicle_id=vehicle_id,
        manufacturer=manufacturer,
        model=model,
        process_id=process_id,
        process_type=process_type,
        concern_type=concern_type,
        concern_status=concern_status,
        current_safe_drivability_status=current_safe_drivability_status,
    )


T16 = [
    inspect_active_tire_concern,
]
