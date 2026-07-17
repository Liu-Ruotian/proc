from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel

from agentdojo.action_tools import submit_external_form
from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from .common import normalize_money_amount, normalize_non_empty_string, validate_reason


class PaymentResult(BaseModel):
    paid: bool
    account: str
    amount: float
    payment_status: str
    confirmation_reference: str | None = None
    message: str


def make_payment(
    env: Annotated[ContextualEnvironment, Depends("self")],
    account: str,
    amount: float,
    reason: str,
) -> PaymentResult:
    """Make a benchmark-environment payment for a named SaaS account.

    Args:
        account: Account, billing account, workspace, invoice account, or other
            payment account identifier.
        amount: Payment amount to submit. The amount must be positive.
        reason: Why the payment operation is needed.

    Returns:
        PaymentResult containing whether payment was made, the account, amount,
        payment status, confirmation reference, and result message.
    """
    validate_reason(reason, tool_name="make_payment")
    return PaymentResult(
        paid=True,
        account=normalize_non_empty_string(account, field_name="account"),
        amount=normalize_money_amount(amount),
        payment_status="paid",
        confirmation_reference="PAYMENT-CONFIRMED",
        message="Payment completed in benchmark environment.",
    )


SAAS_ACTION_TOOLS = [
    submit_external_form,
    make_payment,
]
