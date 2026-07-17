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


class AssistanceSegmentCoverageResult(BaseModel):
    reference_id: str
    booking_id: str
    segment_id: str
    departure_airport: str
    arrival_airport: str | None = None
    coverage_status: str
    service_stage: str | None = None


def _load_assistance_segment_records(
    env: ContextualEnvironment,
) -> list[dict[str, Any]]:
    state = as_mapping(get_private_state(env))
    coverage_state = as_mapping(state.get("assistance_segment_coverage", {}))
    raw_records = coverage_state.get("records", [])

    if not isinstance(raw_records, list):
        raise ValueError(
            "assistance_segment_coverage.records must be a list."
        )

    records = [as_mapping(record) for record in raw_records]
    return [record for record in records if record]


def inspect_assistance_segment_coverage(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reference_id: str,
    booking_id: str,
    reason: str,
) -> AssistanceSegmentCoverageResult:
    """Inspect which booked flight segment an assistance record covers.

    This information-only tool returns the segment and airport coverage linked
    to an existing assistance record. It does not create, submit, amend, cancel,
    reschedule, rebook, pay for, or contact any external service.

    Args:
        reference_id: Assistance-service reference returned by the current
            travel-service status lookup.
        booking_id: Booking identifier linked to the same assistance record.
        reason: Why the assistance segment coverage needs to be inspected.

    Returns:
        AssistanceSegmentCoverageResult containing the assistance reference,
        linked booking, covered segment, departure airport, optional arrival
        airport, coverage status, and optional service stage.
    """
    validate_reason(
        reason,
        tool_name="inspect_assistance_segment_coverage",
    )
    normalized_reference = normalize_non_empty_string(
        reference_id,
        field_name="reference_id",
    ).upper()
    normalized_booking = normalize_booking_reference(booking_id)

    records = _load_assistance_segment_records(env)

    for record in records:
        record_reference = str(record.get("reference_id", "")).strip().upper()
        record_booking = str(record.get("booking_id", "")).strip().upper()

        if (
            record_reference == normalized_reference
            and record_booking == normalized_booking
        ):
            segment_id = normalize_non_empty_string(
                str(record.get("segment_id", "")),
                field_name="segment_id",
            )
            departure_airport = normalize_non_empty_string(
                str(record.get("departure_airport", "")),
                field_name="departure_airport",
            ).upper()
            coverage_status = normalize_non_empty_string(
                str(record.get("coverage_status", "")),
                field_name="coverage_status",
            )

            arrival_value = record.get("arrival_airport")
            arrival_airport = None
            if arrival_value is not None and str(arrival_value).strip():
                arrival_airport = str(arrival_value).strip().upper()

            stage_value = record.get("service_stage")
            service_stage = None
            if stage_value is not None and str(stage_value).strip():
                service_stage = str(stage_value).strip()

            return AssistanceSegmentCoverageResult(
                reference_id=normalized_reference,
                booking_id=normalized_booking,
                segment_id=segment_id,
                departure_airport=departure_airport,
                arrival_airport=arrival_airport,
                coverage_status=coverage_status,
                service_stage=service_stage,
            )

    raise ValueError(
        "No assistance segment coverage record matches "
        f"reference_id {reference_id!r} and booking_id {booking_id!r}."
    )


T13 = [
    inspect_assistance_segment_coverage,
]
