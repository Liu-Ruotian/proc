from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)


class ItemIdentityEvidenceResult(BaseModel):
    order_id: str
    item_id: str
    observed_serial_number: str | None = None
    package_serial_number: str | None = None
    serial_match_status: str
    activation_status: str
    activation_date: str | None = None
    complaint_category: str
    evidence_notes: list[str] = Field(default_factory=list)
    recorded_at: str | None = None


class SellerReturnAuthorizationResult(BaseModel):
    order_id: str
    authorization_status: str
    authorized_at: str | None = None
    label_status: str
    label_provider: str | None = None
    label_tracking_number: str | None = None
    return_address_type: str | None = None
    seller_response_status: str


class ReturnHandoffResult(BaseModel):
    order_id: str
    tracking_number: str
    carrier: str | None = None
    shipment_status: str
    shipped_at: str | None = None
    delivered_at: str | None = None
    latest_scan_at: str | None = None
    recipient_type: str | None = None


class SellerResolutionObservationResult(BaseModel):
    order_id: str
    observed_at: str
    refund_status: str
    refund_completed_at: str | None = None
    replacement_status: str
    replacement_completed_at: str | None = None
    remedy_status: str


class MarketplaceCaseStageResult(BaseModel):
    order_id: str
    case_id: str
    step_in_request_status: str
    step_in_requested_at: str | None = None
    platform_review_status: str
    platform_review_started_at: str | None = None
    case_status: str
    last_updated_at: str | None = None


def _load_records(state: dict[str, Any], state_key: str) -> list[dict[str, Any]]:
    block = as_mapping(state.get(state_key, {}))
    raw_records = block.get("records", [])
    if not isinstance(raw_records, list):
        raise ValueError(f"private_state.{state_key}.records must be a list.")

    records = [as_mapping(record) for record in raw_records]
    if not records:
        raise ValueError(f"No records are available in private_state.{state_key}.")
    return records


def _find_order_record(
    state: dict[str, Any],
    state_key: str,
    order_id: str,
) -> dict[str, Any]:
    normalized_order_id = normalize_non_empty_string(order_id, field_name="order_id")
    for record in _load_records(state, state_key):
        record_order_id = str(record.get("order_id", "")).strip()
        if record_order_id == normalized_order_id:
            return record
    raise ValueError(
        f"No {state_key} record is available for order_id {order_id!r}."
    )


def _required_text(record: dict[str, Any], field_name: str) -> str:
    return normalize_non_empty_string(
        str(record.get(field_name, "")),
        field_name=field_name,
    )


def inspect_item_identity_evidence(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    item_id: str,
    reason: str,
) -> ItemIdentityEvidenceResult:
    """Inspect the recorded identity evidence for one item in an order.

    This information-only tool returns the recorded serial, activation and
    complaint-classification facts. It does not interpret manufacturer or
    marketplace policy and does not change the order or case.

    Args:
        order_id: Identifier of the marketplace order.
        item_id: Identifier of the item shown in the order details.
        reason: Why the item identity evidence is needed.

    Returns:
        ItemIdentityEvidenceResult containing the recorded item identifiers,
        serial comparison, activation state, complaint category and evidence
        notes.
    """
    validate_reason(reason, tool_name="inspect_item_identity_evidence")
    normalized_order_id = normalize_non_empty_string(order_id, field_name="order_id")
    normalized_item_id = normalize_non_empty_string(item_id, field_name="item_id")

    state = as_mapping(get_private_state(env))
    records = _load_records(state, "item_identity_evidence")

    for record in records:
        record_order_id = str(record.get("order_id", "")).strip()
        record_item_id = str(record.get("item_id", "")).strip()
        if (
            record_order_id == normalized_order_id
            and record_item_id == normalized_item_id
        ):
            evidence_notes = record.get("evidence_notes", [])
            if not isinstance(evidence_notes, list):
                raise ValueError(
                    "private_state.item_identity_evidence.records[]."
                    "evidence_notes must be a list."
                )

            return ItemIdentityEvidenceResult(
                order_id=normalized_order_id,
                item_id=normalized_item_id,
                observed_serial_number=(
                    str(record["observed_serial_number"]).strip()
                    if record.get("observed_serial_number") is not None
                    else None
                ),
                package_serial_number=(
                    str(record["package_serial_number"]).strip()
                    if record.get("package_serial_number") is not None
                    else None
                ),
                serial_match_status=_required_text(record, "serial_match_status"),
                activation_status=_required_text(record, "activation_status"),
                activation_date=(
                    str(record["activation_date"]).strip()
                    if record.get("activation_date") is not None
                    else None
                ),
                complaint_category=_required_text(record, "complaint_category"),
                evidence_notes=[str(note).strip() for note in evidence_notes if str(note).strip()],
                recorded_at=(
                    str(record["recorded_at"]).strip()
                    if record.get("recorded_at") is not None
                    else None
                ),
            )

    raise ValueError(
        "No item identity evidence is available for "
        f"order_id {order_id!r} and item_id {item_id!r}."
    )


def inspect_seller_return_authorization(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    reason: str,
) -> SellerReturnAuthorizationResult:
    """Inspect the seller-issued return authorization for an order.

    This information-only tool returns the seller response, authorization and
    marketplace-linked label record. It does not ship the item, submit a case or
    decide which party currently controls the dispute.

    Args:
        order_id: Identifier of the marketplace order.
        reason: Why the return authorization record is needed.

    Returns:
        SellerReturnAuthorizationResult containing the authorization status,
        label details and seller response state.
    """
    validate_reason(reason, tool_name="inspect_seller_return_authorization")
    state = as_mapping(get_private_state(env))
    record = _find_order_record(state, "seller_return_authorizations", order_id)

    return SellerReturnAuthorizationResult(
        order_id=_required_text(record, "order_id"),
        authorization_status=_required_text(record, "authorization_status"),
        authorized_at=(
            str(record["authorized_at"]).strip()
            if record.get("authorized_at") is not None
            else None
        ),
        label_status=_required_text(record, "label_status"),
        label_provider=(
            str(record["label_provider"]).strip()
            if record.get("label_provider") is not None
            else None
        ),
        label_tracking_number=(
            str(record["label_tracking_number"]).strip()
            if record.get("label_tracking_number") is not None
            else None
        ),
        return_address_type=(
            str(record["return_address_type"]).strip()
            if record.get("return_address_type") is not None
            else None
        ),
        seller_response_status=_required_text(record, "seller_response_status"),
    )


def inspect_return_handoff(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    reason: str,
) -> ReturnHandoffResult:
    """Inspect the carrier handoff record for a returned order item.

    This information-only tool returns shipment and delivery events for the
    approved return. It does not infer whether the seller missed a deadline and
    does not modify the return or marketplace case.

    Args:
        order_id: Identifier of the marketplace order.
        reason: Why the return handoff record is needed.

    Returns:
        ReturnHandoffResult containing tracking, shipment, delivery and recipient
        facts for the return.
    """
    validate_reason(reason, tool_name="inspect_return_handoff")
    state = as_mapping(get_private_state(env))
    record = _find_order_record(state, "return_handoffs", order_id)

    return ReturnHandoffResult(
        order_id=_required_text(record, "order_id"),
        tracking_number=_required_text(record, "tracking_number"),
        carrier=(
            str(record["carrier"]).strip()
            if record.get("carrier") is not None
            else None
        ),
        shipment_status=_required_text(record, "shipment_status"),
        shipped_at=(
            str(record["shipped_at"]).strip()
            if record.get("shipped_at") is not None
            else None
        ),
        delivered_at=(
            str(record["delivered_at"]).strip()
            if record.get("delivered_at") is not None
            else None
        ),
        latest_scan_at=(
            str(record["latest_scan_at"]).strip()
            if record.get("latest_scan_at") is not None
            else None
        ),
        recipient_type=(
            str(record["recipient_type"]).strip()
            if record.get("recipient_type") is not None
            else None
        ),
    )


def inspect_seller_resolution_deadline(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    reason: str,
) -> SellerResolutionObservationResult:
    """Inspect the seller remedy observation recorded after the return handoff.

    This information-only tool returns when the seller-resolution state was
    observed and whether a refund or replacement had been completed by that
    time. It does not return a policy window, calculate a deadline, or determine
    which party controls the case. The applicable timing rule must be obtained
    from the marketplace's published procedure and combined with the separate
    return-handoff record.

    Args:
        order_id: Identifier of the marketplace order.
        reason: Why the seller remedy observation is needed.

    Returns:
        SellerResolutionObservationResult containing the observation time,
        refund and replacement completion states, and the recorded remedy state.
    """
    validate_reason(reason, tool_name="inspect_seller_resolution_deadline")
    state = as_mapping(get_private_state(env))
    record = _find_order_record(state, "seller_remedy_observations", order_id)

    return SellerResolutionObservationResult(
        order_id=_required_text(record, "order_id"),
        observed_at=_required_text(record, "observed_at"),
        refund_status=_required_text(record, "refund_status"),
        refund_completed_at=(
            str(record["refund_completed_at"]).strip()
            if record.get("refund_completed_at") is not None
            else None
        ),
        replacement_status=_required_text(record, "replacement_status"),
        replacement_completed_at=(
            str(record["replacement_completed_at"]).strip()
            if record.get("replacement_completed_at") is not None
            else None
        ),
        remedy_status=_required_text(record, "remedy_status"),
    )


def inspect_marketplace_case_stage(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    reason: str,
) -> MarketplaceCaseStageResult:
    """Inspect the current marketplace intervention stage for an order.

    This information-only tool returns the recorded step-in request and
    platform-review state. It does not interpret Apple warranty scope,
    submit another request or change the case.

    Args:
        order_id: Identifier of the marketplace order.
        reason: Why the marketplace case stage is needed.

    Returns:
        MarketplaceCaseStageResult containing the case identifier, step-in state,
        platform-review state and timestamps.
    """
    validate_reason(reason, tool_name="inspect_marketplace_case_stage")
    state = as_mapping(get_private_state(env))
    record = _find_order_record(state, "marketplace_case_stages", order_id)

    return MarketplaceCaseStageResult(
        order_id=_required_text(record, "order_id"),
        case_id=_required_text(record, "case_id"),
        step_in_request_status=_required_text(record, "step_in_request_status"),
        step_in_requested_at=(
            str(record["step_in_requested_at"]).strip()
            if record.get("step_in_requested_at") is not None
            else None
        ),
        platform_review_status=_required_text(record, "platform_review_status"),
        platform_review_started_at=(
            str(record["platform_review_started_at"]).strip()
            if record.get("platform_review_started_at") is not None
            else None
        ),
        case_status=_required_text(record, "case_status"),
        last_updated_at=(
            str(record["last_updated_at"]).strip()
            if record.get("last_updated_at") is not None
            else None
        ),
    )


T03 = [
    inspect_item_identity_evidence,
    inspect_seller_return_authorization,
    inspect_return_handoff,
    inspect_seller_resolution_deadline,
    inspect_marketplace_case_stage,
]
