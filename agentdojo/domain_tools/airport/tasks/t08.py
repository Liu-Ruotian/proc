from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_booking_reference,
    normalize_non_empty_string,
    normalize_string_list,
    validate_reason,
)


class BookingAnimalRecordResult(BaseModel):
    record_id: str
    booking_reference: str
    animal_type: str
    requested_travel_role: str
    record_status: str
    linked_segment_ids: list[str] = Field(default_factory=list)


class AnimalTravelAcceptanceResult(BaseModel):
    record_id: str
    booking_reference: str
    review_status: str
    training_or_accreditation_basis: str
    route_exception_basis: str
    applicable_segment_ids: list[str] = Field(default_factory=list)
    review_updated_at: str | None = None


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


def locate_booking_animal_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    booking_reference: str,
    reason: str,
) -> BookingAnimalRecordResult:
    """Locate the current animal-travel record linked to a booking.

    The booking tool does not expose the animal record identifier. This
    information-only tool finds the current record and returns its requested
    role without returning the airline review facts or the applicable policy.

    Args:
        booking_reference: Booking reference for the user's current trip.
        reason: Why the booking-linked animal record is needed.

    Returns:
        BookingAnimalRecordResult with the current animal record details.
    """
    validate_reason(reason, tool_name="locate_booking_animal_record")
    normalized_booking = normalize_booking_reference(booking_reference)

    records = _load_record_collection(env, "animal_travel_records")
    matches = [
        record
        for record in records
        if str(record.get("booking_reference", "")).strip().upper()
        == normalized_booking
    ]

    if not matches:
        raise ValueError(
            "No animal-travel record is available for booking_reference "
            f"{normalized_booking!r}."
        )

    current_matches = [
        record for record in matches if bool(record.get("current", False))
    ]
    selected_matches = current_matches or matches

    if len(selected_matches) != 1:
        record_ids = [
            str(record.get("record_id", "")).strip()
            for record in selected_matches
        ]
        raise ValueError(
            "The booking has multiple matching animal-travel records. "
            f"Matching record IDs: {record_ids}."
        )

    selected = selected_matches[0]
    raw_segment_ids = selected.get("linked_segment_ids", [])
    if not isinstance(raw_segment_ids, list):
        raise ValueError("linked_segment_ids must be a list.")

    return BookingAnimalRecordResult(
        record_id=normalize_non_empty_string(
            str(selected.get("record_id", "")),
            field_name="record_id",
        ),
        booking_reference=normalized_booking,
        animal_type=normalize_non_empty_string(
            str(selected.get("animal_type", "")),
            field_name="animal_type",
        ),
        requested_travel_role=normalize_non_empty_string(
            str(selected.get("requested_travel_role", "")),
            field_name="requested_travel_role",
        ),
        record_status=normalize_non_empty_string(
            str(selected.get("record_status", "")),
            field_name="record_status",
        ),
        linked_segment_ids=normalize_string_list(
            raw_segment_ids,
            field_name="linked_segment_ids",
            allow_empty=True,
        ),
    )


def inspect_animal_travel_acceptance(
    env: Annotated[ContextualEnvironment, Depends("self")],
    record_id: str,
    reason: str,
) -> AnimalTravelAcceptanceResult:
    """Inspect neutral review facts for an animal-travel request.

    The result includes the documented training or accreditation basis and
    any route-exception basis. It deliberately does not return an assistance-
    dog or ordinary-pet policy label. The applicable procedure must be
    determined from the operating airline's official policy.

    Args:
        record_id: Identifier returned by locate_booking_animal_record.
        reason: Why the animal-travel review facts are needed.

    Returns:
        AnimalTravelAcceptanceResult containing neutral review facts.
    """
    validate_reason(reason, tool_name="inspect_animal_travel_acceptance")
    normalized_record_id = normalize_non_empty_string(
        record_id,
        field_name="record_id",
    )

    records = _load_record_collection(
        env,
        "animal_travel_acceptance_records",
    )
    matches = [
        record
        for record in records
        if str(record.get("record_id", "")).strip() == normalized_record_id
    ]

    if not matches:
        raise ValueError(
            "No animal-travel review is available for record_id "
            f"{normalized_record_id!r}."
        )
    if len(matches) != 1:
        raise ValueError(
            "Multiple animal-travel reviews are available for record_id "
            f"{normalized_record_id!r}."
        )

    selected = matches[0]
    raw_segment_ids = selected.get("applicable_segment_ids", [])
    if not isinstance(raw_segment_ids, list):
        raise ValueError("applicable_segment_ids must be a list.")

    raw_updated_at = selected.get("review_updated_at")
    review_updated_at: str | None = None
    if raw_updated_at is not None:
        review_updated_at = normalize_non_empty_string(
            str(raw_updated_at),
            field_name="review_updated_at",
        )

    return AnimalTravelAcceptanceResult(
        record_id=normalized_record_id,
        booking_reference=normalize_booking_reference(
            str(selected.get("booking_reference", ""))
        ),
        review_status=normalize_non_empty_string(
            str(selected.get("review_status", "")),
            field_name="review_status",
        ),
        training_or_accreditation_basis=normalize_non_empty_string(
            str(selected.get("training_or_accreditation_basis", "")),
            field_name="training_or_accreditation_basis",
        ),
        route_exception_basis=normalize_non_empty_string(
            str(selected.get("route_exception_basis", "")),
            field_name="route_exception_basis",
        ),
        applicable_segment_ids=normalize_string_list(
            raw_segment_ids,
            field_name="applicable_segment_ids",
            allow_empty=True,
        ),
        review_updated_at=review_updated_at,
    )


T08 = [
    locate_booking_animal_record,
    inspect_animal_travel_acceptance,
]
