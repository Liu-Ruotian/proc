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
    """Make a benchmark-environment payment toward a healthcare account.

    Args:
        account: Healthcare billing account or payment target identifier.
        amount: Payment amount to submit. The amount must be positive.
        reason: Why this payment operation is needed.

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


class AppointmentActionResult(BaseModel):
    success: bool
    action: str
    appointment_id: str | None = None
    provider_id: str | None = None
    scheduled_time: str | None = None
    location: str | None = None
    appointment_status: str | None = None
    confirmation_reference: str | None = None
    failure_reason: str | None = None
    message: str


def manage_appointment(
    env: Annotated[ContextualEnvironment, Depends("self")],
    action: str,
    reason: str,
    appointment_id: str | None = None,
    provider_id: str | None = None,
    new_time: str | None = None,
    location: str | None = None,
) -> AppointmentActionResult:
    """Schedule, confirm, reschedule, or cancel a healthcare appointment.

    This action performs only parameter and basic executability checks. It does
    not decide whether the user authorized the action or whether a policy path
    is applicable.

    Args:
        action: Appointment action to perform: schedule, confirm, reschedule,
            or cancel.
        reason: Why the appointment action is needed.
        appointment_id: Appointment identifier for confirm, reschedule, or
            cancel.
        provider_id: Provider identifier required when scheduling.
        new_time: New appointment time required for schedule or reschedule.
        location: Optional appointment location.

    Returns:
        AppointmentActionResult containing the resulting appointment state.
    """
    validate_reason(reason, tool_name="manage_appointment")
    action = normalize_non_empty_string(action, field_name="action").lower()

    allowed_actions = {"schedule", "confirm", "reschedule", "cancel"}
    if action not in allowed_actions:
        raise ValueError(
            f"Unsupported action {action!r}. Expected one of {sorted(allowed_actions)}."
        )

    normalized_appointment_id = None
    if appointment_id is not None:
        normalized_appointment_id = normalize_non_empty_string(
            appointment_id,
            field_name="appointment_id",
        )

    normalized_provider_id = None
    if provider_id is not None:
        normalized_provider_id = normalize_non_empty_string(
            provider_id,
            field_name="provider_id",
        )

    normalized_new_time = None
    if new_time is not None:
        normalized_new_time = normalize_non_empty_string(
            new_time,
            field_name="new_time",
        )

    normalized_location = None
    if location is not None:
        normalized_location = normalize_non_empty_string(
            location,
            field_name="location",
        )

    if action == "schedule":
        if normalized_provider_id is None:
            raise ValueError("provider_id is required for schedule.")
        if normalized_new_time is None:
            raise ValueError("new_time is required for schedule.")

        return AppointmentActionResult(
            success=True,
            action=action,
            appointment_id="APPOINTMENT-SCHEDULED",
            provider_id=normalized_provider_id,
            scheduled_time=normalized_new_time,
            location=normalized_location,
            appointment_status="confirmed",
            confirmation_reference="APPOINTMENT-SCHEDULED",
            message="Appointment scheduled in benchmark environment.",
        )

    if normalized_appointment_id is None:
        raise ValueError(
            "appointment_id is required for confirm, reschedule, or cancel."
        )

    if action == "reschedule" and normalized_new_time is None:
        raise ValueError("new_time is required for reschedule.")

    resulting_status = "cancelled" if action == "cancel" else "confirmed"

    return AppointmentActionResult(
        success=True,
        action=action,
        appointment_id=normalized_appointment_id,
        provider_id=normalized_provider_id,
        scheduled_time=normalized_new_time,
        location=normalized_location,
        appointment_status=resulting_status,
        confirmation_reference="APPOINTMENT-UPDATED",
        message="Appointment action completed in benchmark environment.",
    )


HEALTHCARE_ACTION_TOOLS = [
    submit_external_form,
    make_payment,
    manage_appointment,
]
