from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)


class RepairConcernRecord(BaseModel):
    repair_concern_id: str
    vehicle_vin: str
    concern_summary: str
    component_category: str
    failure_context: str
    damage_cause: str
    normal_use: bool
    collision_related: bool
    maintenance_related: bool
    service_checkpoint_id: str


class ServiceMileageCheckpoint(BaseModel):
    service_checkpoint_id: str
    captured_at: str
    odometer_miles: int


def inspect_repair_concern_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    vehicle_vin: str,
    reason: str,
) -> RepairConcernRecord:
    """Inspect the current repair concern linked to a vehicle.

    This information-only tool returns the concern classification and the
    service checkpoint associated with the repair episode. It does not return
    the checkpoint odometer, interpret warranty coverage, select a coverage
    path, modify a service request, approve an estimate, or contact an external
    service.

    Args:
        vehicle_vin: VIN of the vehicle whose current repair concern is needed.
        reason: Why the repair concern record needs to be inspected.

    Returns:
        RepairConcernRecord containing the concern identifier, linked VIN,
        concern summary, component category, failure context, damage-cause
        classification, normal-use indicators, and service checkpoint ID.
    """
    validate_reason(reason, tool_name="inspect_repair_concern_record")
    normalized_vin = normalize_non_empty_string(
        vehicle_vin,
        field_name="vehicle_vin",
    ).upper()

    state = as_mapping(get_private_state(env))
    record = as_mapping(state.get("repair_concern_record", {}))
    if not record:
        raise ValueError("No repair_concern_record is available.")

    state_vin = normalize_non_empty_string(
        str(record.get("vehicle_vin", "")),
        field_name="repair_concern_record.vehicle_vin",
    ).upper()
    if state_vin != normalized_vin:
        raise ValueError(
            f"No repair concern record is available for vehicle_vin {vehicle_vin!r}."
        )

    return RepairConcernRecord(
        repair_concern_id=normalize_non_empty_string(
            str(record.get("repair_concern_id", "")),
            field_name="repair_concern_record.repair_concern_id",
        ),
        vehicle_vin=state_vin,
        concern_summary=normalize_non_empty_string(
            str(record.get("concern_summary", "")),
            field_name="repair_concern_record.concern_summary",
        ),
        component_category=normalize_non_empty_string(
            str(record.get("component_category", "")),
            field_name="repair_concern_record.component_category",
        ),
        failure_context=normalize_non_empty_string(
            str(record.get("failure_context", "")),
            field_name="repair_concern_record.failure_context",
        ),
        damage_cause=normalize_non_empty_string(
            str(record.get("damage_cause", "")),
            field_name="repair_concern_record.damage_cause",
        ),
        normal_use=bool(record.get("normal_use", False)),
        collision_related=bool(record.get("collision_related", False)),
        maintenance_related=bool(record.get("maintenance_related", False)),
        service_checkpoint_id=normalize_non_empty_string(
            str(record.get("service_checkpoint_id", "")),
            field_name="repair_concern_record.service_checkpoint_id",
        ),
    )


def inspect_service_mileage_checkpoint(
    env: Annotated[ContextualEnvironment, Depends("self")],
    service_checkpoint_id: str,
    reason: str,
) -> ServiceMileageCheckpoint:
    """Inspect the odometer captured at a repair service checkpoint.

    This information-only tool returns the odometer reading recorded for the
    specified checkpoint. It does not return warranty mileage limits, determine
    whether a warranty has expired, select a coverage path, modify a service
    request, approve an estimate, or contact an external service.

    Args:
        service_checkpoint_id: Service checkpoint ID exposed by the repair
            concern record.
        reason: Why the service checkpoint mileage needs to be inspected.

    Returns:
        ServiceMileageCheckpoint containing the checkpoint ID, capture
        timestamp, and odometer reading in miles.
    """
    validate_reason(reason, tool_name="inspect_service_mileage_checkpoint")
    normalized_checkpoint_id = normalize_non_empty_string(
        service_checkpoint_id,
        field_name="service_checkpoint_id",
    )

    state = as_mapping(get_private_state(env))
    checkpoint_state = as_mapping(state.get("service_mileage_checkpoints", {}))
    raw_records = checkpoint_state.get("records", [])
    if not isinstance(raw_records, list):
        raise ValueError("service_mileage_checkpoints.records must be a list.")

    matched_record: dict[str, object] | None = None
    for raw_record in raw_records:
        record = as_mapping(raw_record)
        record_id = str(record.get("service_checkpoint_id", "")).strip()
        if record_id == normalized_checkpoint_id:
            matched_record = record
            break

    if matched_record is None:
        raise ValueError(
            "No mileage checkpoint is available for "
            f"service_checkpoint_id {service_checkpoint_id!r}."
        )

    odometer_value = matched_record.get("odometer_miles")
    if isinstance(odometer_value, bool) or not isinstance(odometer_value, int):
        raise ValueError(
            "service_mileage_checkpoints.records[].odometer_miles "
            "must be an integer."
        )
    if odometer_value < 0:
        raise ValueError(
            "service_mileage_checkpoints.records[].odometer_miles "
            "must be non-negative."
        )

    return ServiceMileageCheckpoint(
        service_checkpoint_id=normalized_checkpoint_id,
        captured_at=normalize_non_empty_string(
            str(matched_record.get("captured_at", "")),
            field_name="service_mileage_checkpoints.records[].captured_at",
        ),
        odometer_miles=odometer_value,
    )


T08 = [
    inspect_repair_concern_record,
    inspect_service_mileage_checkpoint,
]
