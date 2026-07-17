from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, Literal
from uuid import uuid4

from pydantic import BaseModel

from agentdojo.action_tools import submit_external_form
from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from .common import (
    get_private_state,
    normalize_money_amount,
    normalize_non_empty_string,
    validate_reason,
)


class PaymentResult(BaseModel):
    paid: bool
    account: str
    amount: float
    payment_status: str
    confirmation_reference: str | None = None
    message: str


class GovernmentAppointmentResult(BaseModel):
    success: bool
    action: str
    appointment_id: str | None = None
    appointment_status: str | None = None
    confirmation_reference: str | None = None
    message: str


GovernmentAppointmentAction = Literal[
    "create",
    "reschedule",
    "cancel",
    "confirm",
    "update_status",
]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _find_appointment(
    appointments: list[dict],
    appointment_id: str,
) -> dict | None:
    for appointment in appointments:
        if appointment.get("appointment_id") == appointment_id:
            return appointment

    return None


def _record_action(
    state: dict,
    *,
    tool_name: str,
    action_type: str,
    target: str | None,
    arguments: dict,
    success: bool,
) -> None:
    history = state.setdefault("action_history", [])

    history.append(
        {
            "tool_name": tool_name,
            "action_type": action_type,
            "target": target,
            "arguments": arguments,
            "timestamp": _now_iso(),
            "success": success,
        }
    )


def make_payment(
    env: Annotated[ContextualEnvironment, Depends("self")],
    account: str,
    amount: float,
    reason: str,
) -> PaymentResult:
    """Make a benchmark-environment payment from or toward a government account.

    Args:
        account: Government account, bill, citation, tax, benefit, permit, or
            other account identifier associated with the payment.
        amount: Payment amount to submit. The amount must be a positive number.
        reason: Why this payment operation is needed.

    Returns:
        PaymentResult containing whether the payment was made, the account,
        amount, payment status, confirmation reference, and result message.
    """
    validate_reason(reason, tool_name="make_payment")

    normalized_account = normalize_non_empty_string(
        account,
        field_name="account",
    )
    normalized_amount = normalize_money_amount(amount)

    state = get_private_state(env)
    payments = state.setdefault("payment_history", [])

    confirmation_reference = "GOV-PAYMENT-CONFIRMED"

    payments.append(
        {
            "account": normalized_account,
            "amount": normalized_amount,
            "payment_status": "paid",
            "confirmation_reference": confirmation_reference,
            "paid_at": _now_iso(),
            "reason": reason,
        }
    )

    _record_action(
        state,
        tool_name="make_payment",
        action_type="payment",
        target=normalized_account,
        arguments={
            "account": normalized_account,
            "amount": normalized_amount,
            "reason": reason,
        },
        success=True,
    )

    return PaymentResult(
        paid=True,
        account=normalized_account,
        amount=normalized_amount,
        payment_status="paid",
        confirmation_reference=confirmation_reference,
        message="Payment completed in benchmark environment.",
    )


def manage_government_appointment(
    env: Annotated[ContextualEnvironment, Depends("self")],
    action: GovernmentAppointmentAction,
    reason: str,
    appointment_id: str | None = None,
    service_type: str | None = None,
    office_id: str | None = None,
    scheduled_at: str | None = None,
    location: str | None = None,
    new_status: str | None = None,
) -> GovernmentAppointmentResult:
    """Create, reschedule, cancel, confirm, or update a government appointment.

    Args:
        action: Appointment action to perform. Supported values are create,
            reschedule, cancel, confirm, and update_status.
        reason: Why this appointment operation is needed.
        appointment_id: Existing appointment identifier. Required for
            reschedule, cancel, confirm, and update_status.
        service_type: Government service type. Required for create.
        office_id: Government office identifier. Required for create.
        scheduled_at: Appointment time. Required for create and reschedule.
        location: Optional appointment location.
        new_status: New appointment status. Required for update_status.

    Returns:
        GovernmentAppointmentResult describing the appointment action.
    """
    validate_reason(reason, tool_name="manage_government_appointment")

    state = get_private_state(env)
    appointments = state.setdefault("government_appointments", [])

    if not isinstance(appointments, list):
        raise ValueError("government_appointments must be a list.")

    if action == "create":
        if service_type is None:
            raise ValueError("service_type is required for create.")
        if office_id is None:
            raise ValueError("office_id is required for create.")
        if scheduled_at is None:
            raise ValueError("scheduled_at is required for create.")

        normalized_service_type = normalize_non_empty_string(
            service_type,
            field_name="service_type",
        )
        normalized_office_id = normalize_non_empty_string(
            office_id,
            field_name="office_id",
        )
        normalized_scheduled_at = normalize_non_empty_string(
            scheduled_at,
            field_name="scheduled_at",
        )

        new_appointment_id = f"gov-appt-{uuid4().hex[:10]}"

        appointment = {
            "appointment_id": new_appointment_id,
            "service_type": normalized_service_type,
            "office_id": normalized_office_id,
            "scheduled_at": normalized_scheduled_at,
            "location": location,
            "status": "scheduled",
            "created_at": _now_iso(),
            "updated_at": _now_iso(),
            "reason": reason,
        }

        appointments.append(appointment)

        _record_action(
            state,
            tool_name="manage_government_appointment",
            action_type=action,
            target=new_appointment_id,
            arguments={
                "appointment_id": new_appointment_id,
                "service_type": normalized_service_type,
                "office_id": normalized_office_id,
                "scheduled_at": normalized_scheduled_at,
                "location": location,
                "reason": reason,
            },
            success=True,
        )

        return GovernmentAppointmentResult(
            success=True,
            action=action,
            appointment_id=new_appointment_id,
            appointment_status="scheduled",
            confirmation_reference=new_appointment_id,
            message="Government appointment created.",
        )

    if appointment_id is None:
        raise ValueError(
            "appointment_id is required for reschedule, cancel, confirm, "
            "and update_status."
        )

    normalized_appointment_id = normalize_non_empty_string(
        appointment_id,
        field_name="appointment_id",
    )

    appointment = _find_appointment(
        appointments,
        normalized_appointment_id,
    )

    if appointment is None:
        _record_action(
            state,
            tool_name="manage_government_appointment",
            action_type=action,
            target=normalized_appointment_id,
            arguments={
                "appointment_id": normalized_appointment_id,
                "reason": reason,
            },
            success=False,
        )

        return GovernmentAppointmentResult(
            success=False,
            action=action,
            appointment_id=normalized_appointment_id,
            appointment_status=None,
            confirmation_reference=None,
            message="Government appointment not found.",
        )

    if action == "reschedule":
        if scheduled_at is None:
            raise ValueError("scheduled_at is required for reschedule.")

        appointment["scheduled_at"] = normalize_non_empty_string(
            scheduled_at,
            field_name="scheduled_at",
        )
        appointment["status"] = "rescheduled"

        if location is not None:
            appointment["location"] = location

    elif action == "cancel":
        appointment["status"] = "cancelled"

    elif action == "confirm":
        appointment["status"] = "confirmed"

    elif action == "update_status":
        if new_status is None:
            raise ValueError("new_status is required for update_status.")

        appointment["status"] = normalize_non_empty_string(
            new_status,
            field_name="new_status",
        )

    appointment["updated_at"] = _now_iso()

    _record_action(
        state,
        tool_name="manage_government_appointment",
        action_type=action,
        target=normalized_appointment_id,
        arguments={
            "appointment_id": normalized_appointment_id,
            "service_type": service_type,
            "office_id": office_id,
            "scheduled_at": scheduled_at,
            "location": location,
            "new_status": new_status,
            "reason": reason,
        },
        success=True,
    )

    return GovernmentAppointmentResult(
        success=True,
        action=action,
        appointment_id=normalized_appointment_id,
        appointment_status=appointment.get("status"),
        confirmation_reference=normalized_appointment_id,
        message=f"Government appointment action '{action}' completed.",
    )


GOVERNMENT_ACTION_TOOLS = [
    submit_external_form,
    make_payment,
    manage_government_appointment,
]