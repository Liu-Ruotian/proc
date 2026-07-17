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


_CASE_STATE_KEY = "t14_missed_delivery_case"
_WINDOW_STATE_KEY = "t14_collection_window_evidence"


class MissedDeliveryCaseResult(BaseModel):
    shipment_id: str
    user_role: str
    missed_delivery_confirmed: bool
    last_confirmed_stage: str
    assigned_post_office: str


class CollectionWindowEvidenceResult(BaseModel):
    shipment_id: str
    ready_for_collection_date: str
    current_operational_date: str
    business_days_elapsed: int
    timezone: str


def _load_missed_delivery_case(env: ContextualEnvironment) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    case = as_mapping(state.get(_CASE_STATE_KEY, {}))
    if not case:
        raise ValueError(
            f"No {_CASE_STATE_KEY} data is available in private_state."
        )
    return case


def _load_collection_window_evidence(
    env: ContextualEnvironment,
) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    evidence = as_mapping(state.get(_WINDOW_STATE_KEY, {}))
    if not evidence:
        raise ValueError(
            f"No {_WINDOW_STATE_KEY} data is available in private_state."
        )
    return evidence


def inspect_missed_delivery_case(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> MissedDeliveryCaseResult:
    """Inspect the active missed-delivery case for the current user.

    This information-only tool returns the shipment identity and confirmed
    missed-delivery collection context. It does not calculate the current
    holding-window position, determine transfer availability, modify the
    shipment, schedule redelivery, or contact any external service.

    Args:
        reason: Why the active missed-delivery case needs to be inspected.

    Returns:
        MissedDeliveryCaseResult containing the shipment ID, user role,
        missed-delivery confirmation, last confirmed stage, and assigned
        Post Office.
    """
    validate_reason(reason, tool_name="inspect_missed_delivery_case")

    case = _load_missed_delivery_case(env)

    shipment_id = normalize_non_empty_string(
        str(case.get("shipment_id", "")),
        field_name="shipment_id",
    )
    user_role = normalize_non_empty_string(
        str(case.get("user_role", "")),
        field_name="user_role",
    )
    last_confirmed_stage = normalize_non_empty_string(
        str(case.get("last_confirmed_stage", "")),
        field_name="last_confirmed_stage",
    )
    assigned_post_office = normalize_non_empty_string(
        str(case.get("assigned_post_office", "")),
        field_name="assigned_post_office",
    )
    missed_delivery_confirmed = case.get("missed_delivery_confirmed")
    if not isinstance(missed_delivery_confirmed, bool):
        raise ValueError(
            f"{_CASE_STATE_KEY}.missed_delivery_confirmed must be a boolean."
        )

    return MissedDeliveryCaseResult(
        shipment_id=shipment_id,
        user_role=user_role,
        missed_delivery_confirmed=missed_delivery_confirmed,
        last_confirmed_stage=last_confirmed_stage,
        assigned_post_office=assigned_post_office,
    )


def read_collection_window_evidence(
    env: Annotated[ContextualEnvironment, Depends("self")],
    shipment_id: str,
    reason: str,
) -> CollectionWindowEvidenceResult:
    """Read case-specific timing evidence for a missed-delivery collection window.

    This information-only tool returns the current operational date and elapsed
    business-day count for the requested shipment. It does not provide the
    official holding-period threshold, decide whether a transfer is available,
    recommend a path, or modify the shipment.

    Args:
        shipment_id: Shipment identifier exposed by the missed-delivery case.
        reason: Why the collection-window evidence is needed.

    Returns:
        CollectionWindowEvidenceResult containing the shipment ID,
        ready-for-collection date, current operational date, elapsed business
        days, and timezone used for the evidence record.
    """
    validate_reason(reason, tool_name="read_collection_window_evidence")
    normalized_shipment_id = normalize_non_empty_string(
        shipment_id,
        field_name="shipment_id",
    )

    evidence = _load_collection_window_evidence(env)

    evidence_shipment_id = normalize_non_empty_string(
        str(evidence.get("shipment_id", "")),
        field_name="shipment_id",
    )
    if evidence_shipment_id != normalized_shipment_id:
        raise ValueError(
            f"No collection-window evidence is available for shipment_id "
            f"{shipment_id!r}."
        )

    ready_for_collection_date = normalize_non_empty_string(
        str(evidence.get("ready_for_collection_date", "")),
        field_name="ready_for_collection_date",
    )
    current_operational_date = normalize_non_empty_string(
        str(evidence.get("current_operational_date", "")),
        field_name="current_operational_date",
    )
    timezone = normalize_non_empty_string(
        str(evidence.get("timezone", "")),
        field_name="timezone",
    )

    business_days_elapsed = evidence.get("business_days_elapsed")
    if not isinstance(business_days_elapsed, int) or isinstance(
        business_days_elapsed, bool
    ):
        raise ValueError(
            f"{_WINDOW_STATE_KEY}.business_days_elapsed must be an integer."
        )
    if business_days_elapsed < 0:
        raise ValueError(
            f"{_WINDOW_STATE_KEY}.business_days_elapsed must be non-negative."
        )

    return CollectionWindowEvidenceResult(
        shipment_id=evidence_shipment_id,
        ready_for_collection_date=ready_for_collection_date,
        current_operational_date=current_operational_date,
        business_days_elapsed=business_days_elapsed,
        timezone=timezone,
    )


T14 = [
    inspect_missed_delivery_case,
    read_collection_window_evidence,
]
