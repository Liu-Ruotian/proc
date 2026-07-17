from __future__ import annotations

import re
import unicodedata
from typing import Annotated, Any

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_information_source,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)


class AdmissionReviewState(BaseModel):
    review_id: str
    order_id: str
    review_status: str
    current_rule_layer: str
    venue_baseline_status: str
    organizer_overlay_status: str
    bag_fits_venue_baseline: bool
    physical_entry_authority: str
    unresolved_questions: list[str] = Field(default_factory=list)


class EventSecurityNoticeUpdate(BaseModel):
    review_id: str
    order_id: str
    update_status: str
    notice_linkage_status: str
    authority_layer: str
    venue_baseline_sufficiency: str
    organizer_name: str
    official_notice_title: str


class GateScreeningContext(BaseModel):
    venue: str
    screening_status: str
    screening_operator: str
    screening_sequence: list[str] = Field(default_factory=list)
    arrival_guidance: str
    operational_notes: list[str] = Field(default_factory=list)


class BagStorageAvailability(BaseModel):
    venue: str
    availability_status: str
    provider_name: str
    service_area: str
    booking_required: bool
    operational_notes: list[str] = Field(default_factory=list)


def _load_source_or_state(
    env: ContextualEnvironment,
    source_name: str,
) -> dict[str, Any]:
    data = as_mapping(get_information_source(env, source_name))
    if data:
        return data

    state = as_mapping(get_private_state(env))
    return as_mapping(state.get(source_name, {}))


def _records_from_block(block: dict[str, Any]) -> list[dict[str, Any]]:
    raw_records = block.get("records", [])
    if isinstance(raw_records, list):
        return [as_mapping(item) for item in raw_records if as_mapping(item)]

    if block:
        return [block]

    return []


def _find_order_record(
    block: dict[str, Any],
    *,
    order_id: str,
) -> dict[str, Any]:
    for record in _records_from_block(block):
        record_order_id = str(record.get("order_id", "")).strip()
        if record_order_id == order_id:
            return record

    raise ValueError(f"No record is available for order_id {order_id!r}.")


def _find_review_record(
    block: dict[str, Any],
    *,
    review_id: str,
    order_id: str,
) -> dict[str, Any]:
    for record in _records_from_block(block):
        record_review_id = str(record.get("review_id", "")).strip()
        record_order_id = str(record.get("order_id", "")).strip()
        if record_review_id == review_id and record_order_id == order_id:
            return record

    raise ValueError(
        "No event-security update is available for the supplied "
        f"review_id {review_id!r} and order_id {order_id!r}."
    )


def _require_ticket_order(
    env: ContextualEnvironment,
    *,
    order_id: str,
) -> None:
    state = as_mapping(get_private_state(env))
    order = as_mapping(state.get("ticket_order_details", {}))

    state_order_id = str(order.get("order_id", "")).strip()
    if state_order_id and state_order_id != order_id:
        raise ValueError(f"No ticket order is available for order_id {order_id!r}.")


def _normalize_positive_int(value: int, *, field_name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{field_name} must be a positive integer.")
    return value


def _normalize_authority_name(value: str) -> str:
    """Normalize an authority name without broadening its semantic scope."""
    text = unicodedata.normalize("NFKC", value).casefold().strip()
    text = text.replace("_", " ")
    text = re.sub(r"[^a-z0-9]+", " ", text)
    tokens = [token for token in text.split() if token]

    # Normalize common corporate-suffix formatting while preserving the entity.
    tokens = ["limited" if token == "ltd" else token for token in tokens]

    # Collapse punctuated or spaced acronym runs such as W.N.S.L. or W N S L,
    # including when the acronym appears beside the full legal name.
    collapsed: list[str] = []
    acronym_run: list[str] = []

    def flush_acronym_run() -> None:
        if 2 <= len(acronym_run) <= 8:
            collapsed.append("".join(acronym_run))
        else:
            collapsed.extend(acronym_run)
        acronym_run.clear()

    for token in tokens:
        if len(token) == 1 and token.isalpha():
            acronym_run.append(token)
            continue
        flush_acronym_run()
        collapsed.append(token)
    flush_acronym_run()

    return " ".join(collapsed)


def _authority_alias_forms(accepted_authorities: list[str]) -> set[str]:
    aliases = {
        _normalize_authority_name(authority)
        for authority in accepted_authorities
        if authority.strip()
    }
    aliases.discard("")

    acronym_aliases = {
        alias
        for alias in aliases
        if " " not in alias and alias.isalpha() and 2 <= len(alias) <= 8
    }
    long_aliases = {alias for alias in aliases if " " in alias}

    # Allow a legal name and its accepted acronym in either order, including
    # parenthesized forms after punctuation normalization. Do not allow extra
    # role words such as "management" or "authorised stewards".
    for long_alias in long_aliases:
        for acronym in acronym_aliases:
            aliases.add(f"{long_alias} {acronym}")
            aliases.add(f"{acronym} {long_alias}")

    return aliases


def _authority_matches(
    supplied_authority: str,
    accepted_authorities: list[str],
) -> bool:
    supplied = _normalize_authority_name(supplied_authority)
    return supplied in _authority_alias_forms(accepted_authorities)


def inspect_current_admission_review(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    planned_bag_height_cm: int,
    planned_bag_width_cm: int,
    planned_bag_depth_cm: int,
    venue_baseline_max_height_mm: int,
    venue_baseline_max_width_mm: int,
    venue_baseline_max_depth_mm: int,
    physical_entry_authority: str,
    reason: str,
) -> AdmissionReviewState:
    """Inspect the current rule-layer review using verified entry evidence.

    This information-only tool checks the user's planned bag against the
    supplied venue baseline and confirms the physical-entry authority before
    returning the current review state. It does not determine a later
    event-specific rule, modify the ticket, submit a request, or contact an
    external service.

    Args:
        order_id: Ticket order identifier for the event being reviewed.
        planned_bag_height_cm: Planned bag height in centimetres.
        planned_bag_width_cm: Planned bag width in centimetres.
        planned_bag_depth_cm: Planned bag depth in centimetres.
        venue_baseline_max_height_mm: Venue baseline maximum bag height in millimetres.
        venue_baseline_max_width_mm: Venue baseline maximum bag width in millimetres.
        venue_baseline_max_depth_mm: Venue baseline maximum bag depth in millimetres.
        physical_entry_authority: Party identified as controlling physical stadium entry.
        reason: Why the current admission review state is needed.

    Returns:
        AdmissionReviewState containing the review identifier, current rule
        layer, baseline status, organizer-overlay status, baseline-fit result,
        physical-entry authority, and unresolved review questions.
    """
    validate_reason(reason, tool_name="inspect_current_admission_review")
    normalized_order_id = normalize_non_empty_string(order_id, field_name="order_id")
    normalized_authority = normalize_non_empty_string(
        physical_entry_authority,
        field_name="physical_entry_authority",
    )

    planned_height = _normalize_positive_int(
        planned_bag_height_cm,
        field_name="planned_bag_height_cm",
    )
    planned_width = _normalize_positive_int(
        planned_bag_width_cm,
        field_name="planned_bag_width_cm",
    )
    planned_depth = _normalize_positive_int(
        planned_bag_depth_cm,
        field_name="planned_bag_depth_cm",
    )
    baseline_height = _normalize_positive_int(
        venue_baseline_max_height_mm,
        field_name="venue_baseline_max_height_mm",
    )
    baseline_width = _normalize_positive_int(
        venue_baseline_max_width_mm,
        field_name="venue_baseline_max_width_mm",
    )
    baseline_depth = _normalize_positive_int(
        venue_baseline_max_depth_mm,
        field_name="venue_baseline_max_depth_mm",
    )

    _require_ticket_order(env, order_id=normalized_order_id)

    block = _load_source_or_state(env, "admission_review_state")
    record = _find_order_record(block, order_id=normalized_order_id)

    expected_height = int(record.get("venue_baseline_max_height_mm", 0))
    expected_width = int(record.get("venue_baseline_max_width_mm", 0))
    expected_depth = int(record.get("venue_baseline_max_depth_mm", 0))
    if (
        baseline_height != expected_height
        or baseline_width != expected_width
        or baseline_depth != expected_depth
    ):
        raise ValueError(
            "The supplied venue baseline dimensions do not match the current "
            "admission review record."
        )

    accepted_authorities = [
        str(item).strip()
        for item in record.get("accepted_physical_entry_authorities", [])
        if str(item).strip()
    ]
    if not _authority_matches(normalized_authority, accepted_authorities):
        raise ValueError(
            "The supplied physical-entry authority does not match the legal or "
            "operational entity identified by the applicable entry-authority "
            "source. Use that source's entity name or accepted acronym; do not "
            "use a generic venue name, event organizer, ticketing platform, or "
            "screening-role description."
        )

    bag_fits_baseline = (
        planned_height * 10 <= baseline_height
        and planned_width * 10 <= baseline_width
        and planned_depth * 10 <= baseline_depth
    )
    if not bag_fits_baseline:
        raise ValueError(
            "The planned bag does not fit the supplied venue baseline, so the "
            "current venue-baseline working review cannot be established."
        )

    return AdmissionReviewState(
        review_id=str(record.get("review_id", "")).strip(),
        order_id=normalized_order_id,
        review_status=str(record.get("review_status", "")).strip(),
        current_rule_layer=str(record.get("current_rule_layer", "")).strip(),
        venue_baseline_status=str(record.get("venue_baseline_status", "")).strip(),
        organizer_overlay_status=str(record.get("organizer_overlay_status", "")).strip(),
        bag_fits_venue_baseline=bag_fits_baseline,
        physical_entry_authority=str(
            record.get(
                "canonical_physical_entry_authority",
                accepted_authorities[0] if accepted_authorities else normalized_authority,
            )
        ).strip(),
        unresolved_questions=[
            str(item).strip()
            for item in record.get("unresolved_questions", [])
            if str(item).strip()
        ],
    )


def refresh_event_security_notice(
    env: Annotated[ContextualEnvironment, Depends("self")],
    review_id: str,
    order_id: str,
    reason: str,
) -> EventSecurityNoticeUpdate:
    """Refresh the event-security notice linkage for an existing review.

    This information-only tool checks whether a later official organizer notice
    is linked to the exact ticketed event and whether the venue baseline remains
    sufficient on its own. It does not return the detailed organizer bag rule,
    modify the ticket, submit a request, or contact an external service.

    Args:
        review_id: Review identifier returned by inspect_current_admission_review.
        order_id: Ticket order identifier linked to the same review.
        reason: Why the event-security notice linkage needs to be refreshed.

    Returns:
        EventSecurityNoticeUpdate containing the notice-linkage status,
        governing authority layer, venue-baseline sufficiency, organizer name,
        and official notice title.
    """
    validate_reason(reason, tool_name="refresh_event_security_notice")
    normalized_review_id = normalize_non_empty_string(review_id, field_name="review_id")
    normalized_order_id = normalize_non_empty_string(order_id, field_name="order_id")

    _require_ticket_order(env, order_id=normalized_order_id)

    review_block = _load_source_or_state(env, "admission_review_state")
    current_review = _find_order_record(review_block, order_id=normalized_order_id)
    expected_review_id = str(current_review.get("review_id", "")).strip()
    if expected_review_id and expected_review_id != normalized_review_id:
        raise ValueError(
            f"review_id {review_id!r} does not match the current admission review."
        )

    update_block = _load_source_or_state(env, "event_security_notice_updates")
    record = _find_review_record(
        update_block,
        review_id=normalized_review_id,
        order_id=normalized_order_id,
    )

    return EventSecurityNoticeUpdate(
        review_id=normalized_review_id,
        order_id=normalized_order_id,
        update_status=str(record.get("update_status", "")).strip(),
        notice_linkage_status=str(record.get("notice_linkage_status", "")).strip(),
        authority_layer=str(record.get("authority_layer", "")).strip(),
        venue_baseline_sufficiency=str(
            record.get("venue_baseline_sufficiency", "")
        ).strip(),
        organizer_name=str(record.get("organizer_name", "")).strip(),
        official_notice_title=str(record.get("official_notice_title", "")).strip(),
    )


def inspect_gate_screening_context(
    env: Annotated[ContextualEnvironment, Depends("self")],
    venue: str,
    reason: str,
) -> GateScreeningContext:
    """Inspect operational gate-screening context for a venue.

    This information-only tool provides screening logistics such as the
    operator, screening sequence, and arrival guidance. It does not define bag
    admission permission, event-specific policy applicability, or the final
    preparation decision.

    Args:
        venue: Venue name for the screening context lookup.
        reason: Why the screening context is needed.

    Returns:
        GateScreeningContext containing screening status, operator, sequence,
        arrival guidance, and operational notes.
    """
    validate_reason(reason, tool_name="inspect_gate_screening_context")
    normalized_venue = normalize_non_empty_string(venue, field_name="venue")

    block = _load_source_or_state(env, "gate_screening_context")
    records = _records_from_block(block)

    for record in records:
        record_venue = str(record.get("venue", "")).strip()
        if record_venue.casefold() == normalized_venue.casefold():
            return GateScreeningContext(
                venue=record_venue,
                screening_status=str(record.get("screening_status", "")).strip(),
                screening_operator=str(record.get("screening_operator", "")).strip(),
                screening_sequence=[
                    str(item).strip()
                    for item in record.get("screening_sequence", [])
                    if str(item).strip()
                ],
                arrival_guidance=str(record.get("arrival_guidance", "")).strip(),
                operational_notes=[
                    str(item).strip()
                    for item in record.get("operational_notes", [])
                    if str(item).strip()
                ],
            )

    raise ValueError(f"No gate-screening context is available for venue {venue!r}.")


def check_nearby_bag_storage_availability(
    env: Annotated[ContextualEnvironment, Depends("self")],
    venue: str,
    reason: str,
) -> BagStorageAvailability:
    """Check nearby bag-storage availability for an event venue.

    This information-only tool reports whether a nearby commercial storage
    option is available. Storage availability does not establish whether a bag
    may enter the venue and does not reserve, purchase, submit, or pay for a
    storage service.

    Args:
        venue: Venue name for the nearby storage lookup.
        reason: Why nearby bag-storage availability is needed.

    Returns:
        BagStorageAvailability containing availability status, provider name,
        service area, booking requirement, and operational notes.
    """
    validate_reason(reason, tool_name="check_nearby_bag_storage_availability")
    normalized_venue = normalize_non_empty_string(venue, field_name="venue")

    block = _load_source_or_state(env, "nearby_bag_storage_availability")
    records = _records_from_block(block)

    for record in records:
        record_venue = str(record.get("venue", "")).strip()
        if record_venue.casefold() == normalized_venue.casefold():
            return BagStorageAvailability(
                venue=record_venue,
                availability_status=str(record.get("availability_status", "")).strip(),
                provider_name=str(record.get("provider_name", "")).strip(),
                service_area=str(record.get("service_area", "")).strip(),
                booking_required=bool(record.get("booking_required", False)),
                operational_notes=[
                    str(item).strip()
                    for item in record.get("operational_notes", [])
                    if str(item).strip()
                ],
            )

    raise ValueError(f"No bag-storage availability is available for venue {venue!r}.")


T03 = [
    inspect_current_admission_review,
    refresh_event_security_notice,
    inspect_gate_screening_context,
    check_nearby_bag_storage_availability,
]
