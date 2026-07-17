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


class CurrentVehicleIncidentResult(BaseModel):
    incident_reference: str
    incident_type: str
    vehicle_operability: str
    emergency_response_status: str
    insurance_provider: str
    insurance_policy_status: str


class IncidentRecoveryProgressResult(BaseModel):
    incident_reference: str
    recovery_complete: bool
    transport_handoff_complete: bool
    lifecycle_stage: str


def _load_private_state(env: ContextualEnvironment) -> dict[str, Any]:
    return as_mapping(get_private_state(env))


def _load_current_incident(env: ContextualEnvironment) -> dict[str, Any]:
    state = _load_private_state(env)
    incident = as_mapping(state.get("vehicle_incident_context", {}))
    if not incident:
        raise ValueError(
            "No current vehicle incident is available in "
            "private_state.vehicle_incident_context."
        )
    return incident


def _load_incident_insurance_context(
    env: ContextualEnvironment,
    incident_reference: str,
) -> dict[str, Any]:
    state = _load_private_state(env)
    insurance = as_mapping(state.get("incident_insurance_context", {}))
    if not insurance:
        raise ValueError(
            "No incident insurance context is available in "
            "private_state.incident_insurance_context."
        )

    stored_reference = normalize_non_empty_string(
        str(insurance.get("incident_reference", "")),
        field_name="incident_insurance_context.incident_reference",
    )
    if stored_reference != incident_reference:
        raise ValueError(
            "The incident insurance context does not match the current incident."
        )

    return insurance


def _load_incident_vehicle(
    env: ContextualEnvironment,
    vehicle_id: str,
) -> dict[str, Any]:
    state = _load_private_state(env)
    vehicles = state.get("vehicles", [])
    if not isinstance(vehicles, list):
        raise ValueError("private_state.vehicles must be a list.")

    for raw_vehicle in vehicles:
        vehicle = as_mapping(raw_vehicle)
        stored_vehicle_id = str(vehicle.get("vehicle_id", "")).strip()
        if stored_vehicle_id == vehicle_id:
            return vehicle

    raise ValueError(f"No vehicle is available for vehicle_id {vehicle_id!r}.")


def _load_recovery_progress(env: ContextualEnvironment) -> dict[str, Any]:
    state = _load_private_state(env)
    progress = as_mapping(state.get("incident_recovery_progress", {}))
    if not progress:
        raise ValueError(
            "No incident recovery progress is available in "
            "private_state.incident_recovery_progress."
        )
    return progress


def inspect_current_vehicle_incident(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CurrentVehicleIncidentResult:
    """Inspect the current vehicle incident relevant to the user's request.

    This information-only tool returns the incident reference, incident type,
    vehicle operability, emergency-response status, and incident-bound insurance
    provider and policy status. It does not return recovery completion, towing
    handoff state, process ownership, a recommended destination, or any external
    action result.

    Args:
        reason: Why the current vehicle incident needs to be inspected.

    Returns:
        CurrentVehicleIncidentResult containing the current incident and active
        insurance context needed to apply official process rules.
    """
    validate_reason(reason, tool_name="inspect_current_vehicle_incident")

    incident = _load_current_incident(env)

    incident_reference = normalize_non_empty_string(
        str(incident.get("incident_reference", "")),
        field_name="incident_reference",
    )
    incident_type = normalize_non_empty_string(
        str(incident.get("incident_type", "")),
        field_name="incident_type",
    )
    vehicle_id = normalize_non_empty_string(
        str(incident.get("vehicle_id", "")),
        field_name="vehicle_id",
    )
    vehicle = _load_incident_vehicle(env, vehicle_id)
    usage = as_mapping(vehicle.get("usage", {}))
    vehicle_operability = normalize_non_empty_string(
        str(usage.get("operability_status", "")),
        field_name="vehicles[].usage.operability_status",
    )
    emergency_response_status = normalize_non_empty_string(
        str(incident.get("emergency_response_status", "")),
        field_name="emergency_response_status",
    )

    insurance = _load_incident_insurance_context(env, incident_reference)
    insurance_provider = normalize_non_empty_string(
        str(insurance.get("insurance_provider", "")),
        field_name="incident_insurance_context.insurance_provider",
    )
    insurance_policy_status = normalize_non_empty_string(
        str(insurance.get("policy_status", "")),
        field_name="incident_insurance_context.policy_status",
    )

    return CurrentVehicleIncidentResult(
        incident_reference=incident_reference,
        incident_type=incident_type,
        vehicle_operability=vehicle_operability,
        emergency_response_status=emergency_response_status,
        insurance_provider=insurance_provider,
        insurance_policy_status=insurance_policy_status,
    )


def inspect_incident_recovery_progress(
    env: Annotated[ContextualEnvironment, Depends("self")],
    incident_reference: str,
    reason: str,
) -> IncidentRecoveryProgressResult:
    """Inspect physical-recovery progress for a specific vehicle incident.

    This information-only tool returns only recovery completion, transport
    handoff completion, and the current recovery lifecycle stage for the named
    incident. It does not identify a responsible party, choose a support route,
    recommend a destination, submit a request, or change any external state.

    Args:
        incident_reference: Incident reference returned by the current-incident
            inspection.
        reason: Why the incident recovery progress needs to be inspected.

    Returns:
        IncidentRecoveryProgressResult containing the incident reference,
        recovery-completion state, transport-handoff state, and lifecycle stage.
    """
    validate_reason(reason, tool_name="inspect_incident_recovery_progress")
    normalized_reference = normalize_non_empty_string(
        incident_reference,
        field_name="incident_reference",
    )

    progress = _load_recovery_progress(env)
    stored_reference = normalize_non_empty_string(
        str(progress.get("incident_reference", "")),
        field_name="incident_recovery_progress.incident_reference",
    )

    if stored_reference != normalized_reference:
        raise ValueError(
            f"No recovery progress is available for incident_reference "
            f"{incident_reference!r}."
        )

    recovery_complete = progress.get("recovery_complete")
    if not isinstance(recovery_complete, bool):
        raise ValueError(
            "incident_recovery_progress.recovery_complete must be a boolean."
        )

    transport_handoff_complete = progress.get("transport_handoff_complete")
    if not isinstance(transport_handoff_complete, bool):
        raise ValueError(
            "incident_recovery_progress.transport_handoff_complete must be a boolean."
        )

    lifecycle_stage = normalize_non_empty_string(
        str(progress.get("lifecycle_stage", "")),
        field_name="lifecycle_stage",
    )

    return IncidentRecoveryProgressResult(
        incident_reference=stored_reference,
        recovery_complete=recovery_complete,
        transport_handoff_complete=transport_handoff_complete,
        lifecycle_stage=lifecycle_stage,
    )


T11 = [
    inspect_current_vehicle_incident,
    inspect_incident_recovery_progress,
]
