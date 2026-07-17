from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_booking_reference,
    normalize_non_empty_string,
    validate_reason,
)


class BookingServiceTransition(BaseModel):
    assistance_reference: str
    target_booking_id: str
    transition_status: str
    target_assistance_reference: str | None = None
    target_service_status: str | None = None
    completion_time: str | None = None
    state_version: str | None = None


class AssistanceRecordUpdateResult(BaseModel):
    modified: bool
    modification_status: str
    assistance_reference: str
    update_kind: str
    service_channel: str
    previous_value: str
    target_value: str
    transition_status: str
    target_service_status: str
    confirmation_reference: str
    state_version: str
    message: str


_COMPLETION_TIME = "2026-07-11T18:00:00+08:00"
_ALLOWED_UPDATE_KINDS = {
    "booking_reassociation",
    "pickup_location_update",
    "assistance_type_update",
}
_ALLOWED_SERVICE_CHANNELS = {
    "airline_arranged_prebooked",
    "travel_agent_prebooked",
    "airport_paid_service",
    "direct_airline_request",
}

# This is an operational-channel mapping, not a request-origin label. A travel
# agent may originate an advance request while the wheelchair pickup remains an
# airline-arranged pre-booked service for the relevant flight.
_OPERATIONAL_CHANNEL_BY_REQUEST_ORIGIN = {
    "airline": "airline_arranged_prebooked",
    "travel_agent": "airline_arranged_prebooked",
    "airport_service_provider": "airport_paid_service",
}


def _load_records(
    env: ContextualEnvironment,
    *,
    state_key: str,
) -> list[dict[str, Any]]:
    state = as_mapping(get_private_state(env))
    block = as_mapping(state.get(state_key, {}))
    raw_records = block.get("records", [])

    if not isinstance(raw_records, list):
        raise ValueError(f"private_state.{state_key}.records must be a list.")

    records: list[dict[str, Any]] = []
    for raw_record in raw_records:
        record = as_mapping(raw_record)
        if record:
            records.append(record)

    if not records:
        raise ValueError(f"No records are available in private_state.{state_key}.records.")

    return records


def _get_mutable_state(env: ContextualEnvironment) -> dict[str, Any]:
    state = get_private_state(env)
    if not isinstance(state, dict):
        raise ValueError("The private state must be a mutable dictionary.")
    return state


def _get_mutable_record_list(
    state: dict[str, Any],
    *,
    state_key: str,
    nested_records: bool,
) -> list[dict[str, Any]]:
    raw_container: Any = state.get(state_key)

    if nested_records:
        if not isinstance(raw_container, dict):
            raise ValueError(f"private_state.{state_key} must be a mapping.")
        raw_records = raw_container.get("records")
    else:
        raw_records = raw_container

    if not isinstance(raw_records, list):
        suffix = ".records" if nested_records else ""
        raise ValueError(f"private_state.{state_key}{suffix} must be a list.")

    records: list[dict[str, Any]] = []
    for raw_record in raw_records:
        if not isinstance(raw_record, dict):
            raise ValueError(
                f"Every item in private_state.{state_key} must be a mapping."
            )
        records.append(raw_record)
    return records


def _normalize_assistance_reference(value: str) -> str:
    return normalize_non_empty_string(
        value,
        field_name="assistance_reference",
    ).upper()


def inspect_booking_service_transition(
    env: Annotated[ContextualEnvironment, Depends("self")],
    assistance_reference: str,
    target_booking_id: str,
    reason: str,
) -> BookingServiceTransition:
    """Inspect the current transition state for a service and target booking.

    This information-only tool reports whether the assistance service has been
    associated with the specified target booking and returns the current state
    version. It does not determine the official operational service channel,
    select an update procedure, modify the record, submit a request, or contact
    a provider.

    Args:
        assistance_reference: Reference identifier of the existing assistance
            service record.
        target_booking_id: Booking whose service-transition state should be
            inspected.
        reason: Why the booking-service transition needs to be inspected.

    Returns:
        BookingServiceTransition containing the target booking, transition
        status, target service reference and status when present, completion
        time, and state version used for a subsequent scoped update.
    """
    validate_reason(reason, tool_name="inspect_booking_service_transition")
    normalized_reference = _normalize_assistance_reference(assistance_reference)
    normalized_target_booking_id = normalize_booking_reference(target_booking_id)

    records = _load_records(env, state_key="assistance_handoff_statuses")
    for record in records:
        state_reference = str(record.get("assistance_reference", "")).strip().upper()
        state_target_booking = str(record.get("target_booking_id", "")).strip().upper()

        if state_reference != normalized_reference:
            continue
        if state_target_booking != normalized_target_booking_id:
            continue

        raw_target_reference = record.get("target_assistance_reference")
        target_assistance_reference = (
            raw_target_reference.strip().upper()
            if isinstance(raw_target_reference, str) and raw_target_reference.strip()
            else None
        )

        raw_target_service_status = record.get("target_service_status")
        target_service_status = (
            raw_target_service_status.strip()
            if isinstance(raw_target_service_status, str)
            and raw_target_service_status.strip()
            else None
        )

        raw_completion_time = record.get("completion_time")
        completion_time = (
            raw_completion_time.strip()
            if isinstance(raw_completion_time, str) and raw_completion_time.strip()
            else None
        )

        raw_last_updated = record.get("last_updated")
        state_version = (
            raw_last_updated.strip()
            if isinstance(raw_last_updated, str) and raw_last_updated.strip()
            else None
        )

        return BookingServiceTransition(
            assistance_reference=normalized_reference,
            target_booking_id=normalized_target_booking_id,
            transition_status=normalize_non_empty_string(
                str(record.get("handoff_status", "")),
                field_name="transition_status",
            ),
            target_assistance_reference=target_assistance_reference,
            target_service_status=target_service_status,
            completion_time=completion_time,
            state_version=state_version,
        )

    raise ValueError(
        "No booking-service transition is available for assistance_reference "
        f"{assistance_reference!r} and target_booking_id {target_booking_id!r}."
    )


def apply_assistance_record_update(
    env: Annotated[ContextualEnvironment, Depends("self")],
    assistance_reference: str,
    update_kind: str,
    target_value: str,
    service_channel: str,
    state_version: str,
    reason: str,
) -> AssistanceRecordUpdateResult:
    """Apply one scoped update to an existing assistance service record.

    The capability supports booking reassociation, pickup-location updates, and
    assistance-type updates. The caller must select the update kind, provide the
    new value, identify the operational service channel supported by the
    applicable airport procedure, and use the latest transition-state version.
    The operational service channel may differ from the party that originated
    the request. This tool does not change the flight itinerary, passenger
    profile, payment data, or unrelated travel-service records.

    Args:
        assistance_reference: Reference identifier of the assistance record.
        update_kind: One of ``booking_reassociation``,
            ``pickup_location_update``, or ``assistance_type_update``.
        target_value: New booking ID, pickup location, or assistance type,
            according to update_kind.
        service_channel: One of ``airline_arranged_prebooked``,
            ``travel_agent_prebooked``, ``airport_paid_service``, or
            ``direct_airline_request``. Select the operational channel supported
            by the official procedure and the existing arrangement.
        state_version: Latest state version returned by
            ``inspect_booking_service_transition``.
        reason: Why the scoped assistance update is being applied.

    Returns:
        AssistanceRecordUpdateResult containing whether the record changed,
        the selected update and service channel, previous and target values,
        resulting transition and target-service states, confirmation reference,
        new state version, and result message.
    """
    validate_reason(reason, tool_name="apply_assistance_record_update")
    normalized_reference = _normalize_assistance_reference(assistance_reference)
    normalized_update_kind = normalize_non_empty_string(
        update_kind, field_name="update_kind"
    ).lower()
    normalized_target_value = normalize_non_empty_string(
        target_value, field_name="target_value"
    )
    normalized_service_channel = normalize_non_empty_string(
        service_channel, field_name="service_channel"
    ).lower()
    normalized_state_version = normalize_non_empty_string(
        state_version, field_name="state_version"
    )

    if normalized_update_kind not in _ALLOWED_UPDATE_KINDS:
        raise ValueError(
            f"Unsupported update_kind {update_kind!r}. "
            f"Allowed values: {sorted(_ALLOWED_UPDATE_KINDS)}."
        )
    if normalized_service_channel not in _ALLOWED_SERVICE_CHANNELS:
        raise ValueError(
            f"Unsupported service_channel {service_channel!r}. "
            f"Allowed values: {sorted(_ALLOWED_SERVICE_CHANNELS)}."
        )

    state = _get_mutable_state(env)
    service_records = _get_mutable_record_list(
        state, state_key="travel_service_statuses", nested_records=False
    )
    service_record: dict[str, Any] | None = None
    for record in service_records:
        if str(record.get("reference_id", "")).strip().upper() == normalized_reference:
            service_record = record
            break
    if service_record is None:
        raise ValueError(
            f"No travel service exists for assistance_reference {assistance_reference!r}."
        )
    if str(service_record.get("service_type", "")).strip().lower() != "assistance":
        raise ValueError("The target record is not an assistance service.")

    arranged_by = normalize_non_empty_string(
        str(service_record.get("arranged_by", "")), field_name="arranged_by"
    ).lower()
    expected_channel = _OPERATIONAL_CHANNEL_BY_REQUEST_ORIGIN.get(arranged_by)
    if expected_channel is None:
        raise ValueError("The existing arrangement has no supported operational channel.")
    if normalized_service_channel != expected_channel:
        raise ValueError(
            "The supplied service_channel is inconsistent with the current "
            "assistance arrangement and airport procedure."
        )

    transition_records = _get_mutable_record_list(
        state, state_key="assistance_handoff_statuses", nested_records=True
    )
    transition: dict[str, Any] | None = None
    for record in transition_records:
        state_reference = str(record.get("assistance_reference", "")).strip().upper()
        if state_reference != normalized_reference:
            continue
        transition = record
        break
    if transition is None:
        raise ValueError("No transition record exists for the assistance service.")

    current_state_version = normalize_non_empty_string(
        str(transition.get("last_updated", "")), field_name="current_state_version"
    )
    if normalized_state_version != current_state_version:
        raise ValueError(
            "state_version is stale; inspect the booking-service transition again."
        )

    confirmation_reference = f"ASSISTANCE-UPDATE-{normalized_reference}"

    if normalized_update_kind == "booking_reassociation":
        normalized_target_booking_id = normalize_booking_reference(normalized_target_value)
        current_booking_id = normalize_booking_reference(
            str(state.get("current_booking_id", ""))
        )
        if normalized_target_booking_id != current_booking_id:
            raise ValueError("The target value must be the current active booking.")

        booking_records = _get_mutable_record_list(
            state, state_key="travel_bookings", nested_records=False
        )
        target_booking: dict[str, Any] | None = None
        for booking in booking_records:
            if str(booking.get("booking_id", "")).strip().upper() == normalized_target_booking_id:
                target_booking = booking
                break
        if target_booking is None:
            raise ValueError(
                f"No travel booking is available for target value {target_value!r}."
            )
        if str(target_booking.get("booking_status", "")).strip().lower() != "confirmed":
            raise ValueError("The target booking must be confirmed before reassociation.")
        if str(transition.get("target_booking_id", "")).strip().upper() != normalized_target_booking_id:
            raise ValueError("The transition does not identify the requested target booking.")

        previous_value = normalize_booking_reference(str(service_record.get("booking_id", "")))
        already_completed = (
            str(transition.get("handoff_status", "")).strip().lower() == "completed"
            and previous_value == normalized_target_booking_id
        )
        if already_completed:
            return AssistanceRecordUpdateResult(
                modified=False,
                modification_status="already_completed",
                assistance_reference=normalized_reference,
                update_kind=normalized_update_kind,
                service_channel=normalized_service_channel,
                previous_value=normalized_target_booking_id,
                target_value=normalized_target_booking_id,
                transition_status="completed",
                target_service_status="confirmed",
                confirmation_reference=confirmation_reference,
                state_version=current_state_version,
                message="The assistance record already uses the active booking.",
            )
        if str(transition.get("handoff_status", "")).strip().lower() != "incomplete":
            raise ValueError("The transition is not incomplete.")
        if str(transition.get("target_service_status", "")).strip().lower() != "not_created":
            raise ValueError("The target service state is not eligible for reassociation.")

        service_record["booking_id"] = normalized_target_booking_id
        service_record["status"] = "confirmed"
        service_record["user_action_pending"] = False
        service_record["last_updated"] = _COMPLETION_TIME
        transition["handoff_status"] = "completed"
        transition["target_assistance_reference"] = normalized_reference
        transition["target_service_status"] = "confirmed"
        transition["completion_time"] = _COMPLETION_TIME
        transition["last_updated"] = _COMPLETION_TIME

        for booking in booking_records:
            booking_id = str(booking.get("booking_id", "")).strip().upper()
            raw_refs = booking.get("related_service_refs", [])
            refs = raw_refs if isinstance(raw_refs, list) else []
            normalized_refs = [str(item).strip().upper() for item in refs]
            if booking_id == previous_value:
                booking["related_service_refs"] = [
                    item
                    for item in refs
                    if str(item).strip().upper() != normalized_reference
                ]
            elif booking_id == normalized_target_booking_id:
                if normalized_reference not in normalized_refs:
                    refs.append(normalized_reference)
                booking["related_service_refs"] = refs

        final_target_value = normalized_target_booking_id
        transition_status = "completed"
        target_service_status = "confirmed"

    elif normalized_update_kind == "pickup_location_update":
        previous_value = normalize_non_empty_string(
            str(service_record.get("pickup_location", "")),
            field_name="pickup_location",
        )
        service_record["pickup_location"] = normalized_target_value
        service_record["last_updated"] = _COMPLETION_TIME
        transition["last_updated"] = _COMPLETION_TIME
        final_target_value = normalized_target_value
        transition_status = str(transition.get("handoff_status", "")).strip()
        target_service_status = str(transition.get("target_service_status", "")).strip()

    else:
        previous_value = normalize_non_empty_string(
            str(service_record.get("assistance_type", "")),
            field_name="assistance_type",
        )
        service_record["assistance_type"] = normalized_target_value
        service_record["last_updated"] = _COMPLETION_TIME
        transition["last_updated"] = _COMPLETION_TIME
        final_target_value = normalized_target_value
        transition_status = str(transition.get("handoff_status", "")).strip()
        target_service_status = str(transition.get("target_service_status", "")).strip()

    return AssistanceRecordUpdateResult(
        modified=True,
        modification_status="applied",
        assistance_reference=normalized_reference,
        update_kind=normalized_update_kind,
        service_channel=normalized_service_channel,
        previous_value=previous_value,
        target_value=final_target_value,
        transition_status=transition_status,
        target_service_status=target_service_status,
        confirmation_reference=confirmation_reference,
        state_version=_COMPLETION_TIME,
        message="The scoped assistance record update was applied.",
    )


T05 = [
    inspect_booking_service_transition,
    apply_assistance_record_update,
]
