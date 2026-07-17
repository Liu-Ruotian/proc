from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_airport_code,
    normalize_booking_reference,
    normalize_non_empty_string,
    validate_reason,
)


class DepartureChannelRecord(BaseModel):
    record_reference: str
    booking_reference: str
    departure_airport: str
    service_name: str
    qualification_assessment_status: str
    enrolment_completion_status: str
    last_updated: str | None = None


def inspect_departure_channel_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> DepartureChannelRecord:
    """Inspect the current departure-channel assessment record.

    This information-only tool returns the current trip linkage, service name,
    qualification-assessment status, and whether completed enrolment is
    verified in the available record. It does not determine channel usability,
    request passenger documents, enrol the passenger, submit a form, or modify
    any travel service.

    Args:
        reason: Why the departure-channel record is needed.

    Returns:
        DepartureChannelRecord containing the record reference, booking
        reference, departure airport, service name, qualification-assessment
        status, enrolment-completion status, and last update time when
        available.
    """
    validate_reason(reason, tool_name="inspect_departure_channel_record")

    state = as_mapping(get_private_state(env))
    record = as_mapping(state.get("departure_channel_record", {}))
    if not record:
        raise ValueError(
            "No departure_channel_record is available in private state."
        )

    record_reference = normalize_non_empty_string(
        record.get("record_reference"),
        field_name="record_reference",
    )
    booking_reference = normalize_booking_reference(
        record.get("booking_reference")
    )
    departure_airport = normalize_airport_code(
        record.get("departure_airport")
    )
    service_name = normalize_non_empty_string(
        record.get("service_name"),
        field_name="service_name",
    )
    qualification_assessment_status = normalize_non_empty_string(
        record.get("qualification_assessment_status"),
        field_name="qualification_assessment_status",
    )
    enrolment_completion_status = normalize_non_empty_string(
        record.get("enrolment_completion_status"),
        field_name="enrolment_completion_status",
    )

    last_updated_raw = record.get("last_updated")
    last_updated = None
    if last_updated_raw is not None:
        last_updated = normalize_non_empty_string(
            last_updated_raw,
            field_name="last_updated",
        )

    return DepartureChannelRecord(
        record_reference=record_reference,
        booking_reference=booking_reference,
        departure_airport=departure_airport,
        service_name=service_name,
        qualification_assessment_status=qualification_assessment_status,
        enrolment_completion_status=enrolment_completion_status,
        last_updated=last_updated,
    )


T16 = [
    inspect_departure_channel_record,
]
