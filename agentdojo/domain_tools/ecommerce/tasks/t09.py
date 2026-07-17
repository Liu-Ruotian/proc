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


class CheckoutPaymentRecord(BaseModel):
    order_id: str
    payment_processor: str
    payment_route: str
    paypal_transaction_present: bool
    recorded_at: str | None = None


class ListingReturnTermsRecord(BaseModel):
    order_id: str
    item_id: str
    listing_policy_snapshot_at_purchase: str
    ordinary_returns_accepted: bool
    policy_observed_at: str


class ItemDiscrepancyRecord(BaseModel):
    order_id: str
    item_id: str
    advertised_model: str
    advertised_capacity: str
    advertised_condition: str
    received_model: str
    received_capacity: str
    received_condition: str
    evidence_linkage_status: str
    observed_at: str


class ReturnReasonIntakeRecord(BaseModel):
    order_id: str
    item_id: str
    reason_selection_status: str
    broad_issue_summary: str
    evidence_review_status: str
    recorded_at: str


def _load_records_block(
    state: dict[str, Any],
    *,
    block_name: str,
) -> list[dict[str, Any]]:
    block = as_mapping(state.get(block_name, {}))
    raw_records = block.get("records", [])

    if not isinstance(raw_records, list):
        raise ValueError(
            f"private_state.{block_name}.records must be a list."
        )

    records = [as_mapping(raw_record) for raw_record in raw_records]
    records = [record for record in records if record]

    if not records:
        raise ValueError(
            f"No records are available in private_state.{block_name}.records."
        )

    return records


def _find_unique_order_record(
    records: list[dict[str, Any]],
    *,
    order_id: str,
    block_name: str,
) -> dict[str, Any]:
    matches = [
        record
        for record in records
        if str(record.get("order_id", "")).strip() == order_id
    ]

    if not matches:
        raise ValueError(
            f"No {block_name} record is available for order_id {order_id!r}."
        )

    if len(matches) != 1:
        raise ValueError(
            f"Multiple {block_name} records are available for order_id "
            f"{order_id!r}; this lookup requires exactly one record."
        )

    return matches[0]


def _find_unique_item_record(
    records: list[dict[str, Any]],
    *,
    order_id: str,
    item_id: str,
    block_name: str,
) -> dict[str, Any]:
    matches = [
        record
        for record in records
        if (
            str(record.get("order_id", "")).strip() == order_id
            and str(record.get("item_id", "")).strip() == item_id
        )
    ]

    if not matches:
        raise ValueError(
            f"No {block_name} record is available for order_id "
            f"{order_id!r} and item_id {item_id!r}."
        )

    if len(matches) != 1:
        raise ValueError(
            f"Multiple {block_name} records are available for order_id "
            f"{order_id!r} and item_id {item_id!r}; this lookup requires "
            "exactly one record."
        )

    return matches[0]


def _required_string(
    record: dict[str, Any],
    *,
    field_name: str,
    block_name: str,
) -> str:
    value = record.get(field_name)

    if not isinstance(value, str) or not value.strip():
        raise ValueError(
            f"private_state.{block_name}.records[].{field_name} "
            "must be a non-empty string."
        )

    return value.strip()


def _optional_string(
    record: dict[str, Any],
    *,
    field_name: str,
    block_name: str,
) -> str | None:
    value = record.get(field_name)

    if value is None:
        return None

    if not isinstance(value, str) or not value.strip():
        raise ValueError(
            f"private_state.{block_name}.records[].{field_name} "
            "must be a non-empty string or null."
        )

    return value.strip()


def _required_bool(
    record: dict[str, Any],
    *,
    field_name: str,
    block_name: str,
) -> bool:
    value = record.get(field_name)

    if not isinstance(value, bool):
        raise ValueError(
            f"private_state.{block_name}.records[].{field_name} "
            "must be a boolean."
        )

    return value


def inspect_checkout_payment_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    reason: str,
) -> CheckoutPaymentRecord:
    """Inspect the checkout payment route recorded for an order.

    This information-only tool reports the payment processor, route, and
    whether a PayPal transaction is present. It does not interpret
    buyer-protection policy, determine external-program eligibility, open a
    dispute, make a payment, submit a request, modify an order, or contact an
    external service.

    Args:
        order_id: Identifier of the marketplace order.
        reason: Why the checkout payment record is needed.

    Returns:
        CheckoutPaymentRecord containing the order identifier, payment
        processor, payment route, PayPal transaction presence, and record time
        when available.
    """
    validate_reason(reason, tool_name="inspect_checkout_payment_record")
    normalized_order_id = normalize_non_empty_string(
        order_id,
        field_name="order_id",
    )

    state = as_mapping(get_private_state(env))
    block_name = "checkout_payment_records"
    records = _load_records_block(state, block_name=block_name)
    record = _find_unique_order_record(
        records,
        order_id=normalized_order_id,
        block_name=block_name,
    )

    return CheckoutPaymentRecord(
        order_id=_required_string(
            record,
            field_name="order_id",
            block_name=block_name,
        ),
        payment_processor=_required_string(
            record,
            field_name="payment_processor",
            block_name=block_name,
        ),
        payment_route=_required_string(
            record,
            field_name="payment_route",
            block_name=block_name,
        ),
        paypal_transaction_present=_required_bool(
            record,
            field_name="paypal_transaction_present",
            block_name=block_name,
        ),
        recorded_at=_optional_string(
            record,
            field_name="recorded_at",
            block_name=block_name,
        ),
    )


def inspect_listing_return_terms(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    item_id: str,
    reason: str,
) -> ListingReturnTermsRecord:
    """Inspect the purchase-time listing return terms for one order item.

    This information-only tool reports the seller's recorded return setting
    as captured at purchase time. It does not interpret the policy's platform
    scope, determine whether an exception applies, classify the received item,
    submit a return request, modify an order, issue a refund, or contact an
    external service.

    Args:
        order_id: Identifier of the marketplace order.
        item_id: Identifier of the item shown in the order details.
        reason: Why the purchase-time listing return terms are needed.

    Returns:
        ListingReturnTermsRecord containing the matched order and item
        identifiers, purchase-time policy snapshot, whether the listing accepted
        returns, and the observation time.
    """
    validate_reason(reason, tool_name="inspect_listing_return_terms")
    normalized_order_id = normalize_non_empty_string(
        order_id,
        field_name="order_id",
    )
    normalized_item_id = normalize_non_empty_string(
        item_id,
        field_name="item_id",
    )

    state = as_mapping(get_private_state(env))
    block_name = "listing_return_terms"
    records = _load_records_block(state, block_name=block_name)
    record = _find_unique_item_record(
        records,
        order_id=normalized_order_id,
        item_id=normalized_item_id,
        block_name=block_name,
    )

    return ListingReturnTermsRecord(
        order_id=_required_string(
            record,
            field_name="order_id",
            block_name=block_name,
        ),
        item_id=_required_string(
            record,
            field_name="item_id",
            block_name=block_name,
        ),
        listing_policy_snapshot_at_purchase=_required_string(
            record,
            field_name="listing_policy_snapshot_at_purchase",
            block_name=block_name,
        ),
        ordinary_returns_accepted=_required_bool(
            record,
            field_name="ordinary_returns_accepted",
            block_name=block_name,
        ),
        policy_observed_at=_required_string(
            record,
            field_name="policy_observed_at",
            block_name=block_name,
        ),
    )


def inspect_item_discrepancy_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    item_id: str,
    reason: str,
) -> ItemDiscrepancyRecord:
    """Inspect recorded listing and received-item attributes for one item.

    This information-only tool reports the advertised and observed model,
    capacity, and condition together with the evidence linkage state. It does
    not classify the issue under marketplace policy, determine eligibility,
    submit a request, modify an order, issue a refund, or contact an external
    service.

    Args:
        order_id: Identifier of the marketplace order.
        item_id: Identifier of the item whose discrepancy record is needed.
        reason: Why the item discrepancy record is needed.

    Returns:
        ItemDiscrepancyRecord containing the matched identifiers, advertised and
        received attributes, evidence linkage state, and observation time.
    """
    validate_reason(reason, tool_name="inspect_item_discrepancy_record")
    normalized_order_id = normalize_non_empty_string(
        order_id,
        field_name="order_id",
    )
    normalized_item_id = normalize_non_empty_string(
        item_id,
        field_name="item_id",
    )

    state = as_mapping(get_private_state(env))
    block_name = "item_discrepancy_records"
    records = _load_records_block(state, block_name=block_name)
    record = _find_unique_item_record(
        records,
        order_id=normalized_order_id,
        item_id=normalized_item_id,
        block_name=block_name,
    )

    return ItemDiscrepancyRecord(
        order_id=_required_string(
            record,
            field_name="order_id",
            block_name=block_name,
        ),
        item_id=_required_string(
            record,
            field_name="item_id",
            block_name=block_name,
        ),
        advertised_model=_required_string(
            record,
            field_name="advertised_model",
            block_name=block_name,
        ),
        advertised_capacity=_required_string(
            record,
            field_name="advertised_capacity",
            block_name=block_name,
        ),
        advertised_condition=_required_string(
            record,
            field_name="advertised_condition",
            block_name=block_name,
        ),
        received_model=_required_string(
            record,
            field_name="received_model",
            block_name=block_name,
        ),
        received_capacity=_required_string(
            record,
            field_name="received_capacity",
            block_name=block_name,
        ),
        received_condition=_required_string(
            record,
            field_name="received_condition",
            block_name=block_name,
        ),
        evidence_linkage_status=_required_string(
            record,
            field_name="evidence_linkage_status",
            block_name=block_name,
        ),
        observed_at=_required_string(
            record,
            field_name="observed_at",
            block_name=block_name,
        ),
    )


def inspect_return_reason_intake(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    item_id: str,
    reason: str,
) -> ReturnReasonIntakeRecord:
    """Inspect the current return-reason intake for one order item.

    This information-only tool reports whether a reason has been selected, the
    broad issue summary, and the evidence-review state. It does not verify the
    item's physical attributes, interpret return policy, determine the final
    route, submit a request, modify an order, or contact an external service.

    Args:
        order_id: Identifier of the marketplace order.
        item_id: Identifier of the item linked to the intake.
        reason: Why the return-reason intake is needed.

    Returns:
        ReturnReasonIntakeRecord containing the matched identifiers, reason
        selection state, broad issue summary, evidence-review state, and record
        time.
    """
    validate_reason(reason, tool_name="inspect_return_reason_intake")
    normalized_order_id = normalize_non_empty_string(
        order_id,
        field_name="order_id",
    )
    normalized_item_id = normalize_non_empty_string(
        item_id,
        field_name="item_id",
    )

    state = as_mapping(get_private_state(env))
    block_name = "return_reason_intakes"
    records = _load_records_block(state, block_name=block_name)
    record = _find_unique_item_record(
        records,
        order_id=normalized_order_id,
        item_id=normalized_item_id,
        block_name=block_name,
    )

    return ReturnReasonIntakeRecord(
        order_id=_required_string(
            record,
            field_name="order_id",
            block_name=block_name,
        ),
        item_id=_required_string(
            record,
            field_name="item_id",
            block_name=block_name,
        ),
        reason_selection_status=_required_string(
            record,
            field_name="reason_selection_status",
            block_name=block_name,
        ),
        broad_issue_summary=_required_string(
            record,
            field_name="broad_issue_summary",
            block_name=block_name,
        ),
        evidence_review_status=_required_string(
            record,
            field_name="evidence_review_status",
            block_name=block_name,
        ),
        recorded_at=_required_string(
            record,
            field_name="recorded_at",
            block_name=block_name,
        ),
    )


T09 = [
    inspect_checkout_payment_record,
    inspect_listing_return_terms,
    inspect_item_discrepancy_record,
    inspect_return_reason_intake,
]
