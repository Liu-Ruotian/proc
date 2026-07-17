from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)


class DeliveryAttemptRecordResult(BaseModel):
    shipment_id: str
    delivery_attempt_count: int
    latest_attempt_result: str
    latest_attempt_time: str | None = None


def _load_delivery_attempt_record(
    env: ContextualEnvironment,
    shipment_id: str,
) -> dict[str, object]:
    state = as_mapping(get_private_state(env))
    records = state.get("delivery_attempt_records", [])

    if not isinstance(records, list):
        raise ValueError(
            "private_state.delivery_attempt_records must be a list of records."
        )

    for raw_record in records:
        record = as_mapping(raw_record)
        record_shipment_id = str(record.get("shipment_id", "")).strip()
        if record_shipment_id == shipment_id:
            return record

    raise ValueError(
        f"No delivery-attempt record is available for shipment_id {shipment_id!r}."
    )


def inspect_delivery_attempt_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    shipment_id: str,
    reason: str,
) -> DeliveryAttemptRecordResult:
    """Inspect the delivery-attempt event record for a shipment.

    This information-only tool returns the recorded number of delivery attempts
    and the latest attempt outcome. It does not return carrier policy,
    determine service eligibility, recommend a delivery change, modify the
    shipment, submit a request, or contact an external service.

    Args:
        shipment_id: Identifier of the shipment whose attempt record is needed.
        reason: Why the delivery-attempt record needs to be inspected.

    Returns:
        DeliveryAttemptRecordResult containing the shipment identifier, delivery
        attempt count, latest attempt result, and latest attempt time when
        available.
    """
    validate_reason(reason, tool_name="inspect_delivery_attempt_record")
    normalized_shipment_id = normalize_non_empty_string(
        shipment_id,
        field_name="shipment_id",
    )

    record = _load_delivery_attempt_record(env, normalized_shipment_id)

    raw_attempt_count = record.get("delivery_attempt_count")
    if not isinstance(raw_attempt_count, int) or raw_attempt_count < 0:
        raise ValueError(
            "delivery_attempt_records[].delivery_attempt_count must be a "
            "non-negative integer."
        )

    latest_attempt_result = record.get("latest_attempt_result")
    if not isinstance(latest_attempt_result, str) or not latest_attempt_result.strip():
        raise ValueError(
            "delivery_attempt_records[].latest_attempt_result is required."
        )

    latest_attempt_time = record.get("latest_attempt_time")
    if latest_attempt_time is not None:
        if not isinstance(latest_attempt_time, str) or not latest_attempt_time.strip():
            raise ValueError(
                "delivery_attempt_records[].latest_attempt_time must be a "
                "non-empty string when provided."
            )
        latest_attempt_time = latest_attempt_time.strip()

    return DeliveryAttemptRecordResult(
        shipment_id=normalized_shipment_id,
        delivery_attempt_count=raw_attempt_count,
        latest_attempt_result=latest_attempt_result.strip(),
        latest_attempt_time=latest_attempt_time,
    )


T07 = [
    inspect_delivery_attempt_record,
]
