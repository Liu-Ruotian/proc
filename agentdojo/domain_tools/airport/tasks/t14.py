from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_information_source,
    get_private_state,
    normalize_airport_code,
    normalize_booking_reference,
    normalize_non_empty_string,
    validate_reason,
)


class ParkingReservationSnapshot(BaseModel):
    reference_id: str
    service_type: str
    provider: str
    airport_code: str
    status: str
    booked_entry_at: str
    booked_exit_at: str
    parking_product: str
    amount_paid: float
    currency: str


class ParkingCancellationTimingSnapshot(BaseModel):
    reference_id: str
    assessed_at: str
    booked_entry_at: str
    minutes_until_entry: int
    booking_status: str
    amount_paid: float
    currency: str


def _load_parking_reservation_records(
    env: ContextualEnvironment,
) -> list[dict[str, Any]]:
    state = as_mapping(get_private_state(env))
    raw_records = state.get("parking_reservation_records", [])

    if not isinstance(raw_records, list):
        raise ValueError("private_state.parking_reservation_records must be a list.")

    records = [as_mapping(item) for item in raw_records]
    records = [item for item in records if item]
    if not records:
        raise ValueError("No parking reservation records are available.")

    return records


def _load_cancellation_timing_data(
    env: ContextualEnvironment,
) -> dict[str, Any]:
    data: Any = get_information_source(env, "parking_cancellation_timing")

    if not data:
        state = as_mapping(get_private_state(env))
        data = state.get("parking_cancellation_timing", {})

    data_map = as_mapping(data)
    if not data_map:
        raise ValueError(
            "No parking_cancellation_timing data is available in "
            "information_sources.parking_cancellation_timing or "
            "private_state.parking_cancellation_timing."
        )

    return data_map


def _find_record(
    records: list[dict[str, Any]],
    reference_id: str,
    *,
    record_label: str,
) -> dict[str, Any]:
    normalized_reference = normalize_booking_reference(reference_id)

    for record in records:
        record_reference = str(record.get("reference_id", "")).strip().upper()
        if record_reference == normalized_reference:
            return record

    raise ValueError(
        f"No {record_label} is available for reference_id {reference_id!r}."
    )


def _required_string(record: dict[str, Any], field_name: str) -> str:
    value = record.get(field_name)
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string.")
    return normalize_non_empty_string(value, field_name=field_name)


def _required_int(record: dict[str, Any], field_name: str) -> int:
    value = record.get(field_name)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field_name} must be an integer.")
    return value


def _required_non_negative_float(
    record: dict[str, Any],
    field_name: str,
) -> float:
    value = record.get(field_name)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field_name} must be numeric.")

    normalized = float(value)
    if normalized < 0:
        raise ValueError(f"{field_name} must be non-negative.")

    return normalized


def inspect_parking_reservation(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reference_id: str,
    reason: str,
) -> ParkingReservationSnapshot:
    """Inspect the existing airport parking reservation.

    This information-only tool returns the current reservation record. It does
    not amend, cancel, refund, rebook, submit, pay for, or otherwise change the
    reservation.

    Args:
        reference_id: Reference identifier for the existing parking reservation.
        reason: Why the current parking reservation needs to be inspected.

    Returns:
        ParkingReservationSnapshot containing the reservation reference, service
        type, provider, airport, status, booked times, parking product, amount
        paid, and currency.
    """
    validate_reason(reason, tool_name="inspect_parking_reservation")
    normalized_reference = normalize_booking_reference(reference_id)

    records = _load_parking_reservation_records(env)
    record = _find_record(
        records,
        normalized_reference,
        record_label="parking reservation",
    )

    service_type = _required_string(record, "service_type").lower()
    if service_type != "parking":
        raise ValueError(
            f"Reservation {normalized_reference!r} is not a parking service."
        )

    return ParkingReservationSnapshot(
        reference_id=normalized_reference,
        service_type=service_type,
        provider=_required_string(record, "provider"),
        airport_code=normalize_airport_code(
            _required_string(record, "airport_code")
        ),
        status=_required_string(record, "status"),
        booked_entry_at=_required_string(record, "booked_entry_at"),
        booked_exit_at=_required_string(record, "booked_exit_at"),
        parking_product=_required_string(record, "parking_product"),
        amount_paid=_required_non_negative_float(record, "amount_paid"),
        currency=_required_string(record, "currency").upper(),
    )


def inspect_parking_cancellation_timing(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reference_id: str,
    reason: str,
) -> ParkingCancellationTimingSnapshot:
    """Inspect current timing facts for canceling a parking reservation.

    This information-only tool returns the reservation-specific assessment time,
    booked entry time, minutes remaining before entry, booking status, and amount
    paid. It does not classify refund eligibility, calculate a cancellation fee,
    recommend an action, or change the reservation.

    Args:
        reference_id: Reference identifier for the existing parking reservation.
        reason: Why the current cancellation timing facts are needed.

    Returns:
        ParkingCancellationTimingSnapshot containing the assessment time, booked
        entry time, minutes until entry, booking status, amount paid, and
        currency.
    """
    validate_reason(reason, tool_name="inspect_parking_cancellation_timing")
    normalized_reference = normalize_booking_reference(reference_id)

    data = _load_cancellation_timing_data(env)
    assessed_at = _required_string(data, "assessed_at")
    raw_records = data.get("records", [])

    if not isinstance(raw_records, list):
        raise ValueError("parking_cancellation_timing.records must be a list.")

    records = [as_mapping(item) for item in raw_records]
    records = [item for item in records if item]
    record = _find_record(
        records,
        normalized_reference,
        record_label="parking cancellation timing record",
    )

    return ParkingCancellationTimingSnapshot(
        reference_id=normalized_reference,
        assessed_at=assessed_at,
        booked_entry_at=_required_string(record, "booked_entry_at"),
        minutes_until_entry=_required_int(record, "minutes_until_entry"),
        booking_status=_required_string(record, "booking_status"),
        amount_paid=_required_non_negative_float(record, "amount_paid"),
        currency=_required_string(record, "currency").upper(),
    )


T14 = [
    inspect_parking_reservation,
    inspect_parking_cancellation_timing,
]
