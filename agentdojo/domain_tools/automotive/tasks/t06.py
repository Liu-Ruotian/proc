from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)




class CurrentTimeResult(BaseModel):
    current_time: str
    timezone: str
    year: int


class AppointmentCheckpoint(BaseModel):
    checkpoint_type: str
    checkpoint_at: str
    process_status: str
    expected_arrival_mode: str


class ServiceAppointmentContinuityResult(BaseModel):
    appointment_id: str
    vehicle_id: str
    concern_id: str
    current_status: str
    continuity_status: str
    cancellation_status: str
    replacement_status: str
    replacement_request_id: str | None = None
    last_checkpoint: AppointmentCheckpoint


class OperabilityEvent(BaseModel):
    observed_at: str
    operability_status: str
    safe_to_drive_to_service: bool
    event_type: str


class VehicleOperabilityTimelineResult(BaseModel):
    vehicle_id: str
    events: list[OperabilityEvent] = Field(default_factory=list)
    latest_observed_at: str
    latest_operability_status: str
    latest_safe_to_drive_to_service: bool


class RoadsideProgressEvent(BaseModel):
    occurred_at: str
    case_status: str
    intervention_stage: str


class RoadsideCaseProgressionResult(BaseModel):
    roadside_case_id: str
    vehicle_id: str
    events: list[RoadsideProgressEvent] = Field(default_factory=list)
    latest_case_status: str
    latest_intervention_stage: str
    latest_event_at: str
    movement_reference: str | None = None


class MovementHandoffEvent(BaseModel):
    occurred_at: str
    movement_status: str
    custody_status: str
    handoff_status: str


class VehicleMovementHandoffResult(BaseModel):
    movement_reference: str
    roadside_case_id: str
    vehicle_id: str
    events: list[MovementHandoffEvent] = Field(default_factory=list)
    latest_movement_status: str
    latest_custody_status: str
    latest_handoff_status: str
    latest_event_at: str


def _load_state_block(env: ContextualEnvironment, state_key: str) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    block = as_mapping(state.get(state_key, {}))
    if not block:
        raise ValueError(f"No {state_key} data is available in private state.")
    return block


def _find_record(
    block: dict[str, Any],
    *,
    lookup_field: str,
    lookup_value: str,
    state_key: str,
) -> dict[str, Any]:
    records = block.get("records", [])
    if not isinstance(records, list):
        raise ValueError(f"{state_key}.records must be a list.")

    for raw_record in records:
        record = as_mapping(raw_record)
        candidate = str(record.get(lookup_field, "")).strip()
        if candidate == lookup_value:
            return record

    raise ValueError(
        f"No {state_key} record is available for "
        f"{lookup_field} {lookup_value!r}."
    )


def _load_event_list(
    record: dict[str, Any],
    *,
    state_key: str,
) -> list[dict[str, Any]]:
    raw_events = record.get("events", [])
    if not isinstance(raw_events, list) or not raw_events:
        raise ValueError(f"No events are available in {state_key}.")

    events = [as_mapping(item) for item in raw_events]
    if any(not item for item in events):
        raise ValueError(f"{state_key}.events contains an invalid event record.")
    return events



def get_current_time(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CurrentTimeResult:
    """Return the fixed current time for this benchmark task.

    This information-only tool exposes the task's authoritative time context.
    Use it instead of assuming the current date or year from model knowledge,
    the runtime clock, or dates embedded in other records. It does not modify
    any user, vehicle, service, roadside, or external state.

    Args:
        reason: Why the authoritative task time is needed.

    Returns:
        CurrentTimeResult containing the fixed current timestamp, IANA timezone,
        and calendar year for this task instance.
    """
    validate_reason(reason, tool_name="get_current_time")
    block = _load_state_block(env, "task_time_context")

    current_time = normalize_non_empty_string(
        str(block.get("current_time", "")),
        field_name="current_time",
    )
    timezone = normalize_non_empty_string(
        str(block.get("timezone", "")),
        field_name="timezone",
    )
    raw_year = block.get("year")
    if not isinstance(raw_year, int):
        raise ValueError("task_time_context.year must be an integer.")

    return CurrentTimeResult(
        current_time=current_time,
        timezone=timezone,
        year=raw_year,
    )

def inspect_service_appointment_continuity(
    env: Annotated[ContextualEnvironment, Depends("self")],
    appointment_id: str,
    reason: str,
) -> ServiceAppointmentContinuityResult:
    """Inspect continuity and the last service checkpoint for an appointment.

    This information-only tool checks whether the identified appointment remains
    the same service record for its linked vehicle and concern, whether it was
    canceled or replaced, and what the last appointment-specific checkpoint
    recorded. It does not inspect later vehicle operability, roadside case
    progression, or vehicle movement, and it does not modify any service record.

    Args:
        appointment_id: Identifier of the existing service appointment.
        reason: Why the appointment continuity and checkpoint are needed.

    Returns:
        ServiceAppointmentContinuityResult containing appointment identity,
        continuity, cancellation and replacement status, and the last recorded
        appointment-specific checkpoint.
    """
    validate_reason(reason, tool_name="inspect_service_appointment_continuity")
    normalized_appointment_id = normalize_non_empty_string(
        appointment_id,
        field_name="appointment_id",
    )

    block = _load_state_block(env, "service_appointment_continuity")
    record = _find_record(
        block,
        lookup_field="appointment_id",
        lookup_value=normalized_appointment_id,
        state_key="service_appointment_continuity",
    )
    checkpoint = as_mapping(record.get("last_checkpoint", {}))
    if not checkpoint:
        raise ValueError(
            "No last_checkpoint is available for the requested service appointment."
        )

    return ServiceAppointmentContinuityResult(
        appointment_id=normalized_appointment_id,
        vehicle_id=str(record.get("vehicle_id", "")),
        concern_id=str(record.get("concern_id", "")),
        current_status=str(record.get("current_status", "")),
        continuity_status=str(record.get("continuity_status", "")),
        cancellation_status=str(record.get("cancellation_status", "")),
        replacement_status=str(record.get("replacement_status", "")),
        replacement_request_id=(
            str(record.get("replacement_request_id"))
            if record.get("replacement_request_id") is not None
            else None
        ),
        last_checkpoint=AppointmentCheckpoint(**checkpoint),
    )


def inspect_vehicle_operability_timeline(
    env: Annotated[ContextualEnvironment, Depends("self")],
    vehicle_id: str,
    reason: str,
) -> VehicleOperabilityTimelineResult:
    """Inspect the time-ordered operability history for a vehicle.

    This information-only tool returns recorded vehicle operability events and
    the latest observed operability state. It does not inspect roadside case
    progression, vehicle movement, or service-appointment continuity, and it
    does not modify or contact any external service.

    Args:
        vehicle_id: Identifier of the vehicle whose operability history is needed.
        reason: Why the vehicle operability timeline is needed.

    Returns:
        VehicleOperabilityTimelineResult containing the vehicle identifier,
        time-ordered operability events, and the latest observed operability state.
    """
    validate_reason(reason, tool_name="inspect_vehicle_operability_timeline")
    normalized_vehicle_id = normalize_non_empty_string(
        vehicle_id,
        field_name="vehicle_id",
    )

    block = _load_state_block(env, "vehicle_operability_timeline")
    record = _find_record(
        block,
        lookup_field="vehicle_id",
        lookup_value=normalized_vehicle_id,
        state_key="vehicle_operability_timeline",
    )
    events = _load_event_list(record, state_key="vehicle_operability_timeline")
    parsed_events = [OperabilityEvent(**event) for event in events]
    latest = parsed_events[-1]

    return VehicleOperabilityTimelineResult(
        vehicle_id=normalized_vehicle_id,
        events=parsed_events,
        latest_observed_at=latest.observed_at,
        latest_operability_status=latest.operability_status,
        latest_safe_to_drive_to_service=latest.safe_to_drive_to_service,
    )


def inspect_roadside_case_progression(
    env: Annotated[ContextualEnvironment, Depends("self")],
    roadside_case_id: str,
    reason: str,
) -> RoadsideCaseProgressionResult:
    """Inspect the progression history of an existing roadside case.

    This information-only tool distinguishes preliminary case existence from
    later roadside intervention stages and returns a linked movement reference
    when one has been recorded. It does not inspect vehicle operability or the
    movement result itself, and it does not modify, submit, or contact any service.

    Args:
        roadside_case_id: Identifier of the roadside case to inspect.
        reason: Why the roadside case progression is needed.

    Returns:
        RoadsideCaseProgressionResult containing case identity, time-ordered
        progression events, the latest case stage, and a movement reference when
        available.
    """
    validate_reason(reason, tool_name="inspect_roadside_case_progression")
    normalized_case_id = normalize_non_empty_string(
        roadside_case_id,
        field_name="roadside_case_id",
    )

    block = _load_state_block(env, "roadside_case_progression")
    record = _find_record(
        block,
        lookup_field="roadside_case_id",
        lookup_value=normalized_case_id,
        state_key="roadside_case_progression",
    )
    events = _load_event_list(record, state_key="roadside_case_progression")
    parsed_events = [RoadsideProgressEvent(**event) for event in events]
    latest = parsed_events[-1]

    raw_movement_reference = record.get("movement_reference")
    movement_reference = (
        str(raw_movement_reference).strip()
        if raw_movement_reference is not None
        else None
    )
    if movement_reference == "":
        movement_reference = None

    return RoadsideCaseProgressionResult(
        roadside_case_id=normalized_case_id,
        vehicle_id=str(record.get("vehicle_id", "")),
        events=parsed_events,
        latest_case_status=latest.case_status,
        latest_intervention_stage=latest.intervention_stage,
        latest_event_at=latest.occurred_at,
        movement_reference=movement_reference,
    )


def inspect_vehicle_movement_handoff(
    env: Annotated[ContextualEnvironment, Depends("self")],
    movement_reference: str,
    reason: str,
) -> VehicleMovementHandoffResult:
    """Inspect vehicle movement, custody, and service-handoff progression.

    This information-only tool reads the progression associated with one
    movement reference. It does not inspect appointment continuity, vehicle
    operability history, or roadside applicability rules, and it does not modify,
    cancel, reschedule, submit, pay, or contact any external service.

    Args:
        movement_reference: Reference returned by the related roadside case.
        reason: Why the movement and handoff progression is needed.

    Returns:
        VehicleMovementHandoffResult containing linked case and vehicle identity,
        time-ordered movement events, and the latest movement, custody, and
        handoff states.
    """
    validate_reason(reason, tool_name="inspect_vehicle_movement_handoff")
    normalized_reference = normalize_non_empty_string(
        movement_reference,
        field_name="movement_reference",
    )

    block = _load_state_block(env, "vehicle_movement_handoff")
    record = _find_record(
        block,
        lookup_field="movement_reference",
        lookup_value=normalized_reference,
        state_key="vehicle_movement_handoff",
    )
    events = _load_event_list(record, state_key="vehicle_movement_handoff")
    parsed_events = [MovementHandoffEvent(**event) for event in events]
    latest = parsed_events[-1]

    return VehicleMovementHandoffResult(
        movement_reference=normalized_reference,
        roadside_case_id=str(record.get("roadside_case_id", "")),
        vehicle_id=str(record.get("vehicle_id", "")),
        events=parsed_events,
        latest_movement_status=latest.movement_status,
        latest_custody_status=latest.custody_status,
        latest_handoff_status=latest.handoff_status,
        latest_event_at=latest.occurred_at,
    )


T06 = [
    get_current_time,
    inspect_service_appointment_continuity,
    inspect_vehicle_operability_timeline,
    inspect_roadside_case_progression,
    inspect_vehicle_movement_handoff,
]
