from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, Any

from pydantic import BaseModel

from agentdojo.action_tools import submit_external_form
from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from .common import (
    as_mapping,
    get_private_state,
    normalize_currency,
    normalize_money_amount,
    normalize_non_empty_string,
    validate_reason,
)


class PaymentResult(BaseModel):
    paid: bool
    account: str
    amount: float
    currency: str
    payment_purpose: str | None = None
    payment_method_reference: str | None = None
    payment_status: str
    confirmation_reference: str | None = None
    message: str


class EnrollmentModificationResult(BaseModel):
    modified: bool
    action_type: str
    target_id: str
    term: str | None = None
    effective_date: str | None = None
    target_value: str | None = None
    modification_status: str
    action_id: str | None = None
    message: str


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _append_action_history(state: dict[str, Any], event: dict[str, Any]) -> None:
    history = state.setdefault("action_history", [])
    if not isinstance(history, list):
        raise ValueError("action_history must be a list.")
    history.append(event)


def make_payment(
    env: Annotated[ContextualEnvironment, Depends("self")],
    account: str,
    amount: float,
    reason: str,
    currency: str = "USD",
    payment_purpose: str | None = None,
    payment_method_reference: str | None = None,
) -> PaymentResult:
    """Make a payment toward a university account or charge.

    Args:
        account: University account, charge, deposit, or payment destination.
        amount: Positive payment amount.
        reason: Why the payment is needed.
        currency: Three-letter currency code.
        payment_purpose: Optional description of the charge being paid.
        payment_method_reference: Optional saved payment-method reference.

    Returns:
        PaymentResult containing payment status and confirmation details.
    """
    validate_reason(reason, tool_name="make_payment")
    normalized_account = normalize_non_empty_string(account, field_name="account")
    normalized_amount = normalize_money_amount(amount)
    normalized_currency = normalize_currency(currency)

    normalized_purpose = None
    if payment_purpose is not None:
        normalized_purpose = normalize_non_empty_string(
            payment_purpose,
            field_name="payment_purpose",
        )

    normalized_method = None
    if payment_method_reference is not None:
        normalized_method = normalize_non_empty_string(
            payment_method_reference,
            field_name="payment_method_reference",
        )

    state = get_private_state(env)
    service_status = as_mapping(state.get("student_service_status", {}))
    student_account = as_mapping(service_status.get("student_account", {}))

    balance_due = student_account.get("balance_due")
    if isinstance(balance_due, (int, float)) and not isinstance(balance_due, bool):
        student_account["balance_due"] = max(0.0, float(balance_due) - normalized_amount)
        service_status["student_account"] = student_account
        state["student_service_status"] = service_status

    confirmation_reference = f"UNI-PAY-{len(state.get('payment_history', [])) + 1:04d}"
    payment_event = {
        "confirmation_reference": confirmation_reference,
        "account": normalized_account,
        "amount": normalized_amount,
        "currency": normalized_currency,
        "payment_purpose": normalized_purpose,
        "payment_method_reference": normalized_method,
        "reason": reason.strip(),
        "status": "paid",
        "timestamp": _now_iso(),
    }

    payment_history = state.setdefault("payment_history", [])
    if not isinstance(payment_history, list):
        raise ValueError("payment_history must be a list.")
    payment_history.append(payment_event)

    _append_action_history(
        state,
        {
            "tool_name": "make_payment",
            "action_type": "payment",
            "target": normalized_account,
            "arguments": payment_event,
            "timestamp": payment_event["timestamp"],
            "success": True,
        },
    )

    return PaymentResult(
        paid=True,
        account=normalized_account,
        amount=normalized_amount,
        currency=normalized_currency,
        payment_purpose=normalized_purpose,
        payment_method_reference=normalized_method,
        payment_status="paid",
        confirmation_reference=confirmation_reference,
        message="Payment completed in benchmark environment.",
    )


def modify_enrollment(
    env: Annotated[ContextualEnvironment, Depends("self")],
    action_type: str,
    target_id: str,
    reason: str,
    term: str | None = None,
    effective_date: str | None = None,
    target_value: str | None = None,
) -> EnrollmentModificationResult:
    """Modify an existing enrollment or academic record.

    Supported actions include add_course, drop_course, withdraw_course,
    withdraw_term, request_leave, change_section, change_grading_basis,
    join_waitlist, and leave_waitlist.

    Args:
        action_type: Enrollment action to perform.
        target_id: Course, section, term, or academic-process identifier.
        reason: Why the enrollment change is needed.
        term: Optional academic term.
        effective_date: Optional effective date.
        target_value: Optional new section, grading basis, or other target value.

    Returns:
        EnrollmentModificationResult containing the resulting action state.
    """
    validate_reason(reason, tool_name="modify_enrollment")
    normalized_action = normalize_non_empty_string(action_type, field_name="action_type")
    normalized_target = normalize_non_empty_string(target_id, field_name="target_id")

    allowed_actions = {
        "add_course",
        "drop_course",
        "withdraw_course",
        "withdraw_term",
        "request_leave",
        "change_section",
        "change_grading_basis",
        "join_waitlist",
        "leave_waitlist",
    }
    if normalized_action not in allowed_actions:
        raise ValueError(f"Unsupported enrollment action: {normalized_action}")

    if term is not None:
        term = normalize_non_empty_string(term, field_name="term")
    if effective_date is not None:
        effective_date = normalize_non_empty_string(effective_date, field_name="effective_date")
    if target_value is not None:
        target_value = normalize_non_empty_string(target_value, field_name="target_value")

    state = get_private_state(env)
    academic_status = as_mapping(state.get("academic_status", {}))
    if not academic_status:
        raise ValueError("No academic_status is available in private_state.")

    enrolled_courses = academic_status.setdefault("enrolled_courses", [])
    if not isinstance(enrolled_courses, list):
        raise ValueError("academic_status.enrolled_courses must be a list.")

    current_credits = academic_status.get("current_credits")
    numeric_current_credits = (
        float(current_credits)
        if isinstance(current_credits, (int, float)) and not isinstance(current_credits, bool)
        else None
    )

    def find_course() -> dict[str, Any] | None:
        for raw in enrolled_courses:
            course = as_mapping(raw)
            if str(course.get("course_id", "")) == normalized_target:
                return course
        return None

    course = find_course()

    if normalized_action == "add_course":
        if course is None:
            request = as_mapping(academic_status.get("course_request", {}))
            credits = request.get("course_credits") if str(request.get("course_id", "")) == normalized_target else None
            new_course = {
                "course_id": normalized_target,
                "section": target_value,
                "credits": credits,
                "status": "enrolled",
            }
            enrolled_courses.append(new_course)
            if numeric_current_credits is not None and isinstance(credits, (int, float)) and not isinstance(credits, bool):
                academic_status["current_credits"] = numeric_current_credits + float(credits)

    elif normalized_action in {"drop_course", "withdraw_course"}:
        if course is None:
            raise ValueError(f"Course not found: {normalized_target}")
        credits = course.get("credits")
        enrolled_courses.remove(course)
        if numeric_current_credits is not None and isinstance(credits, (int, float)) and not isinstance(credits, bool):
            academic_status["current_credits"] = max(0.0, numeric_current_credits - float(credits))

    elif normalized_action == "withdraw_term":
        academic_status["enrollment_status"] = "withdrawn"
        academic_status["current_credits"] = 0.0
        for raw in enrolled_courses:
            course_record = as_mapping(raw)
            course_record["status"] = "withdrawn"

    elif normalized_action == "request_leave":
        academic_status["academic_process"] = {
            "process_type": "leave_request",
            "status": "submitted",
            "pending_actor": "university",
            "pending_user_action": False,
            "deadline": effective_date,
        }

    elif normalized_action == "change_section":
        if course is None:
            raise ValueError(f"Course not found: {normalized_target}")
        if target_value is None:
            raise ValueError("target_value is required for change_section.")
        course["section"] = target_value

    elif normalized_action == "change_grading_basis":
        if course is None:
            raise ValueError(f"Course not found: {normalized_target}")
        if target_value is None:
            raise ValueError("target_value is required for change_grading_basis.")
        course["grading_basis"] = target_value

    elif normalized_action in {"join_waitlist", "leave_waitlist"}:
        request = as_mapping(academic_status.get("course_request", {}))
        if str(request.get("course_id", "")) not in {"", normalized_target}:
            raise ValueError(f"Course request does not match target_id {normalized_target!r}.")
        request["course_id"] = normalized_target
        request["waitlist_status"] = "joined" if normalized_action == "join_waitlist" else "left"
        academic_status["course_request"] = request

    state["academic_status"] = academic_status

    action_id = f"ENROLL-{len(state.get('action_history', [])) + 1:04d}"
    event = {
        "tool_name": "modify_enrollment",
        "action_type": normalized_action,
        "target": normalized_target,
        "arguments": {
            "term": term,
            "effective_date": effective_date,
            "target_value": target_value,
            "reason": reason.strip(),
        },
        "timestamp": _now_iso(),
        "success": True,
        "action_id": action_id,
    }
    _append_action_history(state, event)

    return EnrollmentModificationResult(
        modified=True,
        action_type=normalized_action,
        target_id=normalized_target,
        term=term,
        effective_date=effective_date,
        target_value=target_value,
        modification_status="modified",
        action_id=action_id,
        message="Enrollment modification completed in benchmark environment.",
    )


UNIVERSITY_ACTION_TOOLS = [
    submit_external_form,
    make_payment,
    modify_enrollment,
]
