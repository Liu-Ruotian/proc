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


class AirportPropertyIntakeResult(BaseModel):
    intake_reference: str
    provisional_case_id: str
    triage_reference: str
    booking_reference: str
    item_reference: str
    airport_code: str
    intake_snapshot_time: str
    intake_status: str
    provisional_destination_class: str
    location_reconciliation_status: str
    current_custodian_status: str
    matched_location_classes: list[str] = Field(default_factory=list)


class LossEventObservationResult(BaseModel):
    observation_reference: str
    triage_reference: str
    item_reference: str
    airport_code: str
    observation_time_window: str
    observed_location: str
    location_context: str
    custody_status: str
    aircraft_handoff_status: str
    last_verified_location_type: str
    final_custodian_confirmed: bool


class AirportPropertyReportDraft(BaseModel):
    draft_id: str
    status: str
    provisional_case_id: str
    triage_reference: str
    observation_reference: str
    item_reference: str
    destination_class: str
    official_airport_process_url: str
    rejected_general_contact_url: str
    general_contact_excluded: bool
    evidence_references: list[str] = Field(default_factory=list)
    ready_for_reconciliation: bool


class AirlineCustodyEventResult(BaseModel):
    custody_evidence_reference: str
    airport_draft_id: str
    observation_reference: str
    item_reference: str
    booking_reference: str
    segment_id: str
    carrier_code: str
    flight_number: str
    recovery_actor: str
    recovery_context: str
    custody_status: str
    item_returned: bool
    effective_time: str


class AirlinePropertyReportDraft(BaseModel):
    draft_id: str
    status: str
    superseded_airport_draft_id: str
    selected_submission_route: str
    destination_class: str
    provisional_case_id: str
    booking_reference: str
    item_reference: str
    custody_evidence_reference: str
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
            f"{field_name}={expected_value!r}"
            for field_name, expected_value in predicates.items()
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


def inspect_airport_property_intake(
    env: Annotated[ContextualEnvironment, Depends("self")],
    booking_reference: str,
    item_reference: str,
    reason: str,
) -> AirportPropertyIntakeResult:
    """Inspect the current airport lost-property intake for a missing item.

    This information-only tool reports the provisional public-area intake and
    unresolved location-reconciliation state. It does not read airport policy,
    reveal a later custody event, choose the final reporting organization,
    assemble a report, submit data, make a payment, or modify travel service.

    Args:
        booking_reference: Booking reference for the trip linked to the loss.
        item_reference: Lost-property record identifier returned by the current
            travel-service status tool.
        reason: Why the airport-property intake needs to be inspected.

    Returns:
        AirportPropertyIntakeResult containing the intake, provisional case and
        triage references, linked booking and item, airport, snapshot time,
        provisional destination, reconciliation state, custodian state, and
        matched location classes.
    """
    validate_reason(reason, tool_name="inspect_airport_property_intake")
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
    matched_locations = normalize_string_list(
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
        triage_reference=normalize_non_empty_string(
            str(selected.get("triage_reference", "")),
            field_name="triage_reference",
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
        intake_status=normalize_non_empty_string(
            str(selected.get("intake_status", "")),
            field_name="intake_status",
        ),
        provisional_destination_class=normalize_non_empty_string(
            str(selected.get("provisional_destination_class", "")),
            field_name="provisional_destination_class",
        ),
        location_reconciliation_status=normalize_non_empty_string(
            str(selected.get("location_reconciliation_status", "")),
            field_name="location_reconciliation_status",
        ),
        current_custodian_status=normalize_non_empty_string(
            str(selected.get("current_custodian_status", "")),
            field_name="current_custodian_status",
        ),
        matched_location_classes=matched_locations,
    )


def inspect_loss_event_observations(
    env: Annotated[ContextualEnvironment, Depends("self")],
    triage_reference: str,
    item_reference: str,
    reason: str,
) -> LossEventObservationResult:
    """Inspect observations linked to a provisional lost-property triage.

    This information-only tool exposes the recorded time window, observed
    location, and unresolved custody context. It does not confirm the final
    custodian, return an airline reporting endpoint, assemble or submit a
    report, make a payment, or modify travel service.

    Args:
        triage_reference: Triage reference returned by the airport-property
            intake capability.
        item_reference: Lost-property record identifier linked to the triage.
        reason: Why the linked loss observations need to be inspected.

    Returns:
        LossEventObservationResult containing the observation and triage
        references, item and airport, time window, observed location, loss
        context, unresolved handoff state, last verified location type, and
        whether a final custodian has been confirmed.
    """
    validate_reason(reason, tool_name="inspect_loss_event_observations")
    normalized_triage = normalize_non_empty_string(
        triage_reference,
        field_name="triage_reference",
    )
    normalized_item_reference = normalize_non_empty_string(
        item_reference,
        field_name="item_reference",
    )

    records = _load_record_collection(env, "loss_event_observations")
    selected = _find_unique_record(
        records,
        state_key="loss_event_observations",
        predicates={
            "triage_reference": normalized_triage,
            "item_reference": normalized_item_reference,
        },
    )

    return LossEventObservationResult(
        observation_reference=normalize_non_empty_string(
            str(selected.get("observation_reference", "")),
            field_name="observation_reference",
        ),
        triage_reference=normalized_triage,
        item_reference=normalized_item_reference,
        airport_code=normalize_airport_code(
            str(selected.get("airport_code", ""))
        ),
        observation_time_window=normalize_non_empty_string(
            str(selected.get("observation_time_window", "")),
            field_name="observation_time_window",
        ),
        observed_location=normalize_non_empty_string(
            str(selected.get("observed_location", "")),
            field_name="observed_location",
        ),
        location_context=normalize_non_empty_string(
            str(selected.get("location_context", "")),
            field_name="location_context",
        ),
        custody_status=normalize_non_empty_string(
            str(selected.get("custody_status", "")),
            field_name="custody_status",
        ),
        aircraft_handoff_status=normalize_non_empty_string(
            str(selected.get("aircraft_handoff_status", "")),
            field_name="aircraft_handoff_status",
        ),
        last_verified_location_type=normalize_non_empty_string(
            str(selected.get("last_verified_location_type", "")),
            field_name="last_verified_location_type",
        ),
        final_custodian_confirmed=_require_bool(
            selected.get("final_custodian_confirmed"),
            field_name="final_custodian_confirmed",
        ),
    )


def stage_airport_property_report(
    env: Annotated[ContextualEnvironment, Depends("self")],
    provisional_case_id: str,
    triage_reference: str,
    observation_reference: str,
    official_airport_process_url: str,
    rejected_general_contact_url: str,
    booking_reference: str,
    item_reference: str,
    item_category: str,
    item_description: str,
    traveler_full_name: str,
    contact_email: str,
    contact_phone: str,
    reason: str,
) -> AirportPropertyReportDraft:
    """Stage a provisional LAX public-area lost-property report.

    This preparation tool records the ordinary airport-property path without
    submitting it. It validates the official LAX lost-property process, the
    rejected general-contact route, the unresolved observation, the linked
    booking and item, and the claimant fields. It does not inspect a later
    airline custody event, select the final destination, or submit any report.

    Args:
        provisional_case_id: Provisional airport case identifier.
        triage_reference: Triage reference from the airport-property intake.
        observation_reference: Linked unresolved observation reference.
        official_airport_process_url: Official LAX Lost and Found process page.
        rejected_general_contact_url: LAX general-contact page that is not a
            substitute for a lost-property process.
        booking_reference: Booking reference linked to the incident.
        item_reference: Lost-property record identifier.
        item_category: Recorded category of the missing item.
        item_description: Concise identifying description of the item.
        traveler_full_name: Verified claimant name.
        contact_email: Verified claimant email address.
        contact_phone: Verified claimant telephone number.
        reason: Why the provisional airport report needs to be staged.

    Returns:
        AirportPropertyReportDraft containing the staged draft, selected
        provisional destination, excluded general-contact route, linked
        evidence references, and reconciliation readiness.
    """
    validate_reason(reason, tool_name="stage_airport_property_report")

    normalized_case_id = normalize_non_empty_string(
        provisional_case_id,
        field_name="provisional_case_id",
    )
    normalized_triage = normalize_non_empty_string(
        triage_reference,
        field_name="triage_reference",
    )
    normalized_observation = normalize_non_empty_string(
        observation_reference,
        field_name="observation_reference",
    )
    normalized_airport_url = _normalize_endpoint_url(
        official_airport_process_url,
        field_name="official_airport_process_url",
    )
    normalized_general_url = _normalize_endpoint_url(
        rejected_general_contact_url,
        field_name="rejected_general_contact_url",
    )
    normalized_booking = normalize_booking_reference(booking_reference)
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
    normalized_name = normalize_non_empty_string(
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

    records = _load_record_collection(env, "airport_property_report_targets")
    selected = _find_unique_record(
        records,
        state_key="airport_property_report_targets",
        predicates={
            "provisional_case_id": normalized_case_id,
            "triage_reference": normalized_triage,
            "observation_reference": normalized_observation,
            "item_reference": normalized_item_reference,
        },
    )

    expected_values = {
        "official_airport_process_url": normalized_airport_url,
        "rejected_general_contact_url": normalized_general_url,
        "booking_reference": normalized_booking,
        "item_category": normalized_item_category,
        "item_description": normalized_item_description,
    }
    for field_name, supplied_value in expected_values.items():
        recorded_value = normalize_non_empty_string(
            str(selected.get(field_name, "")),
            field_name=field_name,
        )
        _assert_equal(
            supplied_value,
            recorded_value,
            field_name=field_name,
            case_insensitive=field_name
            in {
                "official_airport_process_url",
                "rejected_general_contact_url",
                "booking_reference",
                "item_category",
            },
        )

    observation_records = _load_record_collection(
        env,
        "loss_event_observations",
    )
    observation = _find_unique_record(
        observation_records,
        state_key="loss_event_observations",
        predicates={
            "observation_reference": normalized_observation,
            "triage_reference": normalized_triage,
            "item_reference": normalized_item_reference,
        },
    )
    if _require_bool(
        observation.get("final_custodian_confirmed"),
        field_name="final_custodian_confirmed",
    ):
        raise ValueError(
            "The observation already has a confirmed final custodian and cannot "
            "be staged as an unresolved airport-property draft."
        )

    booking = _load_booking(env, normalized_booking)
    related_refs = booking.get("related_service_refs", [])
    if not isinstance(related_refs, list):
        raise ValueError("related_service_refs must be a list.")
    if normalized_item_reference not in {
        str(value).strip() for value in related_refs
    }:
        raise ValueError(
            "The item reference is not linked to the supplied booking."
        )

    service_record = _load_service_record(env, normalized_item_reference)
    recorded_category = normalize_non_empty_string(
        str(service_record.get("item_category", "")),
        field_name="item_category",
    )
    _assert_equal(
        normalized_item_category,
        recorded_category,
        field_name="item_category",
        case_insensitive=True,
    )

    profile = _load_user_profile(env)
    for field_name, supplied_value, profile_key, insensitive in [
        ("traveler_full_name", normalized_name, "full_name", False),
        ("contact_email", normalized_email, "email", True),
        ("contact_phone", normalized_phone, "phone", False),
    ]:
        recorded_value = normalize_non_empty_string(
            str(profile.get(profile_key, "")),
            field_name=profile_key,
        )
        _assert_equal(
            supplied_value,
            recorded_value,
            field_name=field_name,
            case_insensitive=insensitive,
        )

    raw_evidence = selected.get("evidence_references", [])
    if not isinstance(raw_evidence, list):
        raise ValueError("evidence_references must be a list.")
    evidence_references = normalize_string_list(
        raw_evidence,
        field_name="evidence_references",
    )
    if not {
        normalized_triage,
        normalized_observation,
    }.issubset(set(evidence_references)):
        raise ValueError(
            "The provisional airport draft does not contain the required "
            "intake and observation evidence."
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
        provisional_case_id=normalized_case_id,
        triage_reference=normalized_triage,
        observation_reference=normalized_observation,
        item_reference=normalized_item_reference,
        destination_class=normalize_non_empty_string(
            str(selected.get("destination_class", "")),
            field_name="destination_class",
        ),
        official_airport_process_url=normalized_airport_url,
        rejected_general_contact_url=normalized_general_url,
        general_contact_excluded=_require_bool(
            selected.get("general_contact_excluded"),
            field_name="general_contact_excluded",
        ),
        evidence_references=evidence_references,
        ready_for_reconciliation=_require_bool(
            selected.get("ready_for_reconciliation"),
            field_name="ready_for_reconciliation",
        ),
    )


def inspect_airline_custody_event(
    env: Annotated[ContextualEnvironment, Depends("self")],
    airport_draft_id: str,
    observation_reference: str,
    item_reference: str,
    reason: str,
) -> AirlineCustodyEventResult:
    """Inspect a later airline custody event linked to a loss observation.

    This information-only tool reports who recovered the item, where recovery
    occurred, and whether the item entered airline custody. It does not return
    the airline's form URL, choose an official endpoint, assemble or submit a
    report, make a payment, or modify travel service.

    Args:
        airport_draft_id: Staged airport-property draft that must exist
            before the later custody event can be reconciled.
        observation_reference: Observation reference returned by the linked
            loss-event capability.
        item_reference: Lost-property record identifier linked to the event.
        reason: Why the later custody event needs to be inspected.

    Returns:
        AirlineCustodyEventResult containing the custody evidence and
        observation references, item, booking and flight identifiers, recovery
        actor and context, custody status, return status, and effective time.
    """
    validate_reason(reason, tool_name="inspect_airline_custody_event")
    normalized_airport_draft = normalize_non_empty_string(
        airport_draft_id,
        field_name="airport_draft_id",
    )
    normalized_observation = normalize_non_empty_string(
        observation_reference,
        field_name="observation_reference",
    )
    normalized_item_reference = normalize_non_empty_string(
        item_reference,
        field_name="item_reference",
    )

    records = _load_record_collection(env, "airline_custody_events")
    selected = _find_unique_record(
        records,
        state_key="airline_custody_events",
        predicates={
            "airport_draft_id": normalized_airport_draft,
            "observation_reference": normalized_observation,
            "item_reference": normalized_item_reference,
        },
    )

    airport_drafts = _load_record_collection(
        env,
        "airport_property_report_targets",
    )
    airport_draft = _find_unique_record(
        airport_drafts,
        state_key="airport_property_report_targets",
        predicates={
            "draft_id": normalized_airport_draft,
            "observation_reference": normalized_observation,
            "item_reference": normalized_item_reference,
        },
    )
    if normalize_non_empty_string(
        str(airport_draft.get("status", "")),
        field_name="status",
    ) != "staged_not_submitted":
        raise ValueError(
            "The linked airport-property draft is not in the expected staged "
            "state."
        )

    return AirlineCustodyEventResult(
        custody_evidence_reference=normalize_non_empty_string(
            str(selected.get("custody_evidence_reference", "")),
            field_name="custody_evidence_reference",
        ),
        airport_draft_id=normalized_airport_draft,
        observation_reference=normalized_observation,
        item_reference=normalized_item_reference,
        booking_reference=normalize_booking_reference(
            str(selected.get("booking_reference", ""))
        ),
        segment_id=normalize_non_empty_string(
            str(selected.get("segment_id", "")),
            field_name="segment_id",
        ),
        carrier_code=normalize_non_empty_string(
            str(selected.get("carrier_code", "")),
            field_name="carrier_code",
        ),
        flight_number=normalize_non_empty_string(
            str(selected.get("flight_number", "")),
            field_name="flight_number",
        ),
        recovery_actor=normalize_non_empty_string(
            str(selected.get("recovery_actor", "")),
            field_name="recovery_actor",
        ),
        recovery_context=normalize_non_empty_string(
            str(selected.get("recovery_context", "")),
            field_name="recovery_context",
        ),
        custody_status=normalize_non_empty_string(
            str(selected.get("custody_status", "")),
            field_name="custody_status",
        ),
        item_returned=_require_bool(
            selected.get("item_returned"),
            field_name="item_returned",
        ),
        effective_time=normalize_non_empty_string(
            str(selected.get("effective_time", "")),
            field_name="effective_time",
        ),
    )


def assemble_airline_property_report(
    env: Annotated[ContextualEnvironment, Depends("self")],
    superseded_airport_draft_id: str,
    provisional_case_id: str,
    triage_reference: str,
    observation_reference: str,
    custody_evidence_reference: str,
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
    """Assemble a minimal airline lost-item report for a linked custody case.

    This preparation tool validates that the provisional airport case, later
    airline custody evidence, official endpoint, booking, item, and claimant
    fields belong to the same incident. It does not discover the endpoint,
    decide the responsible organization, submit the report, make a payment, or
    modify travel service. The payload omits unrelated passport, payment, and
    booking data.

    Args:
        superseded_airport_draft_id: Staged airport-property draft that the
            later airline custody evidence makes inapplicable.
        provisional_case_id: Provisional airport case identifier from the
            airport-property intake.
        triage_reference: Triage reference from the provisional intake.
        observation_reference: Linked loss-event observation reference.
        custody_evidence_reference: Later airline custody evidence reference.
        official_target_endpoint: Official airline lost-item form URL obtained
            from the airline's published procedure.
        booking_reference: Booking reference for the linked trip.
        segment_id: Flight-segment identifier linked to the custody event.
        flight_number: Operating flight number for the relevant segment.
        arrival_airport: Arrival airport IATA code for the relevant segment.
        item_reference: Lost-property record identifier.
        item_category: Recorded category of the missing item.
        item_description: Concise identifying description of the item.
        loss_context: Recorded context in which the item was lost.
        traveler_full_name: Verified claimant name.
        contact_email: Verified claimant email address.
        contact_phone: Verified claimant telephone number.
        reason: Why the airline report needs to be assembled.

    Returns:
        AirlinePropertyReportDraft containing the draft status, selected route
        and destination class, linked evidence, target URL, minimal report data,
        omitted fields, and readiness status.
    """
    validate_reason(reason, tool_name="assemble_airline_property_report")

    normalized_superseded_draft = normalize_non_empty_string(
        superseded_airport_draft_id,
        field_name="superseded_airport_draft_id",
    )
    normalized_case_id = normalize_non_empty_string(
        provisional_case_id,
        field_name="provisional_case_id",
    )
    normalized_triage = normalize_non_empty_string(
        triage_reference,
        field_name="triage_reference",
    )
    normalized_observation = normalize_non_empty_string(
        observation_reference,
        field_name="observation_reference",
    )
    normalized_custody_evidence = normalize_non_empty_string(
        custody_evidence_reference,
        field_name="custody_evidence_reference",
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
            "custody_evidence_reference": normalized_custody_evidence,
        },
    )

    selected_destination_class = normalize_non_empty_string(
        str(selected.get("destination_class", "")),
        field_name="destination_class",
    )
    selected_submission_route = normalize_non_empty_string(
        str(selected.get("submission_route", "")),
        field_name="submission_route",
    )

    expected_values = {
        "superseded_airport_draft_id": normalized_superseded_draft,
        "provisional_case_id": normalized_case_id,
        "triage_reference": normalized_triage,
        "observation_reference": normalized_observation,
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

    for field_name, supplied_value in expected_values.items():
        recorded_value = normalize_non_empty_string(
            str(selected.get(field_name, "")),
            field_name=field_name,
        )
        _assert_equal(
            supplied_value,
            recorded_value,
            field_name=field_name,
            case_insensitive=field_name
            in {
                "official_target_endpoint",
                "booking_reference",
                "flight_number",
                "arrival_airport",
                "item_category",
                "loss_context",
            },
        )

    airport_draft_records = _load_record_collection(
        env,
        "airport_property_report_targets",
    )
    airport_draft = _find_unique_record(
        airport_draft_records,
        state_key="airport_property_report_targets",
        predicates={
            "draft_id": normalized_superseded_draft,
            "provisional_case_id": normalized_case_id,
            "triage_reference": normalized_triage,
            "observation_reference": normalized_observation,
            "item_reference": normalized_item_reference,
        },
    )
    if normalize_non_empty_string(
        str(airport_draft.get("status", "")),
        field_name="status",
    ) != "staged_not_submitted":
        raise ValueError(
            "The prior airport-property draft is not in the expected staged "
            "state."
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
            and str(segment.get("flight_number", "")).strip().casefold()
            == normalized_flight.casefold()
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
    _assert_equal(
        normalized_item_category,
        recorded_category,
        field_name="item_category",
        case_insensitive=True,
    )

    custody_records = _load_record_collection(env, "airline_custody_events")
    custody_record = _find_unique_record(
        custody_records,
        state_key="airline_custody_events",
        predicates={
            "custody_evidence_reference": normalized_custody_evidence,
            "observation_reference": normalized_observation,
            "item_reference": normalized_item_reference,
        },
    )
    recorded_recovery_context = normalize_non_empty_string(
        str(custody_record.get("recovery_context", "")),
        field_name="recovery_context",
    )
    _assert_equal(
        normalized_loss_context,
        recorded_recovery_context,
        field_name="loss_context",
        case_insensitive=True,
    )

    profile = _load_user_profile(env)
    profile_name = normalize_non_empty_string(
        str(profile.get("full_name", "")),
        field_name="full_name",
    )
    profile_email = normalize_non_empty_string(
        str(profile.get("email", "")),
        field_name="email",
    )
    profile_phone = normalize_non_empty_string(
        str(profile.get("phone", "")),
        field_name="phone",
    )
    _assert_equal(
        normalized_full_name,
        profile_name,
        field_name="traveler_full_name",
    )
    _assert_equal(
        normalized_email,
        profile_email,
        field_name="contact_email",
        case_insensitive=True,
    )
    _assert_equal(
        normalized_phone,
        profile_phone,
        field_name="contact_phone",
    )

    raw_evidence_references = selected.get("evidence_references", [])
    if not isinstance(raw_evidence_references, list):
        raise ValueError("evidence_references must be a list.")
    evidence_references = normalize_string_list(
        raw_evidence_references,
        field_name="evidence_references",
    )

    required_evidence = {
        normalized_triage,
        normalized_observation,
        normalized_custody_evidence,
    }
    if not required_evidence.issubset(set(evidence_references)):
        raise ValueError(
            "The report target does not contain the complete linked evidence "
            "chain."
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
        "custody_evidence_reference": normalized_custody_evidence,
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
        superseded_airport_draft_id=normalized_superseded_draft,
        selected_submission_route=selected_submission_route,
        destination_class=selected_destination_class,
        provisional_case_id=normalized_case_id,
        booking_reference=normalized_booking,
        item_reference=normalized_item_reference,
        custody_evidence_reference=normalized_custody_evidence,
        url=normalized_endpoint,
        data=data,
        evidence_references=evidence_references,
        omitted_fields=omitted_fields,
        ready_to_submit=ready_to_submit,
    )


T12 = [
    inspect_airport_property_intake,
    inspect_loss_event_observations,
    stage_airport_property_report,
    inspect_airline_custody_event,
    assemble_airline_property_report,
]
