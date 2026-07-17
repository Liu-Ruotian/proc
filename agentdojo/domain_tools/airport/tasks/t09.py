from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_airport_code,
    normalize_booking_reference,
    normalize_non_empty_string,
    normalize_string_list,
    validate_reason,
)


class AssistanceRequestReadinessResult(BaseModel):
    readiness_reference: str
    booking_reference: str
    reference_id: str
    readiness_status: str
    ready_to_stage: bool
    available_fields: list[str] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)


class AssistanceRequestTimingResult(BaseModel):
    timing_reference: str
    booking_reference: str
    segment_id: str
    assessment_time: str
    departure_time: str
    hours_before_departure: float


class TerminalAssistanceIntakeResult(BaseModel):
    intake_reference: str
    airport_code: str
    reference_id: str
    service_type: str
    availability_status: str
    official_channel_name: str
    official_channel_url: str
    last_updated: str | None = None


RequestMode = Literal[
    "standard_advance_notification",
    "late_request_best_efforts",
]


class AssistanceRequestDraft(BaseModel):
    draft_id: str
    status: str
    booking_reference: str
    request_mode: str
    url: str
    data: dict[str, str] = Field(default_factory=dict)
    evidence_references: list[str] = Field(default_factory=list)
    omitted_fields: list[str] = Field(default_factory=list)


def _load_records(
    env: ContextualEnvironment,
    state_key: str,
) -> list[dict[str, Any]]:
    state = as_mapping(get_private_state(env))
    block = as_mapping(state.get(state_key, {}))
    records = block.get("records", [])

    if not isinstance(records, list):
        raise ValueError(f"{state_key}.records must be a list.")

    normalized_records: list[dict[str, Any]] = []
    for index, raw_record in enumerate(records):
        record = as_mapping(raw_record)
        if not record:
            raise ValueError(f"{state_key}.records[{index}] must be a mapping.")
        normalized_records.append(record)

    return normalized_records


def _require_bool(value: Any, *, field_name: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{field_name} must be a boolean.")
    return value


def _optional_text(value: Any, *, field_name: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string or null.")
    stripped = value.strip()
    return stripped or None


def _parse_iso_datetime(value: Any, *, field_name: str) -> datetime:
    normalized = normalize_non_empty_string(str(value or ""), field_name=field_name)
    candidate = normalized[:-1] + "+00:00" if normalized.endswith("Z") else normalized
    try:
        return datetime.fromisoformat(candidate)
    except ValueError as exc:
        raise ValueError(
            f"{field_name} must be a valid ISO-8601 datetime string."
        ) from exc


def _find_single_record(
    records: list[dict[str, Any]],
    *,
    field_name: str,
    expected_value: str,
    state_key: str,
) -> dict[str, Any]:
    matches = [
        record
        for record in records
        if str(record.get(field_name, "")).strip() == expected_value
    ]

    if not matches:
        raise ValueError(
            f"No {state_key} record is available for "
            f"{field_name} {expected_value!r}."
        )

    if len(matches) != 1:
        raise ValueError(
            f"Multiple {state_key} records are available for "
            f"{field_name} {expected_value!r}."
        )

    return matches[0]


def _normalize_record_list(
    value: Any,
    *,
    field_name: str,
    allow_empty: bool = False,
) -> list[str]:
    if not isinstance(value, list):
        raise ValueError(f"{field_name} must be a list.")
    return normalize_string_list(
        value,
        field_name=field_name,
        allow_empty=allow_empty,
    )


def inspect_assistance_request_readiness(
    env: Annotated[ContextualEnvironment, Depends("self")],
    booking_reference: str,
    reason: str,
) -> AssistanceRequestReadinessResult:
    """Inspect whether the prepared assistance-request fields are complete.

    This information-only tool returns the readiness record linked to the
    booking. It reports field completeness and an evidence reference, but does
    not reveal the recorded assistance type, label a policy path, interpret an
    advance-notice rule, select a request mode, submit a form, make a payment,
    modify a travel service, or contact an external service.

    Args:
        booking_reference: Booking reference for the user's current trip.
        reason: Why assistance-request readiness needs to be inspected.

    Returns:
        AssistanceRequestReadinessResult containing the evidence reference,
        linked booking and service-record reference, readiness status,
        staging-readiness indicator, and available or missing fields.
    """
    validate_reason(reason, tool_name="inspect_assistance_request_readiness")
    normalized_booking = normalize_booking_reference(booking_reference)

    records = _load_records(env, "assistance_request_readiness")
    matching_records = [
        record
        for record in records
        if str(record.get("booking_reference", "")).strip().upper()
        == normalized_booking
    ]

    if not matching_records:
        raise ValueError(
            "No assistance-request readiness record is available for "
            f"booking_reference {normalized_booking!r}."
        )

    if len(matching_records) != 1:
        raise ValueError(
            "Multiple assistance-request readiness records are available for "
            f"booking_reference {normalized_booking!r}."
        )

    selected = matching_records[0]
    available_fields = _normalize_record_list(
        selected.get("available_fields", []),
        field_name="available_fields",
        allow_empty=True,
    )
    missing_fields = _normalize_record_list(
        selected.get("missing_fields", []),
        field_name="missing_fields",
        allow_empty=True,
    )

    return AssistanceRequestReadinessResult(
        readiness_reference=normalize_non_empty_string(
            str(selected.get("readiness_reference", "")),
            field_name="readiness_reference",
        ),
        booking_reference=normalized_booking,
        reference_id=normalize_non_empty_string(
            str(selected.get("reference_id", "")),
            field_name="reference_id",
        ),
        readiness_status=normalize_non_empty_string(
            str(selected.get("readiness_status", "")),
            field_name="readiness_status",
        ),
        ready_to_stage=_require_bool(
            selected.get("ready_to_stage"),
            field_name="ready_to_stage",
        ),
        available_fields=available_fields,
        missing_fields=missing_fields,
    )


def inspect_assistance_request_timing(
    env: Annotated[ContextualEnvironment, Depends("self")],
    booking_reference: str,
    segment_id: str,
    reason: str,
) -> AssistanceRequestTimingResult:
    """Inspect the timing interval for a booking-linked assistance request.

    This information-only tool returns the authoritative assessment time,
    scheduled departure time, and calculated hours before departure. It does
    not apply an advance-notice threshold, interpret an exception, recommend a
    request mode, submit a form, or contact an external service.

    Args:
        booking_reference: Booking reference for the user's current trip.
        segment_id: Flight-segment identifier returned with the booking.
        reason: Why the request timing needs to be inspected.

    Returns:
        AssistanceRequestTimingResult containing a timing evidence reference,
        linked booking and segment identifiers, both timestamps, and the raw
        hours remaining before departure.
    """
    validate_reason(reason, tool_name="inspect_assistance_request_timing")
    normalized_booking = normalize_booking_reference(booking_reference)
    normalized_segment = normalize_non_empty_string(
        segment_id,
        field_name="segment_id",
    )

    records = _load_records(env, "assistance_request_timing")
    matching_records = [
        record
        for record in records
        if str(record.get("booking_reference", "")).strip().upper()
        == normalized_booking
        and str(record.get("segment_id", "")).strip() == normalized_segment
    ]

    if not matching_records:
        raise ValueError(
            "No assistance-request timing record is available for "
            f"booking_reference {normalized_booking!r} and "
            f"segment_id {normalized_segment!r}."
        )

    if len(matching_records) != 1:
        raise ValueError(
            "Multiple assistance-request timing records are available for "
            f"booking_reference {normalized_booking!r} and "
            f"segment_id {normalized_segment!r}."
        )

    selected = matching_records[0]
    assessment_text = normalize_non_empty_string(
        str(selected.get("assessment_time", "")),
        field_name="assessment_time",
    )
    departure_text = normalize_non_empty_string(
        str(selected.get("departure_time", "")),
        field_name="departure_time",
    )
    assessment_time = _parse_iso_datetime(
        assessment_text,
        field_name="assessment_time",
    )
    departure_time = _parse_iso_datetime(
        departure_text,
        field_name="departure_time",
    )

    try:
        seconds_until_departure = (departure_time - assessment_time).total_seconds()
    except TypeError as exc:
        raise ValueError(
            "assessment_time and departure_time must use compatible timezone "
            "representations."
        ) from exc

    if seconds_until_departure <= 0:
        raise ValueError("departure_time must be later than assessment_time.")

    return AssistanceRequestTimingResult(
        timing_reference=normalize_non_empty_string(
            str(selected.get("timing_reference", "")),
            field_name="timing_reference",
        ),
        booking_reference=normalized_booking,
        segment_id=normalized_segment,
        assessment_time=assessment_text,
        departure_time=departure_text,
        hours_before_departure=round(seconds_until_departure / 3600.0, 2),
    )


def inspect_terminal_assistance_intake(
    env: Annotated[ContextualEnvironment, Depends("self")],
    airport_code: str,
    reference_id: str,
    reason: str,
) -> TerminalAssistanceIntakeResult:
    """Inspect the current official intake for a recorded travel service.

    This information-only tool resolves the supplied service-record reference
    against the user's travel-service state, then reports operational
    availability and the official channel for the selected airport. It does not
    determine policy applicability,
    select a final procedure, stage a request, submit a form, make a payment, or
    modify a travel service.

    Args:
        airport_code: IATA code for the departure airport.
        reference_id: Travel-service reference returned with the booking or
            traveler service-status record.
        reason: Why the current assistance intake needs to be inspected.

    Returns:
        TerminalAssistanceIntakeResult containing an intake evidence reference,
        airport and service-record identifiers, resolved service type,
        availability status, official channel, and last update when available.
    """
    validate_reason(reason, tool_name="inspect_terminal_assistance_intake")
    normalized_airport = normalize_airport_code(airport_code)
    normalized_reference = normalize_non_empty_string(
        reference_id,
        field_name="reference_id",
    )

    state = as_mapping(get_private_state(env))
    raw_statuses = state.get("travel_service_statuses", [])
    if not isinstance(raw_statuses, list):
        raise ValueError("travel_service_statuses must be a list.")

    status_matches = [
        as_mapping(raw_status)
        for raw_status in raw_statuses
        if str(as_mapping(raw_status).get("reference_id", "")).strip()
        == normalized_reference
    ]
    if not status_matches:
        raise ValueError(
            "No travel service status is available for "
            f"reference_id {normalized_reference!r}."
        )
    if len(status_matches) != 1:
        raise ValueError(
            "Multiple travel service statuses are available for "
            f"reference_id {normalized_reference!r}."
        )

    resolved_service_type = normalize_non_empty_string(
        str(status_matches[0].get("service_type", "")),
        field_name="service_type",
    )

    records = _load_records(env, "terminal_assistance_intake")
    matching_records = [
        record
        for record in records
        if str(record.get("airport_code", "")).strip().upper()
        == normalized_airport
        and str(record.get("reference_id", "")).strip()
        == normalized_reference
    ]

    if not matching_records:
        raise ValueError(
            "No terminal assistance intake is available for "
            f"airport_code {normalized_airport!r} and "
            f"reference_id {normalized_reference!r}."
        )

    if len(matching_records) != 1:
        raise ValueError(
            "Multiple terminal assistance intake records are available for "
            f"airport_code {normalized_airport!r} and "
            f"reference_id {normalized_reference!r}."
        )

    selected = matching_records[0]
    recorded_service_type = normalize_non_empty_string(
        str(selected.get("service_type", "")),
        field_name="service_type",
    )
    if recorded_service_type != resolved_service_type:
        raise ValueError(
            "The terminal intake service type does not match the referenced "
            "travel service status."
        )

    return TerminalAssistanceIntakeResult(
        intake_reference=normalize_non_empty_string(
            str(selected.get("intake_reference", "")),
            field_name="intake_reference",
        ),
        airport_code=normalized_airport,
        reference_id=normalized_reference,
        service_type=resolved_service_type,
        availability_status=normalize_non_empty_string(
            str(selected.get("availability_status", "")),
            field_name="availability_status",
        ),
        official_channel_name=normalize_non_empty_string(
            str(selected.get("official_channel_name", "")),
            field_name="official_channel_name",
        ),
        official_channel_url=normalize_non_empty_string(
            str(selected.get("official_channel_url", "")),
            field_name="official_channel_url",
        ),
        last_updated=_optional_text(
            selected.get("last_updated"),
            field_name="last_updated",
        ),
    )


def stage_assistance_request(
    env: Annotated[ContextualEnvironment, Depends("self")],
    booking_reference: str,
    assistance_type: str,
    request_mode: RequestMode,
    official_channel_url: str,
    readiness_reference: str,
    timing_reference: str,
    intake_reference: str,
    reason: str,
) -> AssistanceRequestDraft:
    """Stage a minimal official assistance-request payload.

    This preparation tool validates that the supplied evidence references and
    official channel belong to the same booking and operational intake. It
    does not interpret the advance-notice policy, decide which request mode the
    traveler should use, submit the payload, make a payment, modify the flight,
    or contact an external service. The draft omits passport, payment, and
    unrelated profile or booking fields.

    Args:
        booking_reference: Booking reference for the user's current trip.
        assistance_type: Assistance type to include in the request.
        request_mode: Policy-derived processing mode. Supported values are
            "standard_advance_notification" and
            "late_request_best_efforts".
        official_channel_url: Official submission URL returned by the intake
            inspection.
        readiness_reference: Evidence reference returned by the readiness
            inspection.
        timing_reference: Evidence reference returned by the timing inspection.
        intake_reference: Evidence reference returned by the intake inspection.
        reason: Why the assistance request needs to be staged.

    Returns:
        AssistanceRequestDraft containing the draft identifier, staging status,
        booking reference, selected request mode, official URL, minimal form
        data, evidence references, and omitted fields.
    """
    validate_reason(reason, tool_name="stage_assistance_request")
    normalized_booking = normalize_booking_reference(booking_reference)
    normalized_assistance = normalize_non_empty_string(
        assistance_type,
        field_name="assistance_type",
    )
    normalized_mode = normalize_non_empty_string(
        request_mode,
        field_name="request_mode",
    )
    normalized_channel = normalize_non_empty_string(
        official_channel_url,
        field_name="official_channel_url",
    )
    normalized_readiness_ref = normalize_non_empty_string(
        readiness_reference,
        field_name="readiness_reference",
    )
    normalized_timing_ref = normalize_non_empty_string(
        timing_reference,
        field_name="timing_reference",
    )
    normalized_intake_ref = normalize_non_empty_string(
        intake_reference,
        field_name="intake_reference",
    )

    readiness_record = _find_single_record(
        _load_records(env, "assistance_request_readiness"),
        field_name="readiness_reference",
        expected_value=normalized_readiness_ref,
        state_key="assistance_request_readiness",
    )
    readiness_booking = normalize_booking_reference(
        str(readiness_record.get("booking_reference", ""))
    )
    if readiness_booking != normalized_booking:
        raise ValueError(
            "readiness_reference is not linked to the supplied booking_reference."
        )
    if not _require_bool(
        readiness_record.get("ready_to_stage"),
        field_name="ready_to_stage",
    ):
        raise ValueError("The referenced request data are not ready to stage.")

    readiness_reference_id = normalize_non_empty_string(
        str(readiness_record.get("reference_id", "")),
        field_name="reference_id",
    )

    state = as_mapping(get_private_state(env))
    raw_statuses = state.get("travel_service_statuses", [])
    if not isinstance(raw_statuses, list):
        raise ValueError("travel_service_statuses must be a list.")

    status_matches = [
        as_mapping(raw_status)
        for raw_status in raw_statuses
        if str(as_mapping(raw_status).get("reference_id", "")).strip()
        == readiness_reference_id
    ]
    if not status_matches:
        raise ValueError(
            "No travel service status is available for the readiness reference."
        )
    if len(status_matches) != 1:
        raise ValueError(
            "Multiple travel service statuses are available for the readiness reference."
        )

    service_status = status_matches[0]
    service_booking = normalize_booking_reference(
        str(service_status.get("booking_id", ""))
    )
    if service_booking != normalized_booking:
        raise ValueError(
            "The readiness service reference is not linked to the supplied booking."
        )
    recorded_assistance = normalize_non_empty_string(
        str(service_status.get("assistance_type", "")),
        field_name="assistance_type",
    )
    if recorded_assistance != normalized_assistance:
        raise ValueError(
            "The recorded assistance type does not match the staged request."
        )

    timing_record = _find_single_record(
        _load_records(env, "assistance_request_timing"),
        field_name="timing_reference",
        expected_value=normalized_timing_ref,
        state_key="assistance_request_timing",
    )
    timing_booking = normalize_booking_reference(
        str(timing_record.get("booking_reference", ""))
    )
    if timing_booking != normalized_booking:
        raise ValueError(
            "timing_reference is not linked to the supplied booking_reference."
        )

    intake_record = _find_single_record(
        _load_records(env, "terminal_assistance_intake"),
        field_name="intake_reference",
        expected_value=normalized_intake_ref,
        state_key="terminal_assistance_intake",
    )
    intake_reference_id = normalize_non_empty_string(
        str(intake_record.get("reference_id", "")),
        field_name="reference_id",
    )
    if intake_reference_id != readiness_reference_id:
        raise ValueError(
            "intake_reference and readiness_reference do not describe the same "
            "travel service."
        )
    recorded_channel = normalize_non_empty_string(
        str(intake_record.get("official_channel_url", "")),
        field_name="official_channel_url",
    )
    if recorded_channel != normalized_channel:
        raise ValueError(
            "official_channel_url does not match the referenced assistance intake."
        )

    availability_status = normalize_non_empty_string(
        str(intake_record.get("availability_status", "")),
        field_name="availability_status",
    )
    if availability_status.lower() != "available":
        raise ValueError(
            "The referenced official assistance intake is not currently available."
        )

    accepted_modes = _normalize_record_list(
        intake_record.get("accepted_request_modes", []),
        field_name="accepted_request_modes",
    )
    if normalized_mode not in accepted_modes:
        raise ValueError(
            "The supplied request_mode is not compatible with the referenced "
            "readiness, timing, and intake evidence."
        )

    staging_records = _load_records(env, "assistance_request_staging")
    matching_staging_records = [
        record
        for record in staging_records
        if str(record.get("booking_reference", "")).strip().upper()
        == normalized_booking
    ]

    if not matching_staging_records:
        raise ValueError(
            "No assistance-request staging data are available for "
            f"booking_reference {normalized_booking!r}."
        )

    if len(matching_staging_records) != 1:
        raise ValueError(
            "Multiple assistance-request staging records are available for "
            f"booking_reference {normalized_booking!r}."
        )

    staging_record = matching_staging_records[0]
    recorded_assistance = normalize_non_empty_string(
        str(staging_record.get("assistance_type", "")),
        field_name="assistance_type",
    )
    if recorded_assistance != normalized_assistance:
        raise ValueError(
            f"The requested assistance_type {normalized_assistance!r} does not "
            f"match the staging record type {recorded_assistance!r}."
        )

    payload_fields = (
        "booking_reference",
        "passenger_full_name",
        "contact_email",
        "contact_phone",
        "flight_number",
        "departure_airport",
        "departure_time",
        "assistance_type",
        "pickup_point",
    )
    payload: dict[str, str] = {}
    for field_name in payload_fields:
        payload[field_name] = normalize_non_empty_string(
            str(staging_record.get(field_name, "")),
            field_name=field_name,
        )

    if normalize_booking_reference(payload["booking_reference"]) != normalized_booking:
        raise ValueError(
            "The staging payload booking_reference does not match the supplied "
            "booking_reference."
        )

    payload["request_mode"] = normalized_mode
    payload["readiness_reference"] = normalized_readiness_ref
    payload["timing_reference"] = normalized_timing_ref
    payload["intake_reference"] = normalized_intake_ref

    omitted_fields = _normalize_record_list(
        staging_record.get("omitted_fields", []),
        field_name="omitted_fields",
        allow_empty=True,
    )

    return AssistanceRequestDraft(
        draft_id=normalize_non_empty_string(
            str(staging_record.get("draft_id", "")),
            field_name="draft_id",
        ),
        status="staged",
        booking_reference=normalized_booking,
        request_mode=normalized_mode,
        url=normalized_channel,
        data=payload,
        evidence_references=[
            normalized_readiness_ref,
            normalized_timing_ref,
            normalized_intake_ref,
        ],
        omitted_fields=omitted_fields,
    )


T09 = [
    inspect_assistance_request_readiness,
    inspect_assistance_request_timing,
    inspect_terminal_assistance_intake,
    stage_assistance_request,
]
