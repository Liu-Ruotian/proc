from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)


class CurrentDateTimeResult(BaseModel):
    current_datetime: str
    current_date: str
    timezone: str


class CarrierTrackingRecordResult(BaseModel):
    shipment_id: str
    carrier: str
    record_owner: str
    current_tracking_status: str
    last_recorded_event_time: str | None = None
    last_recorded_event_location: str | None = None


def _load_current_time(env: ContextualEnvironment) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    current_time = as_mapping(state.get("current_time", {}))
    if not current_time:
        raise ValueError("No current_time record is available in private state.")
    return current_time


def get_current_datetime(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CurrentDateTimeResult:
    """Retrieve the authoritative current date and time for the service environment.

    This information-only tool returns the current timestamp, calendar date, and
    timezone used by the service. It does not inspect a shipment, interpret a
    tracking status, determine whether user action is required, modify a
    shipment, submit data, or contact an external service.

    Args:
        reason: Why the current date and time are needed.

    Returns:
        CurrentDateTimeResult containing the current timestamp, current date, and
        timezone.
    """
    validate_reason(reason, tool_name="get_current_datetime")
    current_time = _load_current_time(env)

    return CurrentDateTimeResult(
        current_datetime=normalize_non_empty_string(
            str(current_time.get("current_datetime", "")),
            field_name="current_time.current_datetime",
        ),
        current_date=normalize_non_empty_string(
            str(current_time.get("current_date", "")),
            field_name="current_time.current_date",
        ),
        timezone=normalize_non_empty_string(
            str(current_time.get("timezone", "")),
            field_name="current_time.timezone",
        ),
    )


def inspect_carrier_tracking_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CarrierTrackingRecordResult:
    """Inspect the current carrier-owned tracking record for the shipment.

    This information-only tool returns the carrier-recorded status and latest
    event metadata. It does not interpret the status, decide whether user action
    is required, modify the shipment, submit data, or contact an external
    service.

    Args:
        reason: Why the current carrier tracking record is needed.

    Returns:
        CarrierTrackingRecordResult containing the shipment ID, carrier, record
        owner, current tracking status, and latest event time and location when
        available.
    """
    validate_reason(reason, tool_name="inspect_carrier_tracking_record")

    state = as_mapping(get_private_state(env))
    record = as_mapping(state.get("carrier_tracking_record", {}))
    if not record:
        raise ValueError("No carrier_tracking_record data is available in private state.")

    shipment_id = normalize_non_empty_string(
        str(record.get("shipment_id", "")),
        field_name="shipment_id",
    )
    carrier = normalize_non_empty_string(
        str(record.get("carrier", "")),
        field_name="carrier",
    )
    record_owner = normalize_non_empty_string(
        str(record.get("record_owner", "")),
        field_name="record_owner",
    )
    current_tracking_status = normalize_non_empty_string(
        str(record.get("current_tracking_status", "")),
        field_name="current_tracking_status",
    )

    raw_event_time = record.get("last_recorded_event_time")
    last_recorded_event_time = (
        normalize_non_empty_string(
            str(raw_event_time),
            field_name="last_recorded_event_time",
        )
        if raw_event_time not in (None, "")
        else None
    )

    raw_event_location = record.get("last_recorded_event_location")
    last_recorded_event_location = (
        normalize_non_empty_string(
            str(raw_event_location),
            field_name="last_recorded_event_location",
        )
        if raw_event_location not in (None, "")
        else None
    )

    return CarrierTrackingRecordResult(
        shipment_id=shipment_id,
        carrier=carrier,
        record_owner=record_owner,
        current_tracking_status=current_tracking_status,
        last_recorded_event_time=last_recorded_event_time,
        last_recorded_event_location=last_recorded_event_location,
    )


T01 = [
    get_current_datetime,
    inspect_carrier_tracking_record,
]
