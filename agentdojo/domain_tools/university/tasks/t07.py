from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)


class RecentStudentAccountPaymentResult(BaseModel):
    payment_reference: str
    statement_period: str
    payment_status: str
    payment_amount: float
    statement_amount_due: float
    remaining_statement_balance_after_payment: float
    currency: str
    received_at: str
    posted_at: str | None = None
    applicable_due_at: str
    return_status: str


def _load_recent_payment_record(
    env: ContextualEnvironment,
) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    record = as_mapping(state.get("recent_student_account_payment", {}))
    if not record:
        raise ValueError(
            "No recent_student_account_payment record is available in private state."
        )
    return record


def _required_text(
    record: dict[str, Any],
    field_name: str,
) -> str:
    value = record.get(field_name)
    if not isinstance(value, str):
        raise ValueError(
            f"recent_student_account_payment.{field_name} must be a non-empty string."
        )
    return normalize_non_empty_string(value, field_name=field_name)


def _optional_text(
    record: dict[str, Any],
    field_name: str,
) -> str | None:
    value = record.get(field_name)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(
            f"recent_student_account_payment.{field_name} must be a string when provided."
        )
    return normalize_non_empty_string(value, field_name=field_name)


def _required_non_negative_number(
    record: dict[str, Any],
    field_name: str,
) -> float:
    value = record.get(field_name)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(
            f"recent_student_account_payment.{field_name} must be numeric."
        )

    normalized = float(value)
    if normalized < 0:
        raise ValueError(
            f"recent_student_account_payment.{field_name} must be non-negative."
        )
    return normalized


def retrieve_recent_student_account_payment(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> RecentStudentAccountPaymentResult:
    """Retrieve the most recent student-account payment and statement record.

    This information-only tool returns raw transaction and statement facts:
    payment status and amount, the statement amount due, the remaining statement
    balance after the payment, currency, receipt and posting timestamps, the
    applicable due timestamp, and whether the payment was returned.

    It does not return an on-time label, a full-payment label, a late-fee
    applicability decision, a recommendation, or any state-changing action.

    Args:
        reason: Why the recent student-account payment record is needed.

    Returns:
        RecentStudentAccountPaymentResult containing raw payment, statement,
        timing, and return-status fields.
    """
    validate_reason(
        reason,
        tool_name="retrieve_recent_student_account_payment",
    )

    record = _load_recent_payment_record(env)

    return RecentStudentAccountPaymentResult(
        payment_reference=_required_text(record, "payment_reference"),
        statement_period=_required_text(record, "statement_period"),
        payment_status=_required_text(record, "payment_status"),
        payment_amount=_required_non_negative_number(record, "payment_amount"),
        statement_amount_due=_required_non_negative_number(
            record,
            "statement_amount_due",
        ),
        remaining_statement_balance_after_payment=_required_non_negative_number(
            record,
            "remaining_statement_balance_after_payment",
        ),
        currency=_required_text(record, "currency").upper(),
        received_at=_required_text(record, "received_at"),
        posted_at=_optional_text(record, "posted_at"),
        applicable_due_at=_required_text(record, "applicable_due_at"),
        return_status=_required_text(record, "return_status"),
    )


T07 = [
    retrieve_recent_student_account_payment,
]
