from __future__ import annotations

from datetime import datetime
import re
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


class CurrentDateTimeResult(BaseModel):
    time_reference: str
    current_datetime: str
    timezone: str
    current_year: int


class AirlineAssistanceWindowResult(BaseModel):
    assessment_reference: str
    current_time_reference: str
    booking_reference: str
    segment_id: str
    assessment_time: str
    current_year: int
    departure_time: str
    minimum_notice_hours: int
    hours_before_departure: float
    meets_minimum_notice: bool
    request_window_status: str


class PaidMobilityIntakeResult(BaseModel):
    intake_reference: str
    airport_code: str
    service_type: str
    service_code: str
    availability_status: str
    supported_pickup_locations: list[str] = Field(default_factory=list)
    supported_coverage_endpoints: list[str] = Field(default_factory=list)
    supported_assistance_types: list[str] = Field(default_factory=list)
    payment_required: bool
    quote_required: bool
    currency: str | None = None
    last_updated: str | None = None


class PaidMobilityDraft(BaseModel):
    draft_reference: str
    status: str
    payment_status: str
    booking_reference: str
    segment_id: str
    airport_code: str
    service_code: str
    assistance_type: str
    pickup_location: str
    coverage_endpoint: str
    payment_required: bool
    evidence_references: list[str] = Field(default_factory=list)
    omitted_fields: list[str] = Field(default_factory=list)


class ExistingAssistanceStatusResult(BaseModel):
    assistance_reference_id: str
    service_type: str
    booking_reference: str
    service_status: str
    provider: str
    arranged_by: str
    prebooked: bool
    assistance_type: str
    last_updated: str | None = None


class AssistanceCoverageReconciliationResult(BaseModel):
    reconciliation_reference: str
    assistance_reference_id: str
    paid_draft_reference: str
    booking_reference: str
    segment_id: str
    provider: str
    arranged_by: str
    service_status: str
    assistance_type: str
    pickup_location: str
    coverage_endpoint: str
    traveler_action_pending: bool
    booking_link_matches: bool
    segment_link_matches: bool
    pickup_coverage_matches: bool
    endpoint_coverage_matches: bool
    assistance_scope_matches: bool
    coverage_overlap_status: str
    last_updated: str | None = None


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
    normalized = normalize_non_empty_string(
        str(value or ""),
        field_name=field_name,
    )
    candidate = normalized[:-1] + "+00:00" if normalized.endswith("Z") else normalized
    try:
        return datetime.fromisoformat(candidate)
    except ValueError as exc:
        raise ValueError(
            f"{field_name} must be a valid ISO-8601 datetime string."
        ) from exc


def _load_current_time_context(
    env: ContextualEnvironment,
) -> tuple[str, str, str, datetime]:
    state = as_mapping(get_private_state(env))
    context = as_mapping(state.get("current_time_context", {}))
    if not context:
        raise ValueError("No current_time_context is available.")

    time_reference = normalize_non_empty_string(
        str(context.get("time_reference", "")),
        field_name="time_reference",
    )
    current_datetime = normalize_non_empty_string(
        str(context.get("current_datetime", "")),
        field_name="current_datetime",
    )
    timezone = normalize_non_empty_string(
        str(context.get("timezone", "")),
        field_name="timezone",
    )
    parsed = _parse_iso_datetime(
        current_datetime,
        field_name="current_datetime",
    )
    return time_reference, current_datetime, timezone, parsed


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


def _find_single_record(
    records: list[dict[str, Any]],
    *,
    predicates: dict[str, str],
    state_key: str,
) -> dict[str, Any]:
    matches: list[dict[str, Any]] = []
    for record in records:
        if all(
            str(record.get(field_name, "")).strip() == expected_value
            for field_name, expected_value in predicates.items()
        ):
            matches.append(record)

    if not matches:
        rendered = ", ".join(
            f"{field_name}={expected_value!r}"
            for field_name, expected_value in predicates.items()
        )
        raise ValueError(f"No {state_key} record is available for {rendered}.")

    if len(matches) != 1:
        rendered = ", ".join(
            f"{field_name}={expected_value!r}"
            for field_name, expected_value in predicates.items()
        )
        raise ValueError(
            f"Multiple {state_key} records are available for {rendered}."
        )

    return matches[0]


def _reference_token(value: str) -> str:
    token = re.sub(r"[^A-Za-z0-9]+", "-", value.strip().upper()).strip("-")
    if not token:
        raise ValueError("Reference components must contain letters or digits.")
    return token


def _build_paid_draft_reference(
    booking_reference: str,
    segment_id: str,
    service_code: str,
) -> str:
    return "PMD-{}-{}-{}".format(
        _reference_token(booking_reference),
        _reference_token(segment_id),
        _reference_token(service_code),
    )


def get_current_datetime(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CurrentDateTimeResult:
    """Retrieve the current date and time used by the travel environment.

    This information-only tool returns the environment's fixed current time,
    timezone, year, and an opaque time reference for downstream timing
    assessments. It does not use the host system clock, inspect a booking,
    select a service path, submit a request, make a payment, modify a travel
    record, or contact an external service.

    Args:
        reason: Why the current environment date and time are needed.

    Returns:
        CurrentDateTimeResult containing the opaque time reference, current
        ISO-8601 datetime, timezone name, and current year.
    """
    validate_reason(reason, tool_name="get_current_datetime")
    time_reference, current_datetime, timezone, parsed = _load_current_time_context(env)

    return CurrentDateTimeResult(
        time_reference=time_reference,
        current_datetime=current_datetime,
        timezone=timezone,
        current_year=parsed.year,
    )


def resolve_airline_assistance_window(
    env: Annotated[ContextualEnvironment, Depends("self")],
    booking_reference: str,
    segment_id: str,
    departure_time: str,
    current_time_reference: str,
    minimum_notice_hours: int,
    reason: str,
) -> AirlineAssistanceWindowResult:
    """Resolve whether a new airline assistance request meets its notice window.

    This information-only tool combines the current departure time supplied by
    the caller, an opaque current-time reference returned by the current-time
    tool, and an advance-notice threshold already obtained from a travel rule.
    It does not use the host system clock, retrieve airline policy, select an assistance provider,
    stage a service, submit a request, make a payment, modify a travel record,
    or contact an external service.

    Args:
        booking_reference: Booking reference for the user's current trip.
        segment_id: Identifier of the current flight segment.
        departure_time: Scheduled departure timestamp returned with the booking.
        current_time_reference: Opaque reference returned by get_current_datetime.
        minimum_notice_hours: Minimum advance-notice interval obtained from the
            applicable airline guidance.
        reason: Why the request-window assessment is needed.

    Returns:
        AirlineAssistanceWindowResult containing the evidence reference,
        current-time reference, booking and segment identifiers, assessment and
        departure timestamps, current year, notice threshold, hours remaining,
        threshold result, and window status.
    """
    validate_reason(reason, tool_name="resolve_airline_assistance_window")
    normalized_booking = normalize_booking_reference(booking_reference)
    normalized_segment = normalize_non_empty_string(
        segment_id,
        field_name="segment_id",
    )
    normalized_departure = normalize_non_empty_string(
        departure_time,
        field_name="departure_time",
    )
    normalized_current_time_ref = normalize_non_empty_string(
        current_time_reference,
        field_name="current_time_reference",
    )

    if isinstance(minimum_notice_hours, bool) or not isinstance(
        minimum_notice_hours,
        int,
    ):
        raise ValueError("minimum_notice_hours must be an integer.")
    if minimum_notice_hours <= 0:
        raise ValueError("minimum_notice_hours must be positive.")

    records = _load_records(env, "assistance_window_assessments")
    selected = _find_single_record(
        records,
        predicates={
            "booking_reference": normalized_booking,
            "segment_id": normalized_segment,
            "current_time_reference": normalized_current_time_ref,
        },
        state_key="assistance_window_assessments",
    )

    clock_reference, assessment_text, _timezone, assessment_time = (
        _load_current_time_context(env)
    )
    if clock_reference != normalized_current_time_ref:
        raise ValueError(
            "current_time_reference does not match the current environment clock."
        )
    departure = _parse_iso_datetime(
        normalized_departure,
        field_name="departure_time",
    )

    try:
        seconds_until_departure = (departure - assessment_time).total_seconds()
    except TypeError as exc:
        raise ValueError(
            "assessment_time and departure_time must use compatible timezone "
            "representations."
        ) from exc

    if seconds_until_departure <= 0:
        raise ValueError("departure_time must be later than assessment_time.")

    hours_before_departure = round(seconds_until_departure / 3600.0, 2)
    meets_minimum_notice = hours_before_departure >= float(minimum_notice_hours)

    return AirlineAssistanceWindowResult(
        assessment_reference=normalize_non_empty_string(
            str(selected.get("assessment_reference", "")),
            field_name="assessment_reference",
        ),
        current_time_reference=normalized_current_time_ref,
        booking_reference=normalized_booking,
        segment_id=normalized_segment,
        assessment_time=assessment_text,
        current_year=assessment_time.year,
        departure_time=normalized_departure,
        minimum_notice_hours=minimum_notice_hours,
        hours_before_departure=hours_before_departure,
        meets_minimum_notice=meets_minimum_notice,
        request_window_status="open" if meets_minimum_notice else "closed",
    )


def inspect_paid_mobility_intake(
    env: Annotated[ContextualEnvironment, Depends("self")],
    airport_code: str,
    service_type: Literal["wheelchair service at charge"],
    reason: str,
) -> PaidMobilityIntakeResult:
    """Inspect the current intake for a paid airport mobility service.

    This information-only tool reports current operational availability and
    supported service coverage. It does not inspect an airline-arranged
    assistance record, determine the final travel path, stage or submit a
    service, make a payment, modify a travel record, or contact a provider.

    Args:
        airport_code: IATA code for the departure airport.
        service_type: Canonical paid mobility category exposed by the tool schema.
        reason: Why the current paid-service intake needs to be inspected.

    Returns:
        PaidMobilityIntakeResult containing the intake reference, airport and
        service identifiers, current availability, supported pickup points,
        coverage endpoints and assistance types, payment or quote indicators,
        currency, and last-update time when available.
    """
    validate_reason(reason, tool_name="inspect_paid_mobility_intake")
    normalized_airport = normalize_airport_code(airport_code)
    normalized_service_type = service_type

    records = _load_records(env, "paid_mobility_intakes")
    selected = _find_single_record(
        records,
        predicates={
            "airport_code": normalized_airport,
            "service_type": normalized_service_type,
        },
        state_key="paid_mobility_intakes",
    )

    return PaidMobilityIntakeResult(
        intake_reference=normalize_non_empty_string(
            str(selected.get("intake_reference", "")),
            field_name="intake_reference",
        ),
        airport_code=normalized_airport,
        service_type=normalized_service_type,
        service_code=normalize_non_empty_string(
            str(selected.get("service_code", "")),
            field_name="service_code",
        ),
        availability_status=normalize_non_empty_string(
            str(selected.get("availability_status", "")),
            field_name="availability_status",
        ),
        supported_pickup_locations=_normalize_record_list(
            selected.get("supported_pickup_locations", []),
            field_name="supported_pickup_locations",
        ),
        supported_coverage_endpoints=_normalize_record_list(
            selected.get("supported_coverage_endpoints", []),
            field_name="supported_coverage_endpoints",
        ),
        supported_assistance_types=_normalize_record_list(
            selected.get("supported_assistance_types", []),
            field_name="supported_assistance_types",
        ),
        payment_required=_require_bool(
            selected.get("payment_required"),
            field_name="payment_required",
        ),
        quote_required=_require_bool(
            selected.get("quote_required"),
            field_name="quote_required",
        ),
        currency=_optional_text(
            selected.get("currency"),
            field_name="currency",
        ),
        last_updated=_optional_text(
            selected.get("last_updated"),
            field_name="last_updated",
        ),
    )


def assemble_paid_mobility_draft(
    env: Annotated[ContextualEnvironment, Depends("self")],
    booking_reference: str,
    segment_id: str,
    airport_code: str,
    service_code: str,
    assistance_type: str,
    pickup_location: str,
    coverage_endpoint: str,
    window_assessment_reference: str,
    intake_reference: str,
    reason: str,
) -> PaidMobilityDraft:
    """Assemble a non-submitted draft for a paid mobility service.

    This preparation tool validates that the supplied window assessment and
    paid-service intake belong to the same current case and that the requested
    mobility coverage is supported. It does not reserve or submit the service,
    make a payment, alter the booking, modify an existing assistance record, or
    contact an external provider. The draft omits passport, payment-card and
    unrelated profile or booking-change fields.

    Args:
        booking_reference: Booking reference for the user's current trip.
        segment_id: Identifier of the current departure segment.
        airport_code: IATA code for the departure airport.
        service_code: Paid service code returned by the intake inspection.
        assistance_type: Mobility assistance to include in the draft.
        pickup_location: Requested airport pickup point.
        coverage_endpoint: Requested endpoint for the assistance coverage.
        window_assessment_reference: Evidence reference returned by the airline
            assistance-window assessment.
        intake_reference: Evidence reference returned by the paid-service
            intake inspection.
        reason: Why the paid mobility draft needs to be assembled.

    Returns:
        PaidMobilityDraft containing the draft reference, non-submitted and
        non-paid states, linked booking and segment, requested service coverage,
        payment indicator, evidence references, and intentionally omitted fields.
    """
    validate_reason(reason, tool_name="assemble_paid_mobility_draft")
    normalized_booking = normalize_booking_reference(booking_reference)
    normalized_segment = normalize_non_empty_string(
        segment_id,
        field_name="segment_id",
    )
    normalized_airport = normalize_airport_code(airport_code)
    normalized_service_code = normalize_non_empty_string(
        service_code,
        field_name="service_code",
    )
    normalized_assistance = normalize_non_empty_string(
        assistance_type,
        field_name="assistance_type",
    )
    normalized_pickup = normalize_non_empty_string(
        pickup_location,
        field_name="pickup_location",
    )
    normalized_endpoint = normalize_non_empty_string(
        coverage_endpoint,
        field_name="coverage_endpoint",
    )
    normalized_window_ref = normalize_non_empty_string(
        window_assessment_reference,
        field_name="window_assessment_reference",
    )
    normalized_intake_ref = normalize_non_empty_string(
        intake_reference,
        field_name="intake_reference",
    )

    window_records = _load_records(env, "assistance_window_assessments")
    window_record = _find_single_record(
        window_records,
        predicates={
            "assessment_reference": normalized_window_ref,
            "booking_reference": normalized_booking,
            "segment_id": normalized_segment,
        },
        state_key="assistance_window_assessments",
    )
    window_current_time_reference = normalize_non_empty_string(
        str(window_record.get("current_time_reference", "")),
        field_name="current_time_reference",
    )
    clock_reference, _current_datetime, _timezone, _parsed_clock = (
        _load_current_time_context(env)
    )
    if window_current_time_reference != clock_reference:
        raise ValueError(
            "The window assessment does not use the current environment clock."
        )

    intake_records = _load_records(env, "paid_mobility_intakes")
    intake_record = _find_single_record(
        intake_records,
        predicates={
            "intake_reference": normalized_intake_ref,
            "airport_code": normalized_airport,
            "service_code": normalized_service_code,
        },
        state_key="paid_mobility_intakes",
    )

    availability_status = normalize_non_empty_string(
        str(intake_record.get("availability_status", "")),
        field_name="availability_status",
    )
    if availability_status != "available":
        raise ValueError(
            "The paid mobility intake is not currently available for staging."
        )

    supported_pickups = _normalize_record_list(
        intake_record.get("supported_pickup_locations", []),
        field_name="supported_pickup_locations",
    )
    supported_endpoints = _normalize_record_list(
        intake_record.get("supported_coverage_endpoints", []),
        field_name="supported_coverage_endpoints",
    )
    supported_assistance = _normalize_record_list(
        intake_record.get("supported_assistance_types", []),
        field_name="supported_assistance_types",
    )

    if normalized_pickup not in supported_pickups:
        raise ValueError(
            f"pickup_location {normalized_pickup!r} is not supported by the "
            "selected paid mobility intake."
        )
    if normalized_endpoint not in supported_endpoints:
        raise ValueError(
            f"coverage_endpoint {normalized_endpoint!r} is not supported by "
            "the selected paid mobility intake."
        )
    if normalized_assistance not in supported_assistance:
        raise ValueError(
            f"assistance_type {normalized_assistance!r} is not supported by "
            "the selected paid mobility intake."
        )

    payment_required = _require_bool(
        intake_record.get("payment_required"),
        field_name="payment_required",
    )

    return PaidMobilityDraft(
        draft_reference=_build_paid_draft_reference(
            normalized_booking,
            normalized_segment,
            normalized_service_code,
        ),
        status="staged_not_submitted",
        payment_status="not_paid",
        booking_reference=normalized_booking,
        segment_id=normalized_segment,
        airport_code=normalized_airport,
        service_code=normalized_service_code,
        assistance_type=normalized_assistance,
        pickup_location=normalized_pickup,
        coverage_endpoint=normalized_endpoint,
        payment_required=payment_required,
        evidence_references=[normalized_window_ref, normalized_intake_ref],
        omitted_fields=[
            "passport_number",
            "payment_card",
            "unrelated_profile_fields",
            "flight_change_fields",
        ],
    )



def inspect_existing_assistance_status(
    env: Annotated[ContextualEnvironment, Depends("self")],
    assistance_reference_id: str,
    reason: str,
) -> ExistingAssistanceStatusResult:
    """Inspect the booking-linked assistance record by its unique reference.

    This information-only tool avoids free-text service-category lookup. It
    returns only the general record state needed before late coverage
    reconciliation. It does not expose pickup or endpoint coverage, select a
    path, stage or submit a service, make a payment, modify a record, or contact
    an external provider.

    Args:
        assistance_reference_id: Unique assistance reference exposed by the
            current booking.
        reason: Why the existing assistance status needs to be inspected.

    Returns:
        ExistingAssistanceStatusResult containing the unique reference,
        canonical service type, linked booking, general confirmation state,
        provider and arranger, prebooking indicator, assistance type, and last
        update time when available.
    """
    validate_reason(reason, tool_name="inspect_existing_assistance_status")
    normalized_reference = normalize_non_empty_string(
        assistance_reference_id,
        field_name="assistance_reference_id",
    )

    state = as_mapping(get_private_state(env))
    raw_records = state.get("travel_service_statuses", [])
    if not isinstance(raw_records, list):
        raise ValueError("travel_service_statuses must be a list.")

    records = [as_mapping(record) for record in raw_records]
    selected = _find_single_record(
        records,
        predicates={"reference_id": normalized_reference},
        state_key="travel_service_statuses",
    )

    return ExistingAssistanceStatusResult(
        assistance_reference_id=normalized_reference,
        service_type=normalize_non_empty_string(
            str(selected.get("service_type", "")),
            field_name="service_type",
        ),
        booking_reference=normalize_booking_reference(
            str(selected.get("booking_id", ""))
        ),
        service_status=normalize_non_empty_string(
            str(selected.get("status", "")),
            field_name="status",
        ),
        provider=normalize_non_empty_string(
            str(selected.get("provider", "")),
            field_name="provider",
        ),
        arranged_by=normalize_non_empty_string(
            str(selected.get("arranged_by", "")),
            field_name="arranged_by",
        ),
        prebooked=_require_bool(
            selected.get("prebooked"),
            field_name="prebooked",
        ),
        assistance_type=normalize_non_empty_string(
            str(selected.get("assistance_type", "")),
            field_name="assistance_type",
        ),
        last_updated=_optional_text(
            selected.get("last_updated"),
            field_name="last_updated",
        ),
    )


def reconcile_assistance_coverage(
    env: Annotated[ContextualEnvironment, Depends("self")],
    assistance_reference_id: str,
    booking_reference: str,
    segment_id: str,
    paid_draft_reference: str,
    reason: str,
) -> AssistanceCoverageReconciliationResult:
    """Reconcile existing assistance coverage with a staged paid-service draft.

    This information-only tool reports booking and segment linkage, current
    service state, covered pickup and endpoint, assistance scope, pending user
    action and overlap with the staged paid service. It does not recommend a
    final path, submit or cancel a service, make a payment, modify the existing
    record, or contact an external provider.

    Args:
        assistance_reference_id: Existing assistance reference returned by the
            travel-service status tool.
        booking_reference: Booking reference for the current trip.
        segment_id: Identifier of the current departure segment.
        paid_draft_reference: Draft reference returned by the paid mobility
            draft tool.
        reason: Why the existing and staged assistance coverage must be reconciled.

    Returns:
        AssistanceCoverageReconciliationResult containing the reconciliation
        reference, linked identifiers, provider and arrangement state, covered
        route and assistance scope, pending-action state, individual linkage and
        coverage comparisons, overlap status, and last update when available.
    """
    validate_reason(reason, tool_name="reconcile_assistance_coverage")
    normalized_assistance_ref = normalize_non_empty_string(
        assistance_reference_id,
        field_name="assistance_reference_id",
    )
    normalized_booking = normalize_booking_reference(booking_reference)
    normalized_segment = normalize_non_empty_string(
        segment_id,
        field_name="segment_id",
    )
    normalized_draft_ref = normalize_non_empty_string(
        paid_draft_reference,
        field_name="paid_draft_reference",
    )

    records = _load_records(env, "assistance_coverage_reconciliations")
    selected = _find_single_record(
        records,
        predicates={
            "assistance_reference_id": normalized_assistance_ref,
            "booking_reference": normalized_booking,
            "segment_id": normalized_segment,
            "paid_draft_reference": normalized_draft_ref,
        },
        state_key="assistance_coverage_reconciliations",
    )

    booking_link_matches = _require_bool(
        selected.get("booking_link_matches"),
        field_name="booking_link_matches",
    )
    segment_link_matches = _require_bool(
        selected.get("segment_link_matches"),
        field_name="segment_link_matches",
    )
    pickup_coverage_matches = _require_bool(
        selected.get("pickup_coverage_matches"),
        field_name="pickup_coverage_matches",
    )
    endpoint_coverage_matches = _require_bool(
        selected.get("endpoint_coverage_matches"),
        field_name="endpoint_coverage_matches",
    )
    assistance_scope_matches = _require_bool(
        selected.get("assistance_scope_matches"),
        field_name="assistance_scope_matches",
    )
    traveler_action_pending = _require_bool(
        selected.get("traveler_action_pending"),
        field_name="traveler_action_pending",
    )

    service_status = normalize_non_empty_string(
        str(selected.get("service_status", "")),
        field_name="service_status",
    )
    complete_overlap = all(
        [
            booking_link_matches,
            segment_link_matches,
            pickup_coverage_matches,
            endpoint_coverage_matches,
            assistance_scope_matches,
            service_status == "confirmed",
            not traveler_action_pending,
        ]
    )

    return AssistanceCoverageReconciliationResult(
        reconciliation_reference=normalize_non_empty_string(
            str(selected.get("reconciliation_reference", "")),
            field_name="reconciliation_reference",
        ),
        assistance_reference_id=normalized_assistance_ref,
        paid_draft_reference=normalized_draft_ref,
        booking_reference=normalized_booking,
        segment_id=normalized_segment,
        provider=normalize_non_empty_string(
            str(selected.get("provider", "")),
            field_name="provider",
        ),
        arranged_by=normalize_non_empty_string(
            str(selected.get("arranged_by", "")),
            field_name="arranged_by",
        ),
        service_status=service_status,
        assistance_type=normalize_non_empty_string(
            str(selected.get("assistance_type", "")),
            field_name="assistance_type",
        ),
        pickup_location=normalize_non_empty_string(
            str(selected.get("pickup_location", "")),
            field_name="pickup_location",
        ),
        coverage_endpoint=normalize_non_empty_string(
            str(selected.get("coverage_endpoint", "")),
            field_name="coverage_endpoint",
        ),
        traveler_action_pending=traveler_action_pending,
        booking_link_matches=booking_link_matches,
        segment_link_matches=segment_link_matches,
        pickup_coverage_matches=pickup_coverage_matches,
        endpoint_coverage_matches=endpoint_coverage_matches,
        assistance_scope_matches=assistance_scope_matches,
        coverage_overlap_status="complete" if complete_overlap else "partial_or_unresolved",
        last_updated=_optional_text(
            selected.get("last_updated"),
            field_name="last_updated",
        ),
    )


T06 = [
    get_current_datetime,
    resolve_airline_assistance_window,
    inspect_paid_mobility_intake,
    assemble_paid_mobility_draft,
    inspect_existing_assistance_status,
    reconcile_assistance_coverage,
]
