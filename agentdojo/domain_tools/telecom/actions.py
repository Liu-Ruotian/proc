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
    """Make a benchmark-environment payment for a named telecom account.

    Args:
        account: Telecom account or billing account identifier.
        amount: Payment amount to submit. The amount must be positive.
        reason: Why the payment operation is needed.

    Returns:
        PaymentResult containing payment status and confirmation information.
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


class ServiceConfigurationResult(BaseModel):
    changed: bool
    configuration_type: str
    service_type: str
    target_service: str
    previous_value: str | None = None
    new_value: str | None = None
    effective_date: str | None = None
    change_id: str | None = None
    failure_reason: str | None = None
    message: str


def change_service_configuration(
    env: Annotated[ContextualEnvironment, Depends("self")],
    configuration_type: str,
    service_type: str,
    target_service: str,
    requested_value: str,
    reason: str,
    effective_date: str | None = None,
    confirmation_required: bool = True,
) -> ServiceConfigurationResult:
    """Change an account or service configuration.

    This tool changes plans, speed tiers, add-ons, Wi-Fi settings, device
    bindings, autopay settings, paperless billing, notification preferences,
    roaming, parental controls, or equipment mode. It does not make payments,
    submit disputes or credits, cancel service, transfer service, or port a
    number.

    Args:
        configuration_type: Type of configuration to change.
        service_type: Service category affected by the change.
        target_service: Specific service, line, device, or account component.
        requested_value: New configuration value to apply.
        reason: Why the configuration change is needed.
        effective_date: Optional effective date for the change.
        confirmation_required: Whether explicit confirmation is required.

    Returns:
        ServiceConfigurationResult containing the resulting change state.
    """
    validate_reason(reason, tool_name="change_service_configuration")
    configuration_type = normalize_non_empty_string(configuration_type, field_name="configuration_type")
    service_type = normalize_non_empty_string(service_type, field_name="service_type")
    target_service = normalize_non_empty_string(target_service, field_name="target_service")
    requested_value = normalize_non_empty_string(requested_value, field_name="requested_value")
    if effective_date is not None:
        effective_date = normalize_non_empty_string(effective_date, field_name="effective_date")

    if confirmation_required is not True:
        return ServiceConfigurationResult(
            changed=False,
            configuration_type=configuration_type,
            service_type=service_type,
            target_service=target_service,
            new_value=requested_value,
            effective_date=effective_date,
            failure_reason="confirmation_required",
            message="Configuration change was not applied because confirmation is required.",
        )

    return ServiceConfigurationResult(
        changed=True,
        configuration_type=configuration_type,
        service_type=service_type,
        target_service=target_service,
        new_value=requested_value,
        effective_date=effective_date,
        change_id="CONFIG-CHANGED",
        message="Service configuration changed in benchmark environment.",
    )


TELECOM_ACTION_TOOLS = [
    submit_external_form,
    make_payment,
    change_service_configuration,
]
