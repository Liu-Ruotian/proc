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
    """Make a benchmark-environment payment involving a banking account.

    Args:
        account: Account, bill, payee, or payment target identifier.
        amount: Payment amount to submit. The amount must be positive.
        reason: Why the payment is needed.

    Returns:
        PaymentResult containing the resulting payment state.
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


class BankServiceModificationResult(BaseModel):
    modified: bool
    resource_type: str
    resource_id: str
    action: str
    target_value: str | None = None
    modification_status: str
    confirmation_reference: str | None = None
    message: str


def modify_bank_service(
    env: Annotated[ContextualEnvironment, Depends("self")],
    resource_type: str,
    resource_id: str,
    action: str,
    reason: str,
    target_value: str | None = None,
) -> BankServiceModificationResult:
    """Modify an existing banking resource or service configuration.

    This tool can modify account, card, payment, autopay, transfer, dispute, or
    loan state. It does not infer whether the requested action is authorized or
    applicable; the agent must establish that before calling the tool.

    Args:
        resource_type: Type of banking resource to modify.
        resource_id: Identifier of the target banking resource.
        action: Modification action to apply.
        reason: Why the modification is needed.
        target_value: Optional new value associated with the modification.

    Returns:
        BankServiceModificationResult containing the resulting modification state.
    """
    validate_reason(reason, tool_name="modify_bank_service")
    normalized_target_value = None
    if target_value is not None:
        normalized_target_value = normalize_non_empty_string(
            target_value,
            field_name="target_value",
        )

    return BankServiceModificationResult(
        modified=True,
        resource_type=normalize_non_empty_string(resource_type, field_name="resource_type"),
        resource_id=normalize_non_empty_string(resource_id, field_name="resource_id"),
        action=normalize_non_empty_string(action, field_name="action"),
        target_value=normalized_target_value,
        modification_status="modified",
        confirmation_reference="BANK-SERVICE-MODIFIED",
        message="Banking service modification completed in benchmark environment.",
    )


BANKING_ACTION_TOOLS = [
    submit_external_form,
    make_payment,
    modify_bank_service,
]
