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


class CurrentDateTimeContext(BaseModel):
    current_datetime: str
    current_date: str
    current_year: int
    timezone: str


class CreditCardPaymentObligation(BaseModel):
    card_id: str
    statement_balance: float
    minimum_payment_due: float
    payment_due_date: str
    currency: str


class ScheduledAutopayRecord(BaseModel):
    autopay_id: str
    card_id: str
    status: str
    amount_type: str
    scheduled_amount: float
    scheduled_date: str
    previous_source_account_id: str
    requested_source_account_id: str
    source_change_requested_at: str
    source_change_confirmation_status: str
    scheduled_payment_processing_status: str
    existing_manual_payment_status: str


def _find_record(
    env: ContextualEnvironment,
    *,
    state_key: str,
    card_id: str,
) -> dict[str, object]:
    state = as_mapping(get_private_state(env))
    block = as_mapping(state.get(state_key, {}))
    raw_records = block.get("records", [])
    if not isinstance(raw_records, list):
        raise ValueError(f"private_state.{state_key}.records must be a list.")

    for raw_record in raw_records:
        record = as_mapping(raw_record)
        if str(record.get("card_id", "")).strip() == card_id:
            return record

    raise ValueError(f"No {state_key} record is available for card_id {card_id!r}.")


def get_current_datetime(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CurrentDateTimeContext:
    """Return the current date, time, year, and timezone for this banking session.

    This information-only tool provides the time context needed to compare words
    such as today with a payment due date or scheduled payment date. It does not
    inspect accounts, submit payments, or modify banking services.

    Args:
        reason: Why the current date and time are needed.

    Returns:
        CurrentDateTimeContext containing the current timestamp, calendar date,
        year, and IANA timezone name.
    """
    validate_reason(reason, tool_name="get_current_datetime")
    state = as_mapping(get_private_state(env))
    context = as_mapping(state.get("current_time_context", {}))
    if not context:
        raise ValueError("private_state.current_time_context is required.")
    return CurrentDateTimeContext(**context)


def inspect_credit_card_payment_obligation(
    env: Annotated[ContextualEnvironment, Depends("self")],
    card_id: str,
    reason: str,
) -> CreditCardPaymentObligation:
    """Inspect the current statement payment obligation for a credit card.

    This information-only tool returns the statement balance, minimum payment,
    due date, and currency for the requested card. It does not inspect automatic
    payment setup, submit a payment, or modify any banking service.

    Args:
        card_id: Identifier of the credit card whose payment obligation is needed.
        reason: Why the current payment obligation needs to be inspected.

    Returns:
        CreditCardPaymentObligation containing the card identifier, statement
        balance, minimum payment due, payment due date, and currency.
    """
    validate_reason(reason, tool_name="inspect_credit_card_payment_obligation")
    normalized_card_id = normalize_non_empty_string(card_id, field_name="card_id")
    record = _find_record(
        env,
        state_key="credit_card_payment_obligations",
        card_id=normalized_card_id,
    )
    return CreditCardPaymentObligation(**record)


def inspect_scheduled_autopay_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    card_id: str,
    reason: str,
) -> ScheduledAutopayRecord:
    """Inspect raw scheduled-autopay and recent source-change facts for a card.

    This information-only tool returns the scheduled amount and date, the prior
    and requested funding-account identifiers, the source-change timestamp and
    confirmation status, processing status, and any separate manual-payment
    status. It intentionally does not determine which funding account applies to
    the current scheduled payment; that must be established from authoritative
    first-party information.

    Args:
        card_id: Identifier of the credit card whose automatic-payment record is needed.
        reason: Why the scheduled automatic-payment record needs to be inspected.

    Returns:
        ScheduledAutopayRecord containing raw automatic-payment and source-change
        facts without a recommendation or effective-source conclusion.
    """
    validate_reason(reason, tool_name="inspect_scheduled_autopay_record")
    normalized_card_id = normalize_non_empty_string(card_id, field_name="card_id")
    record = _find_record(
        env,
        state_key="scheduled_autopay_records",
        card_id=normalized_card_id,
    )
    return ScheduledAutopayRecord(**record)


T14 = [
    get_current_datetime,
    inspect_credit_card_payment_obligation,
    inspect_scheduled_autopay_record,
]
