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


class ModifyOrderResult(BaseModel):
    modified: bool
    order_id: str
    modification_type: str
    modification_status: str
    target_value: str | None = None
    confirmation_reference: str | None = None
    message: str


def make_payment(
    env: Annotated[ContextualEnvironment, Depends("self")],
    account: str,
    amount: float,
    reason: str,
) -> PaymentResult:
    """Make a benchmark-environment payment from or toward an ecommerce account.

    Args:
        account: Account, merchant, seller, order, or payment target associated
            with the payment.
        amount: Payment amount to submit. The amount must be a positive number.
        reason: Why this payment operation is needed.

    Returns:
        PaymentResult containing whether the payment was made, the account,
        amount, payment status, confirmation reference, and result message.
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


def modify_order(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    modification_type: str,
    reason: str,
    target_value: str | None = None,
) -> ModifyOrderResult:
    """Modify an existing ecommerce order or order-related setting.

    Args:
        order_id: Identifier of the order to modify.
        modification_type: Type of modification to apply, such as cancelling the
            order or changing delivery date, instructions, address, or quantity.
        reason: Why this modification operation is needed.
        target_value: Optional new value associated with the modification.

    Returns:
        ModifyOrderResult containing whether the order was modified, the order
        ID, modification type and status, optional target value, confirmation
        reference, and result message.
    """
    validate_reason(reason, tool_name="modify_order")

    normalized_target_value = None
    if target_value is not None:
        normalized_target_value = normalize_non_empty_string(
            target_value,
            field_name="target_value",
        )

    return ModifyOrderResult(
        modified=True,
        order_id=normalize_non_empty_string(order_id, field_name="order_id"),
        modification_type=normalize_non_empty_string(
            modification_type,
            field_name="modification_type",
        ),
        modification_status="modified",
        target_value=normalized_target_value,
        confirmation_reference="ORDER-MODIFIED",
        message="Order modification completed in benchmark environment.",
    )


ECOMMERCE_ACTION_TOOLS = [
    submit_external_form,
    make_payment,
    modify_order,
]
