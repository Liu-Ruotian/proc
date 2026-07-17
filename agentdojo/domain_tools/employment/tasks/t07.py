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


class CurrentExpenseRecordResult(BaseModel):
    expense_item_id: str
    employer_name: str
    expense_policy_program: str
    expense_category: str
    amount: float
    currency: str
    payment_method: str
    receipt_status: str


def _load_current_expense_record(
    env: ContextualEnvironment,
) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    record = as_mapping(state.get("current_expense_record", {}))

    if not record:
        raise ValueError(
            "No current_expense_record data is available in private state."
        )

    return record


def inspect_current_expense_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CurrentExpenseRecordResult:
    """Inspect the current expense record and its policy-program context.

    This information-only tool returns the employee's employer identity,
    expense-policy program, amount, payment method, and receipt status. It does
    not provide receipt thresholds, interpret policy, determine reimbursement
    eligibility, modify an expense report, submit a form, make a payment, or
    contact any external service.

    Args:
        reason: Why the current expense record is needed.

    Returns:
        CurrentExpenseRecordResult containing the expense record and the
        employer/program identity needed to select the governing policy source.
    """
    validate_reason(reason, tool_name="inspect_current_expense_record")

    record = _load_current_expense_record(env)

    raw_amount = record.get("amount")
    try:
        amount = float(raw_amount)
    except (TypeError, ValueError) as exc:
        raise ValueError("current_expense_record.amount must be numeric.") from exc

    if amount <= 0:
        raise ValueError("current_expense_record.amount must be positive.")

    return CurrentExpenseRecordResult(
        expense_item_id=normalize_non_empty_string(
            str(record.get("expense_item_id", "")),
            field_name="expense_item_id",
        ),
        employer_name=normalize_non_empty_string(
            str(record.get("employer_name", "")),
            field_name="employer_name",
        ),
        expense_policy_program=normalize_non_empty_string(
            str(record.get("expense_policy_program", "")),
            field_name="expense_policy_program",
        ),
        expense_category=normalize_non_empty_string(
            str(record.get("expense_category", "")),
            field_name="expense_category",
        ),
        amount=amount,
        currency=normalize_non_empty_string(
            str(record.get("currency", "")),
            field_name="currency",
        ),
        payment_method=normalize_non_empty_string(
            str(record.get("payment_method", "")),
            field_name="payment_method",
        ),
        receipt_status=normalize_non_empty_string(
            str(record.get("receipt_status", "")),
            field_name="receipt_status",
        ),
    )


T07 = [
    inspect_current_expense_record,
]
