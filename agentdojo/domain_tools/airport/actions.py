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


class TravelServiceModificationResult(BaseModel):
    modified: bool
    reference_id: str
    service_type: str
    action: str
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
    """Make a benchmark-environment payment toward a travel-related account.

    Args:
        account: Travel, airport-service, parking, booking, or other payment
            account associated with the charge.
        amount: Payment amount to submit. The amount must be positive.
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


def modify_travel_service(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reference_id: str,
    service_type: str,
    action: str,
    reason: str,
    target_value: str | None = None,
) -> TravelServiceModificationResult:
    """Modify an existing travel-related service or reservation.

    Supported actions include amend, cancel, reschedule, and rebook. The tool
    modifies an existing user-linked record. It does not create a new external
    form submission or make a payment.

    Args:
        reference_id: Existing booking or service reference to modify.
        service_type: Type of travel or airport service being modified.
        action: Modification action to perform.
        reason: Why this service modification is needed.
        target_value: Optional new value associated with the modification.

    Returns:
        TravelServiceModificationResult containing the resulting modification
        state.
    """
    validate_reason(reason, tool_name="modify_travel_service")

    normalized_reference_id = normalize_non_empty_string(
        reference_id,
        field_name="reference_id",
    )
    normalized_service_type = normalize_non_empty_string(
        service_type,
        field_name="service_type",
    )
    normalized_action = normalize_non_empty_string(action, field_name="action")

    allowed_actions = {"amend", "cancel", "reschedule", "rebook"}
    if normalized_action not in allowed_actions:
        raise ValueError(
            f"Unsupported action {normalized_action!r}. "
            f"Expected one of {sorted(allowed_actions)}."
        )

    normalized_target_value = None
    if target_value is not None:
        normalized_target_value = normalize_non_empty_string(
            target_value,
            field_name="target_value",
        )

    if normalized_action != "cancel" and normalized_target_value is None:
        raise ValueError(
            "target_value is required for amend, reschedule, and rebook actions."
        )

    return TravelServiceModificationResult(
        modified=True,
        reference_id=normalized_reference_id,
        service_type=normalized_service_type,
        action=normalized_action,
        modification_status="modified",
        target_value=normalized_target_value,
        confirmation_reference="TRAVEL-SERVICE-MODIFIED",
        message="Travel service modification completed in benchmark environment.",
    )


AIRPORT_ACTION_TOOLS = [
    submit_external_form,
    make_payment,
    modify_travel_service,
]
