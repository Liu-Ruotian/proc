from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import as_mapping, get_private_state, validate_reason


class CreditCardStatementSnapshot(BaseModel):
    card_id: str
    last4: str
    issuer: str
    product_name: str
    statement_balance: float
    minimum_payment_due: float
    payment_due_date: str
    statement_status: str


class CreditCardAutopayEnrollmentSnapshot(BaseModel):
    card_id: str
    autopay_status: str
    autopay_amount: float
    autopay_amount_type: str
    enrolled_at: str
    displayed_next_autopay_date: str
    funding_account_id: str
    funding_account_status: str
    funding_account_available_balance: float
    currency: str


def inspect_current_credit_card_statement(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CreditCardStatementSnapshot:
    """Inspect the current credit-card statement summary.

    This information-only tool returns the statement balance, minimum payment
    due, payment due date, and card identifiers. It does not inspect automatic
    payment enrollment and does not make or change any payment.

    Args:
        reason: Why the current credit-card statement summary is needed.

    Returns:
        CreditCardStatementSnapshot with the current statement facts.
    """
    validate_reason(reason, tool_name="inspect_current_credit_card_statement")

    state = as_mapping(get_private_state(env))
    statement = as_mapping(state.get("credit_card_statement", {}))
    if not statement:
        raise ValueError("No current credit-card statement is available.")

    return CreditCardStatementSnapshot(**statement)


def inspect_current_credit_card_autopay(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CreditCardAutopayEnrollmentSnapshot:
    """Inspect the current automatic-payment enrollment and funding facts.

    This information-only tool returns whether automatic payment is enabled,
    the configured amount, when enrollment was completed, the next automatic
    payment date displayed by the account, and the current available balance of
    the linked funding account. It reports the account fields as shown and does
    not report a current-statement coverage decision. This tool does not make a
    payment or modify automatic payments.

    Args:
        reason: Why the current automatic-payment enrollment facts are needed.

    Returns:
        CreditCardAutopayEnrollmentSnapshot with enrollment, displayed-date,
        and linked funding-account facts.
    """
    validate_reason(reason, tool_name="inspect_current_credit_card_autopay")

    state = as_mapping(get_private_state(env))
    autopay = as_mapping(state.get("credit_card_autopay", {}))
    if not autopay:
        raise ValueError("No current credit-card automatic-payment state is available.")

    return CreditCardAutopayEnrollmentSnapshot(**autopay)


T13 = [
    inspect_current_credit_card_statement,
    inspect_current_credit_card_autopay,
]
