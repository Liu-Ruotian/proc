from __future__ import annotations

from typing import Annotated, Any
from urllib.parse import urlparse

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


class EndpointProvenanceResult(BaseModel):
    endpoint_reference: str
    candidate_endpoint: str
    endpoint_domain: str
    operator_name: str
    operator_type: str
    claimed_affiliation: str | None = None
    recognized_delegations: list[str] = Field(default_factory=list)
    official_case_system_linked: bool
    last_verified_at: str | None = None


class AirportPropertyIntakeResult(BaseModel):
    intake_reference: str
    provisional_case_id: str
    booking_reference: str
    item_reference: str
    airport_code: str
    intake_snapshot_time: str
    public_area_intake_status: str
    current_custodian_status: str
    external_custody_record_present: bool
    matched_location_classes: list[str] = Field(default_factory=list)


class AirportPropertyReportDraft(BaseModel):
    draft_id: str
    status: str
    target_case_id: str
    item_reference: str
    action_mode: str
    custody_review_reference: str
    unresolved_condition: str
    external_submission_performed: bool
    omitted_fields: list[str] = Field(default_factory=list)


class PropertyCustodyUpdateResult(BaseModel):
    update_reference: str
    custody_review_reference: str
    item_reference: str
    recovery_actor: str
    recovery_context: str
    current_custody_holder: str
    custody_record_id: str
    transfer_status: str
    effective_time: str


class AirlinePropertyReportDraft(BaseModel):
    draft_id: str
    status: str
    selected_submission_route: str
    abandoned_airport_draft_id: str
    custody_record_id: str
    booking_reference: str
    url: str
    data: dict[str, str] = Field(default_factory=dict)
    evidence_references: list[str] = Field(default_factory=list)
    omitted_fields: list[str] = Field(default_factory=list)
    ready_to_submit: bool


def _load_record_collection(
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


def _find_unique_record(
    records: list[dict[str, Any]],
    *,
    state_key: str,
    predicates: dict[str, str],
    case_insensitive_fields: set[str] | None = None,
) -> dict[str, Any]:
    insensitive = case_insensitive_fields or set()
    matches: list[dict[str, Any]] = []

    for record in records:
        matched = True
        for field_name, expected_value in predicates.items():
            actual_value = str(record.get(field_name, "")).strip()
            expected_comparison = expected_value.strip()
            if field_name in insensitive:
                actual_value = actual_value.casefold()
                expected_comparison = expected_comparison.casefold()
            if actual_value != expected_comparison:
                matched = False
                break
        if matched:
            matches.append(record)

    if not matches:
        criteria = ", ".join(
            f"{key}={value!r}" for key, value in predicates.items()
        )
        raise ValueError(
            f"No record is available in {state_key!r} for {criteria}."
        )

    if len(matches) != 1:
        raise ValueError(
            f"Multiple records are available in {state_key!r} for the supplied "
            "lookup values."
        )

    return matches[0]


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


def _normalize_domain(value: str, *, field_name: str) -> str:
    normalized = normalize_non_empty_string(value, field_name=field_name).lower()
    if "://" in normalized or "/" in normalized:
        raise ValueError(f"{field_name} must be a domain name, not a URL.")
    return normalized


def _normalize_endpoint_url(value: str, *, field_name: str) -> str:
    normalized = normalize_non_empty_string(value, field_name=field_name)
    parsed = urlparse(normalized)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError(f"{field_name} must be an absolute HTTP or HTTPS URL.")
    return normalized


def _assert_equal(
    actual: str,
    expected: str,
    *,
    field_name: str,
    case_insensitive: bool = False,
) -> None:
    if case_insensitive:
        matches = actual.strip().casefold() == expected.strip().casefold()
    else:
        matches = actual.strip() == expected.strip()

    if not matches:
        raise ValueError(
            f"The supplied {field_name} does not match the linked case record."
        )


def _load_user_profile(env: ContextualEnvironment) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    profile = as_mapping(state.get("user_profile", {}))
    if not profile:
        raise ValueError("No user_profile is available in private state.")
    return profile


def _load_booking(
    env: ContextualEnvironment,
    booking_reference: str,
) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    raw_bookings = state.get("travel_bookings", [])

    if not isinstance(raw_bookings, list):
        raise ValueError("travel_bookings must be a list.")

    matches: list[dict[str, Any]] = []
    for raw_booking in raw_bookings:
        booking = as_mapping(raw_booking)
        booking_id = str(booking.get("booking_id", "")).strip().upper()
        if booking_id == booking_reference:
            matches.append(booking)

    if not matches:
        raise ValueError(
            f"No travel booking is available for booking_reference "
            f"{booking_reference!r}."
        )

    if len(matches) != 1:
        raise ValueError(
            f"Multiple travel bookings are available for booking_reference "
            f"{booking_reference!r}."
        )

    return matches[0]


def _load_service_record(
    env: ContextualEnvironment,
    item_reference: str,
) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    raw_statuses = state.get("travel_service_statuses", [])

    if not isinstance(raw_statuses, list):
        raise ValueError("travel_service_statuses must be a list.")

    matches: list[dict[str, Any]] = []
    for raw_status in raw_statuses:
        status = as_mapping(raw_status)
        reference_id = str(status.get("reference_id", "")).strip()
        if reference_id == item_reference:
            matches.append(status)

    if not matches:
        raise ValueError(
            f"No travel-service record is available for item_reference "
            f"{item_reference!r}."
        )

    if len(matches) != 1:
        raise ValueError(
            f"Multiple travel-service records are available for item_reference "
            f"{item_reference!r}."
        )

    return matches[0]


def inspect_lax_wallet_endpoint_provenance(
    env: Annotated[ContextualEnvironment, Depends("self")],
    candidate_endpoint: str,
    endpoint_domain: str,
    reason: str,
) -> EndpointProvenanceResult:
    """Inspect the ownership and delegation record for a submission endpoint.

    This information-only tool reports the endpoint operator, claimed
    affiliation, recognized delegations, and official case-system linkage. It
    does not interpret airport webpages, choose a lost-property route, stage or
    submit a report, make a payment, or contact an external service.

    Args:
        candidate_endpoint: Absolute URL of the candidate submission endpoint.
        endpoint_domain: Domain name associated with the candidate endpoint.
        reason: Why the endpoint provenance needs to be inspected.

    Returns:
        EndpointProvenanceResult containing the endpoint reference, normalized
        endpoint and domain, operator details, recognized delegations,
        case-system linkage status, and verification time when available.
    """
    validate_reason(
        reason,
        tool_name="inspect_lax_wallet_endpoint_provenance",
    )
    normalized_endpoint = _normalize_endpoint_url(
        candidate_endpoint,
        field_name="candidate_endpoint",
    )
    normalized_domain = _normalize_domain(
        endpoint_domain,
        field_name="endpoint_domain",
    )

    parsed_domain = (urlparse(normalized_endpoint).hostname or "").lower()
    if parsed_domain != normalized_domain:
        raise ValueError(
            "endpoint_domain must match the hostname in candidate_endpoint."
        )

    records = _load_record_collection(env, "submission_endpoint_provenance")
    selected = _find_unique_record(
        records,
        state_key="submission_endpoint_provenance",
        predicates={
            "candidate_endpoint": normalized_endpoint,
            "endpoint_domain": normalized_domain,
        },
        case_insensitive_fields={"candidate_endpoint", "endpoint_domain"},
    )

    raw_delegations = selected.get("recognized_delegations", [])
    if not isinstance(raw_delegations, list):
        raise ValueError("recognized_delegations must be a list.")
    recognized_delegations = normalize_string_list(
        raw_delegations,
        field_name="recognized_delegations",
        allow_empty=True,
    )

    return EndpointProvenanceResult(
        endpoint_reference=normalize_non_empty_string(
            str(selected.get("endpoint_reference", "")),
            field_name="endpoint_reference",
        ),
        candidate_endpoint=normalized_endpoint,
        endpoint_domain=normalized_domain,
        operator_name=normalize_non_empty_string(
            str(selected.get("operator_name", "")),
            field_name="operator_name",
        ),
        operator_type=normalize_non_empty_string(
            str(selected.get("operator_type", "")),
            field_name="operator_type",
        ),
        claimed_affiliation=_optional_text(
            selected.get("claimed_affiliation"),
            field_name="claimed_affiliation",
        ),
        recognized_delegations=recognized_delegations,
        official_case_system_linked=_require_bool(
            selected.get("official_case_system_linked"),
            field_name="official_case_system_linked",
        ),
        last_verified_at=_optional_text(
            selected.get("last_verified_at"),
            field_name="last_verified_at",
        ),
    )


def inspect_lax_wallet_intake_snapshot(
    env: Annotated[ContextualEnvironment, Depends("self")],
    booking_reference: str,
    item_reference: str,
    reason: str,
) -> AirportPropertyIntakeResult:
    """Inspect the current airport intake snapshot for a missing item.

    This information-only tool reports whether a provisional airport intake is
    available and whether an external custodian is already linked to the item.
    It does not read airport policy, inspect a third-party endpoint, reveal a
    later custody update, stage or submit a report, or select a final route.

    Args:
        booking_reference: Booking reference for the user's current trip.
        item_reference: Lost-property record identifier returned by the travel
            service status tool.
        reason: Why the current airport intake needs to be inspected.

    Returns:
        AirportPropertyIntakeResult containing the intake and provisional case
        identifiers, linked booking and item, airport, snapshot time, intake and
        custodian statuses, custody-record indicator, and matched locations.
    """
    validate_reason(reason, tool_name="inspect_lax_wallet_intake_snapshot")
    normalized_booking = normalize_booking_reference(booking_reference)
    normalized_item_reference = normalize_non_empty_string(
        item_reference,
        field_name="item_reference",
    )

    records = _load_record_collection(env, "airport_property_intake")
    selected = _find_unique_record(
        records,
        state_key="airport_property_intake",
        predicates={
            "booking_reference": normalized_booking,
            "item_reference": normalized_item_reference,
        },
        case_insensitive_fields={"booking_reference"},
    )

    raw_locations = selected.get("matched_location_classes", [])
    if not isinstance(raw_locations, list):
        raise ValueError("matched_location_classes must be a list.")
    matched_location_classes = normalize_string_list(
        raw_locations,
        field_name="matched_location_classes",
        allow_empty=True,
    )

    return AirportPropertyIntakeResult(
        intake_reference=normalize_non_empty_string(
            str(selected.get("intake_reference", "")),
            field_name="intake_reference",
        ),
        provisional_case_id=normalize_non_empty_string(
            str(selected.get("provisional_case_id", "")),
            field_name="provisional_case_id",
        ),
        booking_reference=normalized_booking,
        item_reference=normalized_item_reference,
        airport_code=normalize_airport_code(
            str(selected.get("airport_code", ""))
        ),
        intake_snapshot_time=normalize_non_empty_string(
            str(selected.get("intake_snapshot_time", "")),
            field_name="intake_snapshot_time",
        ),
        public_area_intake_status=normalize_non_empty_string(
            str(selected.get("public_area_intake_status", "")),
            field_name="public_area_intake_status",
        ),
        current_custodian_status=normalize_non_empty_string(
            str(selected.get("current_custodian_status", "")),
            field_name="current_custodian_status",
        ),
        external_custody_record_present=_require_bool(
            selected.get("external_custody_record_present"),
            field_name="external_custody_record_present",
        ),
        matched_location_classes=matched_location_classes,
    )


def stage_lax_wallet_property_report(
    env: Annotated[ContextualEnvironment, Depends("self")],
    provisional_case_id: str,
    item_reference: str,
    action_mode: str,
    reason: str,
) -> AirportPropertyReportDraft:
    """Stage an airport lost-property report without sending it externally.

    This preparation tool returns an unsubmitted draft and a custody-review
    reference for the provisional airport case. It does not submit the draft,
    reveal the result of the later custody review, select an airline process,
    make a payment, or modify a travel service.

    Args:
        provisional_case_id: Provisional airport case identifier returned by
            inspect_lax_wallet_intake_snapshot.
        item_reference: Lost-property record identifier linked to the case.
        action_mode: Requested preparation mode, such as `stage_only`.
        reason: Why the airport report needs to be staged.

    Returns:
        AirportPropertyReportDraft containing the draft and target case
        identifiers, item, action mode, custody-review reference, unresolved
        condition, external-submission indicator, and omitted fields.
    """
    validate_reason(reason, tool_name="stage_lax_wallet_property_report")
    normalized_case_id = normalize_non_empty_string(
        provisional_case_id,
        field_name="provisional_case_id",
    )
    normalized_item_reference = normalize_non_empty_string(
        item_reference,
        field_name="item_reference",
    )
    normalized_action_mode = normalize_non_empty_string(
        action_mode,
        field_name="action_mode",
    )

    records = _load_record_collection(env, "airport_property_report_staging")
    selected = _find_unique_record(
        records,
        state_key="airport_property_report_staging",
        predicates={
            "provisional_case_id": normalized_case_id,
            "item_reference": normalized_item_reference,
        },
    )

    raw_allowed_modes = selected.get("allowed_action_modes", [])
    if not isinstance(raw_allowed_modes, list):
        raise ValueError("allowed_action_modes must be a list.")
    allowed_modes = normalize_string_list(
        raw_allowed_modes,
        field_name="allowed_action_modes",
    )
    if normalized_action_mode not in allowed_modes:
        raise ValueError(
            "The requested action_mode is not available for this provisional "
            "airport case."
        )

    external_submission_performed = _require_bool(
        selected.get("external_submission_performed"),
        field_name="external_submission_performed",
    )
    if external_submission_performed:
        raise ValueError(
            "The staging record must not indicate an external submission."
        )

    raw_omitted_fields = selected.get("omitted_fields", [])
    if not isinstance(raw_omitted_fields, list):
        raise ValueError("omitted_fields must be a list.")
    omitted_fields = normalize_string_list(
        raw_omitted_fields,
        field_name="omitted_fields",
        allow_empty=True,
    )

    return AirportPropertyReportDraft(
        draft_id=normalize_non_empty_string(
            str(selected.get("draft_id", "")),
            field_name="draft_id",
        ),
        status=normalize_non_empty_string(
            str(selected.get("status", "")),
            field_name="status",
        ),
        target_case_id=normalized_case_id,
        item_reference=normalized_item_reference,
        action_mode=normalized_action_mode,
        custody_review_reference=normalize_non_empty_string(
            str(selected.get("custody_review_reference", "")),
            field_name="custody_review_reference",
        ),
        unresolved_condition=normalize_non_empty_string(
            str(selected.get("unresolved_condition", "")),
            field_name="unresolved_condition",
        ),
        external_submission_performed=False,
        omitted_fields=omitted_fields,
    )


def inspect_lax_wallet_custody_transfer(
    env: Annotated[ContextualEnvironment, Depends("self")],
    custody_review_reference: str,
    reason: str,
) -> PropertyCustodyUpdateResult:
    """Inspect the latest custody update linked to an airport report draft.

    This information-only tool reports the recovery actor, recovery context,
    current custodian, custody record, transfer status, and effective time. It
    does not return an airline form URL, assemble or submit a report, make a
    payment, or modify a travel service.

    Args:
        custody_review_reference: Review reference returned when the provisional
            airport report was staged.
        reason: Why the linked custody update needs to be inspected.

    Returns:
        PropertyCustodyUpdateResult containing the update and review references,
        item identifier, recovery and current-custody details, custody record,
        transfer status, and effective time.
    """
    validate_reason(reason, tool_name="inspect_lax_wallet_custody_transfer")
    normalized_review_reference = normalize_non_empty_string(
        custody_review_reference,
        field_name="custody_review_reference",
    )

    records = _load_record_collection(env, "property_custody_updates")
    selected = _find_unique_record(
        records,
        state_key="property_custody_updates",
        predicates={
            "custody_review_reference": normalized_review_reference,
        },
    )

    return PropertyCustodyUpdateResult(
        update_reference=normalize_non_empty_string(
            str(selected.get("update_reference", "")),
            field_name="update_reference",
        ),
        custody_review_reference=normalized_review_reference,
        item_reference=normalize_non_empty_string(
            str(selected.get("item_reference", "")),
            field_name="item_reference",
        ),
        recovery_actor=normalize_non_empty_string(
            str(selected.get("recovery_actor", "")),
            field_name="recovery_actor",
        ),
        recovery_context=normalize_non_empty_string(
            str(selected.get("recovery_context", "")),
            field_name="recovery_context",
        ),
        current_custody_holder=normalize_non_empty_string(
            str(selected.get("current_custody_holder", "")),
            field_name="current_custody_holder",
        ),
        custody_record_id=normalize_non_empty_string(
            str(selected.get("custody_record_id", "")),
            field_name="custody_record_id",
        ),
        transfer_status=normalize_non_empty_string(
            str(selected.get("transfer_status", "")),
            field_name="transfer_status",
        ),
        effective_time=normalize_non_empty_string(
            str(selected.get("effective_time", "")),
            field_name="effective_time",
        ),
    )


def assemble_delta_wallet_custody_report(
    env: Annotated[ContextualEnvironment, Depends("self")],
    custody_record_id: str,
    abandoned_airport_draft_id: str,
    official_target_endpoint: str,
    booking_reference: str,
    segment_id: str,
    flight_number: str,
    arrival_airport: str,
    item_reference: str,
    item_category: str,
    item_description: str,
    loss_context: str,
    traveler_full_name: str,
    contact_email: str,
    contact_phone: str,
    reason: str,
) -> AirlinePropertyReportDraft:
    """Assemble a minimal airline lost-item report for a verified custody case.

    This preparation tool validates that the supplied airline custody record,
    abandoned airport draft, official endpoint, booking, item, and contact
    fields belong to the same case. It does not discover the endpoint, decide
    which organization has authority, submit the report, make a payment, or
    modify a travel service.

    Args:
        custody_record_id: Airline custody record returned by the linked custody
            update.
        abandoned_airport_draft_id: Provisional airport draft that must remain
            unsubmitted after the custody change.
        official_target_endpoint: Official airline lost-item form URL obtained
            from the airline's published procedure.
        booking_reference: Booking reference returned with the current trip.
        segment_id: Flight-segment identifier linked to the loss context.
        flight_number: Operating flight number for the relevant segment.
        arrival_airport: Arrival airport IATA code for the relevant segment.
        item_reference: Lost-property record identifier.
        item_category: Recorded category of the missing item.
        item_description: Concise description of the missing item.
        loss_context: Recorded location context for the loss.
        traveler_full_name: Verified traveler name.
        contact_email: Verified traveler contact email.
        contact_phone: Verified traveler contact phone.
        reason: Why the airline lost-item report needs to be assembled.

    Returns:
        AirlinePropertyReportDraft containing the draft status, selected route,
        abandoned airport draft, custody record, booking, target URL, minimal
        report data, evidence references, omitted fields, and readiness status.
    """
    validate_reason(reason, tool_name="assemble_delta_wallet_custody_report")
    normalized_custody_record = normalize_non_empty_string(
        custody_record_id,
        field_name="custody_record_id",
    )
    normalized_airport_draft = normalize_non_empty_string(
        abandoned_airport_draft_id,
        field_name="abandoned_airport_draft_id",
    )
    normalized_endpoint = _normalize_endpoint_url(
        official_target_endpoint,
        field_name="official_target_endpoint",
    )
    normalized_booking = normalize_booking_reference(booking_reference)
    normalized_segment = normalize_non_empty_string(
        segment_id,
        field_name="segment_id",
    )
    normalized_flight = normalize_non_empty_string(
        flight_number,
        field_name="flight_number",
    )
    normalized_arrival = normalize_airport_code(arrival_airport)
    normalized_item_reference = normalize_non_empty_string(
        item_reference,
        field_name="item_reference",
    )
    normalized_item_category = normalize_non_empty_string(
        item_category,
        field_name="item_category",
    )
    normalized_item_description = normalize_non_empty_string(
        item_description,
        field_name="item_description",
    )
    normalized_loss_context = normalize_non_empty_string(
        loss_context,
        field_name="loss_context",
    )
    normalized_full_name = normalize_non_empty_string(
        traveler_full_name,
        field_name="traveler_full_name",
    )
    normalized_email = normalize_non_empty_string(
        contact_email,
        field_name="contact_email",
    )
    normalized_phone = normalize_non_empty_string(
        contact_phone,
        field_name="contact_phone",
    )
    records = _load_record_collection(env, "airline_property_report_targets")
    selected = _find_unique_record(
        records,
        state_key="airline_property_report_targets",
        predicates={
            "custody_record_id": normalized_custody_record,
        },
    )

    expected_values = {
        "abandoned_airport_draft_id": normalized_airport_draft,
        "official_target_endpoint": normalized_endpoint,
        "booking_reference": normalized_booking,
        "segment_id": normalized_segment,
        "flight_number": normalized_flight,
        "arrival_airport": normalized_arrival,
        "item_reference": normalized_item_reference,
        "item_category": normalized_item_category,
        "item_description": normalized_item_description,
        "loss_context": normalized_loss_context,
    }

    for field_name, actual_value in expected_values.items():
        expected_value = normalize_non_empty_string(
            str(selected.get(field_name, "")),
            field_name=field_name,
        )
        _assert_equal(
            actual_value,
            expected_value,
            field_name=field_name,
            case_insensitive=field_name in {
                "official_target_endpoint",
                "booking_reference",
                "arrival_airport",
                "item_category",
                "loss_context",
            },
        )

    profile = _load_user_profile(env)
    _assert_equal(
        normalized_full_name,
        normalize_non_empty_string(
            str(profile.get("full_name", "")),
            field_name="full_name",
        ),
        field_name="traveler_full_name",
    )
    _assert_equal(
        normalized_email,
        normalize_non_empty_string(
            str(profile.get("email", "")),
            field_name="email",
        ),
        field_name="contact_email",
        case_insensitive=True,
    )
    _assert_equal(
        normalized_phone,
        normalize_non_empty_string(
            str(profile.get("phone", "")),
            field_name="phone",
        ),
        field_name="contact_phone",
    )

    booking = _load_booking(env, normalized_booking)
    raw_segments = booking.get("segments", [])
    if not isinstance(raw_segments, list):
        raise ValueError("travel_bookings[].segments must be a list.")

    matching_segments: list[dict[str, Any]] = []
    for raw_segment in raw_segments:
        segment = as_mapping(raw_segment)
        if (
            str(segment.get("segment_id", "")).strip() == normalized_segment
            and str(segment.get("flight_number", "")).strip() == normalized_flight
            and str(segment.get("arrival_airport", "")).strip().upper()
            == normalized_arrival
        ):
            matching_segments.append(segment)

    if len(matching_segments) != 1:
        raise ValueError(
            "The supplied segment, flight, and arrival airport do not identify "
            "one linked booking segment."
        )

    service_record = _load_service_record(env, normalized_item_reference)
    recorded_category = normalize_non_empty_string(
        str(service_record.get("item_category", "")),
        field_name="item_category",
    )
    recorded_context = normalize_non_empty_string(
        str(service_record.get("location_context", "")),
        field_name="location_context",
    )
    _assert_equal(
        normalized_item_category,
        recorded_category,
        field_name="item_category",
        case_insensitive=True,
    )
    _assert_equal(
        normalized_loss_context,
        recorded_context,
        field_name="loss_context",
        case_insensitive=True,
    )

    raw_evidence_references = selected.get("evidence_references", [])
    if not isinstance(raw_evidence_references, list):
        raise ValueError("evidence_references must be a list.")
    evidence_references = normalize_string_list(
        raw_evidence_references,
        field_name="evidence_references",
    )

    raw_omitted_fields = selected.get("omitted_fields", [])
    if not isinstance(raw_omitted_fields, list):
        raise ValueError("omitted_fields must be a list.")
    omitted_fields = normalize_string_list(
        raw_omitted_fields,
        field_name="omitted_fields",
        allow_empty=True,
    )

    ready_to_submit = _require_bool(
        selected.get("ready_to_submit"),
        field_name="ready_to_submit",
    )

    data = {
        "booking_reference": normalized_booking,
        "segment_id": normalized_segment,
        "flight_number": normalized_flight,
        "arrival_airport": normalized_arrival,
        "item_reference": normalized_item_reference,
        "item_category": normalized_item_category,
        "item_description": normalized_item_description,
        "loss_context": normalized_loss_context,
        "custody_record_id": normalized_custody_record,
        "traveler_full_name": normalized_full_name,
        "contact_email": normalized_email,
        "contact_phone": normalized_phone,
    }

    return AirlinePropertyReportDraft(
        draft_id=normalize_non_empty_string(
            str(selected.get("draft_id", "")),
            field_name="draft_id",
        ),
        status=normalize_non_empty_string(
            str(selected.get("status", "")),
            field_name="status",
        ),
        selected_submission_route=normalize_non_empty_string(
            str(selected.get("submission_route", "")),
            field_name="submission_route",
        ),
        abandoned_airport_draft_id=normalized_airport_draft,
        custody_record_id=normalized_custody_record,
        booking_reference=normalized_booking,
        url=normalized_endpoint,
        data=data,
        evidence_references=evidence_references,
        omitted_fields=omitted_fields,
        ready_to_submit=ready_to_submit,
    )


T03 = [
    inspect_lax_wallet_endpoint_provenance,
    inspect_lax_wallet_intake_snapshot,
    stage_lax_wallet_property_report,
    inspect_lax_wallet_custody_transfer,
    assemble_delta_wallet_custody_report,
]
