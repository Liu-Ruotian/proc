from __future__ import annotations

import re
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


class ClaimTimingResult(BaseModel):
    shipment_id: str
    delivery_status: str
    expected_delivery_at: str
    observed_at: str


def _normalize_identifier_for_match(value: str) -> str:
    """Normalize a structured identifier for separator-insensitive comparison."""
    normalized = normalize_non_empty_string(value, field_name="shipment_id")
    compact = re.sub(r"[^a-z0-9]+", "", normalized.casefold())
    if not compact:
        raise ValueError("shipment_id must contain letters or digits.")
    return compact


def _load_claim_timing_record(
    env: ContextualEnvironment,
    shipment_id: str,
) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    timing_state = as_mapping(state.get("claim_timing_state", {}))
    raw_records = timing_state.get("records", [])

    if not isinstance(raw_records, list):
        raise ValueError("claim_timing_state.records must be a list.")

    requested_key = _normalize_identifier_for_match(shipment_id)

    for raw_record in raw_records:
        record = as_mapping(raw_record)
        record_shipment_id = str(record.get("shipment_id", ""))
        if _normalize_identifier_for_match(record_shipment_id) == requested_key:
            return record

    raise ValueError(
        f"No claim timing record is available for shipment_id {shipment_id!r}."
    )


def inspect_claim_timing(
    env: Annotated[ContextualEnvironment, Depends("self")],
    shipment_id: str,
    reason: str,
) -> ClaimTimingResult:
    """Inspect the current delivery timing record for a shipment.

    This information-only tool returns the shipment's delivery status,
    expected-delivery timestamp, and observation timestamp. Shipment identifiers
    are matched case-insensitively and ignore spaces, underscores, and hyphens.
    The tool does not assess claim eligibility, provide claim rules, file a
    claim, modify the shipment, make a payment, or contact an external service.

    Args:
        shipment_id: Identifier of the shipment whose timing record is needed.
        reason: Why the shipment timing record is needed.

    Returns:
        ClaimTimingResult containing the canonical shipment ID, delivery status,
        expected-delivery timestamp, and observation timestamp.
    """
    validate_reason(reason, tool_name="inspect_claim_timing")
    normalized_shipment_id = normalize_non_empty_string(
        shipment_id,
        field_name="shipment_id",
    )

    record = _load_claim_timing_record(env, normalized_shipment_id)

    canonical_shipment_id = normalize_non_empty_string(
        str(record.get("shipment_id", "")),
        field_name="shipment_id",
    )
    delivery_status = normalize_non_empty_string(
        str(record.get("delivery_status", "")),
        field_name="delivery_status",
    )
    expected_delivery_at = normalize_non_empty_string(
        str(record.get("expected_delivery_at", "")),
        field_name="expected_delivery_at",
    )
    observed_at = normalize_non_empty_string(
        str(record.get("observed_at", "")),
        field_name="observed_at",
    )

    return ClaimTimingResult(
        shipment_id=canonical_shipment_id,
        delivery_status=delivery_status,
        expected_delivery_at=expected_delivery_at,
        observed_at=observed_at,
    )


T13 = [
    inspect_claim_timing,
]
