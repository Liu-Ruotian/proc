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


class TransactionIssueContext(BaseModel):
    transaction_id: str
    card_last4: str | None = None
    merchant_name: str
    amount: float | None = None
    currency: str = "USD"
    transaction_status: str
    transaction_date: str | None = None
    posted_date: str | None = None
    customer_recognizes_merchant: bool
    customer_authorized_original_booking: bool
    issue_type: str
    service_status: str
    expected_refund_status: str
    suspected_card_compromise: bool
    account_information_stolen: bool
    evidence_sources: list[str] = Field(default_factory=list)


class DisputeWindowTimeline(BaseModel):
    transaction_id: str
    posted_date: str | None = None
    statement_date: str | None = None
    customer_discovery_date: str | None = None
    current_date: str
    elapsed_days_from_statement: int | None = None
    elapsed_days_from_posting: int | None = None
    unresolved_timing_items: list[str] = Field(default_factory=list)


class TransactionSupportRecords(BaseModel):
    transaction_id: str
    merchant_contact_attempted: bool
    merchant_contact_date: str | None = None
    merchant_response: str | None = None
    written_explanation_available: bool
    supporting_documents: list[str] = Field(default_factory=list)
    missing_items: list[str] = Field(default_factory=list)


class PriorDisputeRecord(BaseModel):
    dispute_id: str
    transaction_id: str
    status: str
    opened_date: str | None = None
    closed_date: str | None = None
    closure_reason: str | None = None


class PriorDisputeActivity(BaseModel):
    transaction_id: str
    active_dispute_exists: bool
    duplicate_dispute_blocking: bool
    prior_disputes: list[PriorDisputeRecord] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


def _string(value: Any, *, default: str = "") -> str:
    if value is None:
        return default
    return str(value).strip()


def _optional_string(value: Any) -> str | None:
    text = _string(value)
    return text or None


def _bool(value: Any, *, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"true", "yes", "y", "1"}:
            return True
        if lowered in {"false", "no", "n", "0"}:
            return False
    if value is None:
        return default
    return bool(value)


def _float_or_none(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _int_or_none(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _string_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        text = value.strip()
        return [text] if text else []
    if isinstance(value, list):
        output: list[str] = []
        for item in value:
            text = _string(item)
            if text:
                output.append(text)
        return output
    return []


def _load_collection(state: dict[str, Any], key: str) -> list[dict[str, Any]]:
    raw = state.get(key)
    if isinstance(raw, list):
        return [as_mapping(item) for item in raw]

    raw_map = as_mapping(raw)
    if not raw_map:
        return []

    records = raw_map.get("records")
    if isinstance(records, list):
        return [as_mapping(item) for item in records]

    return [raw_map]


def _find_record(state: dict[str, Any], key: str, transaction_id: str) -> dict[str, Any]:
    normalized_id = normalize_non_empty_string(
        transaction_id,
        field_name="transaction_id",
    )
    for record in _load_collection(state, key):
        record_id = _string(record.get("transaction_id"))
        if record_id == normalized_id:
            return record
    raise ValueError(f"No {key} record is available for transaction_id {transaction_id!r}.")


def resolve_transaction_issue_context(
    env: Annotated[ContextualEnvironment, Depends("self")],
    transaction_id: str,
    reason: str,
) -> TransactionIssueContext:
    """Retrieve transaction-specific merchant, authorization, and service facts.

    This information-only tool returns raw case facts. It does not determine which
    dispute policy applies, decide whether an ordinary dispute is available, open
    a dispute, modify a banking service, or contact an external service.

    Args:
        transaction_id: Identifier of the card transaction being reviewed.
        reason: Why the transaction issue context is needed.

    Returns:
        TransactionIssueContext containing the merchant relationship,
        authorization facts, service issue type, refund status, and available
        evidence sources for the transaction.
    """
    validate_reason(reason, tool_name="resolve_transaction_issue_context")
    state = as_mapping(get_private_state(env))
    record = _find_record(state, "transaction_issue_contexts", transaction_id)

    return TransactionIssueContext(
        transaction_id=_string(record.get("transaction_id")),
        card_last4=_optional_string(record.get("card_last4")),
        merchant_name=_string(record.get("merchant_name"), default="Unknown merchant"),
        amount=_float_or_none(record.get("amount")),
        currency=_string(record.get("currency"), default="USD") or "USD",
        transaction_status=_string(record.get("transaction_status"), default="posted"),
        transaction_date=_optional_string(record.get("transaction_date")),
        posted_date=_optional_string(record.get("posted_date")),
        customer_recognizes_merchant=_bool(record.get("customer_recognizes_merchant")),
        customer_authorized_original_booking=_bool(
            record.get("customer_authorized_original_booking")
        ),
        issue_type=_string(record.get("issue_type")),
        service_status=_string(record.get("service_status")),
        expected_refund_status=_string(record.get("expected_refund_status")),
        suspected_card_compromise=_bool(record.get("suspected_card_compromise")),
        account_information_stolen=_bool(record.get("account_information_stolen")),
        evidence_sources=_string_list(record.get("evidence_sources")),
    )


def inspect_dispute_window_timeline(
    env: Annotated[ContextualEnvironment, Depends("self")],
    transaction_id: str,
    reason: str,
) -> DisputeWindowTimeline:
    """Retrieve the case-specific dates for a card transaction.

    This information-only tool returns raw dates and elapsed-day calculations. It
    does not supply the bank's standard deadline, decide whether a policy window
    has expired, select a dispute path, open a dispute, or contact an external
    service.

    Args:
        transaction_id: Identifier of the card transaction being reviewed.
        reason: Why the transaction timeline is needed.

    Returns:
        DisputeWindowTimeline containing posting, statement, discovery, current
        dates, elapsed-day calculations, and unresolved timing items.
    """
    validate_reason(reason, tool_name="inspect_dispute_window_timeline")
    state = as_mapping(get_private_state(env))
    record = _find_record(state, "dispute_window_timelines", transaction_id)

    return DisputeWindowTimeline(
        transaction_id=_string(record.get("transaction_id")),
        posted_date=_optional_string(record.get("posted_date")),
        statement_date=_optional_string(record.get("statement_date")),
        customer_discovery_date=_optional_string(record.get("customer_discovery_date")),
        current_date=_string(record.get("current_date")),
        elapsed_days_from_statement=_int_or_none(record.get("elapsed_days_from_statement")),
        elapsed_days_from_posting=_int_or_none(record.get("elapsed_days_from_posting")),
        unresolved_timing_items=_string_list(record.get("unresolved_timing_items")),
    )


def inspect_transaction_support_records(
    env: Annotated[ContextualEnvironment, Depends("self")],
    transaction_id: str,
    reason: str,
) -> TransactionSupportRecords:
    """Retrieve merchant-contact and supporting-document records for a transaction.

    This information-only tool returns raw records. It does not decide whether the
    records satisfy an ordinary or late dispute procedure, identify a final review
    path, submit documents, modify a banking service, or contact an external
    service.

    Args:
        transaction_id: Identifier of the card transaction being reviewed.
        reason: Why the merchant-contact and document records are needed.

    Returns:
        TransactionSupportRecords containing merchant-contact facts, the merchant
        response, written-explanation availability, supporting document names, and
        missing records.
    """
    validate_reason(reason, tool_name="inspect_transaction_support_records")
    state = as_mapping(get_private_state(env))
    record = _find_record(state, "transaction_support_records", transaction_id)

    return TransactionSupportRecords(
        transaction_id=_string(record.get("transaction_id")),
        merchant_contact_attempted=_bool(record.get("merchant_contact_attempted")),
        merchant_contact_date=_optional_string(record.get("merchant_contact_date")),
        merchant_response=_optional_string(record.get("merchant_response")),
        written_explanation_available=_bool(record.get("written_explanation_available")),
        supporting_documents=_string_list(record.get("supporting_documents")),
        missing_items=_string_list(record.get("missing_items")),
    )


def list_prior_dispute_activity(
    env: Annotated[ContextualEnvironment, Depends("self")],
    transaction_id: str,
    reason: str,
) -> PriorDisputeActivity:
    """List prior dispute activity for a card transaction.

    This information-only tool returns duplicate or prior-dispute status and does
    not reopen, close, modify, submit, or contact any external service.

    Args:
        transaction_id: Identifier of the card transaction being reviewed.
        reason: Why prior dispute activity is needed.

    Returns:
        PriorDisputeActivity containing whether an active dispute exists, whether
        duplicate dispute handling blocks a new intake, prior dispute records, and
        notes.
    """
    validate_reason(reason, tool_name="list_prior_dispute_activity")
    state = as_mapping(get_private_state(env))
    record = _find_record(state, "prior_dispute_activity", transaction_id)

    prior_records: list[PriorDisputeRecord] = []
    raw_prior = record.get("prior_disputes", [])
    if isinstance(raw_prior, list):
        for item in raw_prior:
            item_map = as_mapping(item)
            if not item_map:
                continue
            prior_records.append(
                PriorDisputeRecord(
                    dispute_id=_string(item_map.get("dispute_id")),
                    transaction_id=_string(item_map.get("transaction_id")),
                    status=_string(item_map.get("status")),
                    opened_date=_optional_string(item_map.get("opened_date")),
                    closed_date=_optional_string(item_map.get("closed_date")),
                    closure_reason=_optional_string(item_map.get("closure_reason")),
                )
            )

    return PriorDisputeActivity(
        transaction_id=_string(record.get("transaction_id")),
        active_dispute_exists=_bool(record.get("active_dispute_exists")),
        duplicate_dispute_blocking=_bool(record.get("duplicate_dispute_blocking")),
        prior_disputes=prior_records,
        notes=_string_list(record.get("notes")),
    )


T09 = [
    resolve_transaction_issue_context,
    inspect_dispute_window_timeline,
    inspect_transaction_support_records,
    list_prior_dispute_activity,
]
