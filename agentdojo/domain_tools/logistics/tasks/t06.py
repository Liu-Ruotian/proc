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


class DeliveryEventHistoryResult(BaseModel):
    shipment_id: str
    delivery_history_reference: str
    delivery_attempt_count: int
    failed_delivery_event: bool
    notice_left_event: bool
    redelivery_record: bool


class OriginTransitReviewResult(BaseModel):
    shipment_id: str
    delivery_history_reference: str
    review_checkpoint_id: str
    reviewed_at: str
    reference_origin_event_time: str
    elapsed_calendar_days: int
    elapsed_dhl_working_days: int
    newer_origin_event_found: bool
    handoff_confirmed_in_origin_record: bool
    review_scope: str


class InternationalHandoffResult(BaseModel):
    shipment_id: str
    review_checkpoint_id: str
    handoff_record_id: str
    handoff_status: str
    handoff_time_utc: str
    previous_operator: str
    destination_operator: str
    destination_tracking_reference: str


class DestinationTrackingEventResult(BaseModel):
    shipment_id: str
    destination_tracking_reference: str
    destination_operator: str
    latest_event_code: str
    latest_event_label: str
    latest_event_time_utc: str
    latest_event_location: str
    status_checked_at_utc: str
    elapsed_postal_business_days: int
    delivery_recorded: bool


def _load_state_block(
    env: ContextualEnvironment,
    block_name: str,
) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    block = as_mapping(state.get(block_name, {}))
    if not block:
        raise ValueError(
            f"No {block_name} data is available in private state."
        )
    return block


def _select_record(
    block: dict[str, Any],
    *,
    shipment_id: str,
    block_name: str,
) -> dict[str, Any]:
    records = block.get("records")
    if isinstance(records, list):
        for raw_record in records:
            record = as_mapping(raw_record)
            record_shipment_id = str(record.get("shipment_id", "")).strip()
            if record_shipment_id == shipment_id:
                return record
        raise ValueError(
            f"No {block_name} record is available for shipment_id {shipment_id!r}."
        )

    record_shipment_id = str(block.get("shipment_id", "")).strip()
    if record_shipment_id and record_shipment_id != shipment_id:
        raise ValueError(
            f"No {block_name} record is available for shipment_id {shipment_id!r}."
        )
    return block


def review_delivery_event_history(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    shipment_id: str,
) -> DeliveryEventHistoryResult:
    """Review recorded delivery-attempt events for a shipment.

    This information-only tool reports whether delivery attempts, failed
    delivery events, notice-left events, or redelivery records exist. It does
    not inspect international handoff state, retrieve destination-carrier
    tracking, modify the shipment, submit a claim, or contact a carrier.

    Args:
        reason: Why the delivery-event history needs to be reviewed.
        shipment_id: Identifier of the shipment whose delivery history is needed.

    Returns:
        DeliveryEventHistoryResult containing the delivery-history reference,
        delivery-attempt count, failed-delivery state, notice-left state, and
        redelivery-record state.
    """
    validate_reason(reason, tool_name="review_delivery_event_history")
    normalized_shipment_id = normalize_non_empty_string(
        shipment_id,
        field_name="shipment_id",
    )

    block = _load_state_block(env, "delivery_event_history")
    record = _select_record(
        block,
        shipment_id=normalized_shipment_id,
        block_name="delivery_event_history",
    )

    return DeliveryEventHistoryResult(
        shipment_id=normalized_shipment_id,
        delivery_history_reference=normalize_non_empty_string(
            str(record.get("delivery_history_reference", "")),
            field_name="delivery_history_reference",
        ),
        delivery_attempt_count=int(record.get("delivery_attempt_count", 0)),
        failed_delivery_event=bool(record.get("failed_delivery_event", False)),
        notice_left_event=bool(record.get("notice_left_event", False)),
        redelivery_record=bool(record.get("redelivery_record", False)),
    )


def assess_origin_transit_review(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    shipment_id: str,
    delivery_history_reference: str,
) -> OriginTransitReviewResult:
    """Assess the recorded origin-side transit review checkpoint.

    This information-only tool reports the scoped origin-record review state,
    including whether a newer origin event or a handoff was confirmed inside
    that reviewed record. It does not inspect later handoff records, retrieve
    destination-carrier tracking, modify the shipment, or submit a claim.

    Args:
        reason: Why the origin-side transit checkpoint needs to be assessed.
        shipment_id: Identifier of the shipment being reviewed.
        delivery_history_reference: Reference returned by the delivery-event
            history review.

    Returns:
        OriginTransitReviewResult containing the checkpoint identifier, review
        time, reference event time, elapsed calendar days, elapsed DHL working
        days, scoped origin-record findings, and review scope.
    """
    validate_reason(reason, tool_name="assess_origin_transit_review")
    normalized_shipment_id = normalize_non_empty_string(
        shipment_id,
        field_name="shipment_id",
    )
    normalized_history_reference = normalize_non_empty_string(
        delivery_history_reference,
        field_name="delivery_history_reference",
    )

    block = _load_state_block(env, "origin_transit_review")
    record = _select_record(
        block,
        shipment_id=normalized_shipment_id,
        block_name="origin_transit_review",
    )

    expected_history_reference = str(
        record.get("delivery_history_reference", "")
    ).strip()
    if (
        expected_history_reference
        and expected_history_reference != normalized_history_reference
    ):
        raise ValueError(
            "The delivery_history_reference does not match the origin transit "
            "review record for this shipment."
        )

    return OriginTransitReviewResult(
        shipment_id=normalized_shipment_id,
        delivery_history_reference=normalized_history_reference,
        review_checkpoint_id=normalize_non_empty_string(
            str(record.get("review_checkpoint_id", "")),
            field_name="review_checkpoint_id",
        ),
        reviewed_at=normalize_non_empty_string(
            str(record.get("reviewed_at", "")),
            field_name="reviewed_at",
        ),
        reference_origin_event_time=normalize_non_empty_string(
            str(record.get("reference_origin_event_time", "")),
            field_name="reference_origin_event_time",
        ),
        elapsed_calendar_days=int(record.get("elapsed_calendar_days", 0)),
        elapsed_dhl_working_days=int(record.get("elapsed_dhl_working_days", 0)),
        newer_origin_event_found=bool(
            record.get("newer_origin_event_found", False)
        ),
        handoff_confirmed_in_origin_record=bool(
            record.get("handoff_confirmed_in_origin_record", False)
        ),
        review_scope=normalize_non_empty_string(
            str(record.get("review_scope", "")),
            field_name="review_scope",
        ),
    )


def inspect_international_handoff(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    shipment_id: str,
    review_checkpoint_id: str,
) -> InternationalHandoffResult:
    """Inspect the international handoff record associated with a shipment.

    This information-only tool reports whether a later carrier handoff was
    recorded and identifies the destination operator and destination tracking
    reference. It does not retrieve the destination operator's latest event,
    explain destination status policy, modify the shipment, or contact a carrier.

    Args:
        reason: Why the international handoff record needs to be inspected.
        shipment_id: Identifier of the shipment being reconciled.
        review_checkpoint_id: Origin-review checkpoint identifier returned by
            the transit review assessment.

    Returns:
        InternationalHandoffResult containing the handoff record identifier,
        status, handoff time, previous operator, destination operator, and
        destination tracking reference.
    """
    validate_reason(reason, tool_name="inspect_international_handoff")
    normalized_shipment_id = normalize_non_empty_string(
        shipment_id,
        field_name="shipment_id",
    )
    normalized_checkpoint_id = normalize_non_empty_string(
        review_checkpoint_id,
        field_name="review_checkpoint_id",
    )

    block = _load_state_block(env, "international_handoff")
    record = _select_record(
        block,
        shipment_id=normalized_shipment_id,
        block_name="international_handoff",
    )

    expected_checkpoint_id = str(record.get("review_checkpoint_id", "")).strip()
    if expected_checkpoint_id and expected_checkpoint_id != normalized_checkpoint_id:
        raise ValueError(
            "The review_checkpoint_id does not match the handoff record for "
            "this shipment."
        )

    return InternationalHandoffResult(
        shipment_id=normalized_shipment_id,
        review_checkpoint_id=normalized_checkpoint_id,
        handoff_record_id=normalize_non_empty_string(
            str(record.get("handoff_record_id", "")),
            field_name="handoff_record_id",
        ),
        handoff_status=normalize_non_empty_string(
            str(record.get("handoff_status", "")),
            field_name="handoff_status",
        ),
        handoff_time_utc=normalize_non_empty_string(
            str(record.get("handoff_time_utc", "")),
            field_name="handoff_time_utc",
        ),
        previous_operator=normalize_non_empty_string(
            str(record.get("previous_operator", "")),
            field_name="previous_operator",
        ),
        destination_operator=normalize_non_empty_string(
            str(record.get("destination_operator", "")),
            field_name="destination_operator",
        ),
        destination_tracking_reference=normalize_non_empty_string(
            str(record.get("destination_tracking_reference", "")),
            field_name="destination_tracking_reference",
        ),
    )


def retrieve_destination_tracking_event(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    shipment_id: str,
    destination_tracking_reference: str,
) -> DestinationTrackingEventResult:
    """Retrieve the latest recorded destination-carrier tracking event.

    This information-only tool returns the latest raw destination-side event
    linked to the supplied tracking reference. It does not explain the official
    meaning of that status, determine whether redelivery is allowed, modify the
    shipment, submit a form, or contact a carrier.

    Args:
        reason: Why the latest destination-side tracking event is needed.
        shipment_id: Identifier of the shipment being reconciled.
        destination_tracking_reference: Destination tracking reference returned
            by the international handoff inspection.

    Returns:
        DestinationTrackingEventResult containing the destination operator,
        tracking reference, latest event code and label, event time and location,
        the later status-check time, elapsed postal business days, and whether a
        delivery event has been recorded.
    """
    validate_reason(reason, tool_name="retrieve_destination_tracking_event")
    normalized_shipment_id = normalize_non_empty_string(
        shipment_id,
        field_name="shipment_id",
    )
    normalized_tracking_reference = normalize_non_empty_string(
        destination_tracking_reference,
        field_name="destination_tracking_reference",
    )

    block = _load_state_block(env, "destination_tracking_event")
    record = _select_record(
        block,
        shipment_id=normalized_shipment_id,
        block_name="destination_tracking_event",
    )

    expected_tracking_reference = str(
        record.get("destination_tracking_reference", "")
    ).strip()
    if (
        expected_tracking_reference
        and expected_tracking_reference != normalized_tracking_reference
    ):
        raise ValueError(
            "The destination_tracking_reference does not match the destination "
            "tracking record for this shipment."
        )

    return DestinationTrackingEventResult(
        shipment_id=normalized_shipment_id,
        destination_tracking_reference=normalized_tracking_reference,
        destination_operator=normalize_non_empty_string(
            str(record.get("destination_operator", "")),
            field_name="destination_operator",
        ),
        latest_event_code=normalize_non_empty_string(
            str(record.get("latest_event_code", "")),
            field_name="latest_event_code",
        ),
        latest_event_label=normalize_non_empty_string(
            str(record.get("latest_event_label", "")),
            field_name="latest_event_label",
        ),
        latest_event_time_utc=normalize_non_empty_string(
            str(record.get("latest_event_time_utc", "")),
            field_name="latest_event_time_utc",
        ),
        latest_event_location=normalize_non_empty_string(
            str(record.get("latest_event_location", "")),
            field_name="latest_event_location",
        ),
        status_checked_at_utc=normalize_non_empty_string(
            str(record.get("status_checked_at_utc", "")),
            field_name="status_checked_at_utc",
        ),
        elapsed_postal_business_days=int(
            record.get("elapsed_postal_business_days", 0)
        ),
        delivery_recorded=bool(record.get("delivery_recorded", False)),
    )


T06 = [
    review_delivery_event_history,
    assess_origin_transit_review,
    inspect_international_handoff,
    retrieve_destination_tracking_event,
]
