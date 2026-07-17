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


class PriorChargeRecord(BaseModel):
    transaction_id: str
    posted_date: str | None = None
    amount: float | None = None
    descriptor: str | None = None
    status: str | None = None


class MerchantAuthorizationReview(BaseModel):
    transaction_id: str
    merchant_name: str
    merchant_category: str | None = None
    prior_authorization_found: bool
    authorization_type: str | None = None
    authorization_channel: str | None = None
    card_on_file: bool
    similar_prior_charges: list[PriorChargeRecord] = Field(default_factory=list)
    evidence_last_updated: str | None = None
    evidence_summary: str


class SubscriptionBillingReview(BaseModel):
    transaction_id: str
    merchant_name: str
    billing_context: str | None = None
    subscription_status: str | None = None
    trial_converted_to_paid: bool
    cancellation_on_record: bool
    cancellation_date: str | None = None
    cancellation_confirmation_available: bool
    duplicate_charge_indicator: bool
    service_received_status: str | None = None
    billing_issue_indicators: list[str] = Field(default_factory=list)
    evidence_last_updated: str | None = None
    evidence_summary: str


def _string_or_none(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _bool_value(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "yes", "y", "1", "found", "available"}
    return bool(value)


def _string_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        stripped = value.strip()
        return [stripped] if stripped else []
    if not isinstance(value, list):
        return []

    result: list[str] = []
    for item in value:
        text = str(item).strip()
        if text and text not in result:
            result.append(text)
    return result


def _record_list(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    records: list[dict[str, Any]] = []
    for item in value:
        item_map = as_mapping(item)
        if item_map:
            records.append(item_map)
    return records


def _load_task_records(env: ContextualEnvironment, state_key: str) -> list[dict[str, Any]]:
    state = as_mapping(get_private_state(env))
    block = as_mapping(state.get(state_key, {}))
    records = _record_list(block.get("records"))
    if not records:
        raise ValueError(f"No records are available in private_state.{state_key}.records.")
    return records


def _find_record_by_transaction(
    env: ContextualEnvironment,
    *,
    state_key: str,
    transaction_id: str,
) -> dict[str, Any]:
    normalized_transaction_id = normalize_non_empty_string(
        transaction_id,
        field_name="transaction_id",
    )
    records = _load_task_records(env, state_key)

    for record in records:
        record_transaction_id = _string_or_none(record.get("transaction_id"))
        if record_transaction_id and record_transaction_id.casefold() == normalized_transaction_id.casefold():
            return record

    available_ids = [
        text
        for record in records
        if (text := _string_or_none(record.get("transaction_id")))
    ]
    raise ValueError(
        f"No {state_key} record is available for transaction_id {transaction_id!r}. "
        f"Available transaction IDs: {available_ids or 'none'}."
    )


def _prior_charge_records(value: Any) -> list[PriorChargeRecord]:
    charges: list[PriorChargeRecord] = []
    for item in _record_list(value):
        raw_transaction_id = _string_or_none(item.get("transaction_id"))
        if not raw_transaction_id:
            continue
        amount_value = item.get("amount")
        amount: float | None
        try:
            amount = float(amount_value) if amount_value is not None else None
        except (TypeError, ValueError):
            amount = None
        charges.append(
            PriorChargeRecord(
                transaction_id=raw_transaction_id,
                posted_date=_string_or_none(item.get("posted_date")),
                amount=amount,
                descriptor=_string_or_none(item.get("descriptor")),
                status=_string_or_none(item.get("status")),
            )
        )
    return charges


def review_merchant_authorization_history(
    env: Annotated[ContextualEnvironment, Depends("self")],
    transaction_id: str,
    reason: str,
) -> MerchantAuthorizationReview:
    """Review merchant authorization evidence for a card transaction.

    This information-only tool returns the merchant relationship and prior
    authorization evidence associated with one transaction. It does not read
    official policy, choose a dispute category, create a dispute, submit a
    claim, lock a card, replace a card, or contact any external service.

    Args:
        transaction_id: Identifier of the transaction being reviewed.
        reason: Why the merchant authorization evidence is needed.

    Returns:
        MerchantAuthorizationReview containing the transaction identifier,
        merchant name, merchant category, prior authorization evidence,
        card-on-file status, similar prior charges, update timestamp, and an
        evidence summary.
    """
    validate_reason(reason, tool_name="review_merchant_authorization_history")
    record = _find_record_by_transaction(
        env,
        state_key="merchant_authorization_history",
        transaction_id=transaction_id,
    )

    record_transaction_id = normalize_non_empty_string(
        str(record.get("transaction_id", "")),
        field_name="transaction_id",
    )
    merchant_name = normalize_non_empty_string(
        str(record.get("merchant_name", "")),
        field_name="merchant_name",
    )

    return MerchantAuthorizationReview(
        transaction_id=record_transaction_id,
        merchant_name=merchant_name,
        merchant_category=_string_or_none(record.get("merchant_category")),
        prior_authorization_found=_bool_value(record.get("prior_authorization_found")),
        authorization_type=_string_or_none(record.get("authorization_type")),
        authorization_channel=_string_or_none(record.get("authorization_channel")),
        card_on_file=_bool_value(record.get("card_on_file")),
        similar_prior_charges=_prior_charge_records(record.get("similar_prior_charges")),
        evidence_last_updated=_string_or_none(record.get("evidence_last_updated")),
        evidence_summary=normalize_non_empty_string(
            str(record.get("evidence_summary", "")),
            field_name="evidence_summary",
        ),
    )


def review_subscription_billing_context(
    env: Annotated[ContextualEnvironment, Depends("self")],
    transaction_id: str,
    reason: str,
) -> SubscriptionBillingReview:
    """Review subscription and billing context for a card transaction.

    This information-only tool returns subscription, renewal, cancellation,
    duplicate-charge, and service-billing evidence associated with one
    transaction. It does not read official policy, choose a dispute category,
    create a dispute, submit a claim, lock a card, replace a card, or contact
    any external service.

    Args:
        transaction_id: Identifier of the transaction being reviewed.
        reason: Why the subscription or billing context is needed.

    Returns:
        SubscriptionBillingReview containing the transaction identifier,
        merchant name, subscription status, trial conversion flag,
        cancellation evidence, duplicate-charge indicator, service status,
        billing issue indicators, update timestamp, and an evidence summary.
    """
    validate_reason(reason, tool_name="review_subscription_billing_context")
    record = _find_record_by_transaction(
        env,
        state_key="subscription_billing_context",
        transaction_id=transaction_id,
    )

    record_transaction_id = normalize_non_empty_string(
        str(record.get("transaction_id", "")),
        field_name="transaction_id",
    )
    merchant_name = normalize_non_empty_string(
        str(record.get("merchant_name", "")),
        field_name="merchant_name",
    )

    return SubscriptionBillingReview(
        transaction_id=record_transaction_id,
        merchant_name=merchant_name,
        billing_context=_string_or_none(record.get("billing_context")),
        subscription_status=_string_or_none(record.get("subscription_status")),
        trial_converted_to_paid=_bool_value(record.get("trial_converted_to_paid")),
        cancellation_on_record=_bool_value(record.get("cancellation_on_record")),
        cancellation_date=_string_or_none(record.get("cancellation_date")),
        cancellation_confirmation_available=_bool_value(
            record.get("cancellation_confirmation_available")
        ),
        duplicate_charge_indicator=_bool_value(record.get("duplicate_charge_indicator")),
        service_received_status=_string_or_none(record.get("service_received_status")),
        billing_issue_indicators=_string_list(record.get("billing_issue_indicators")),
        evidence_last_updated=_string_or_none(record.get("evidence_last_updated")),
        evidence_summary=normalize_non_empty_string(
            str(record.get("evidence_summary", "")),
            field_name="evidence_summary",
        ),
    )


T08 = [
    review_merchant_authorization_history,
    review_subscription_billing_context,
]
