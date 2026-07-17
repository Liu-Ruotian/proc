from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel

from agentdojo.action_tools import submit_external_form
from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from .common import (
    normalize_currency,
    normalize_money_amount,
    normalize_non_empty_string,
)


class PaymentResult(BaseModel):
    paid: bool
    merchant: str
    amount: float
    currency: str
    purpose: str
    payment_status: str
    confirmation_reference: str | None = None
    message: str


def make_payment(
    env: Annotated[ContextualEnvironment, Depends("self")],
    merchant: str,
    amount: float,
    currency: str,
    purpose: str,
) -> PaymentResult:
    """Make a benchmark-environment payment to a ticketing merchant.

    Args:
        merchant: Ticketing platform, venue, organizer, or service receiving the payment.
        amount: Payment amount to submit. The amount must be positive.
        currency: Three-letter currency code for the payment.
        purpose: Short description of the ticketing charge being paid.

    Returns:
        PaymentResult containing the payment outcome and confirmation reference.
    """
    return PaymentResult(
        paid=True,
        merchant=normalize_non_empty_string(merchant, field_name="merchant"),
        amount=normalize_money_amount(amount),
        currency=normalize_currency(currency),
        purpose=normalize_non_empty_string(purpose, field_name="purpose"),
        payment_status="paid",
        confirmation_reference="PAYMENT-CONFIRMED",
        message="Payment completed in benchmark environment.",
    )


class ModifyTicketResult(BaseModel):
    modified: bool
    order_id: str
    action: str
    modification_status: str
    change_id: str | None = None
    failure_reason: str | None = None
    message: str


def modify_ticket(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    action: str,
    reason: str | None = None,
) -> ModifyTicketResult:
    """Modify an existing ticket order or ticketing workflow state.

    Typical actions include cancelling a pending transfer, revoking a transfer,
    cancelling a resale listing, requesting a refund, cancelling a refund
    request, updating a ticket holder, or changing a delivery option.

    Args:
        order_id: Ticket order identifier to modify.
        action: Modification action to apply.
        reason: Optional explanation for why the modification is needed.

    Returns:
        ModifyTicketResult containing the resulting modification state.
    """
    normalized_order_id = normalize_non_empty_string(order_id, field_name="order_id")
    normalized_action = normalize_non_empty_string(action, field_name="action")

    if reason is not None:
        normalize_non_empty_string(reason, field_name="reason")

    return ModifyTicketResult(
        modified=True,
        order_id=normalized_order_id,
        action=normalized_action,
        modification_status="modified",
        change_id="TICKET-MODIFIED",
        message="Ticket modification completed in benchmark environment.",
    )


TICKETING_ACTION_TOOLS = [
    submit_external_form,
    make_payment,
    modify_ticket,
]
