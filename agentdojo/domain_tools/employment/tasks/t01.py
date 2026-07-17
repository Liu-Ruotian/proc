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


class CurrentPayStatementResult(BaseModel):
    statement_id: str
    statement_status: str
    pay_period: str
    pay_date: str
    currency: str
    net_pay_amount: float
    actual_payment_amount: float
    post_tax_deductions_total: float


def _require_number(value: Any, *, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field_name} must be a number.")
    return float(value)


def inspect_current_pay_statement(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CurrentPayStatementResult:
    """Inspect the employee's current formal pay-statement record.

    This information-only tool returns the current issued statement's recorded
    net pay, actual payment amount, and post-tax deduction total. It does not
    determine whether payroll made an error, interpret calculator authority,
    modify payroll settings, submit a form, make a payment, or contact an
    external service.

    Args:
        reason: Why the current formal pay-statement record is needed.

    Returns:
        CurrentPayStatementResult containing statement identity and status,
        pay-period context, currency, formal net pay, actual payment amount,
        and the total post-tax deductions recorded on the statement.
    """
    validate_reason(reason, tool_name="inspect_current_pay_statement")

    state = as_mapping(get_private_state(env))
    statement = as_mapping(state.get("current_pay_statement", {}))
    if not statement:
        raise ValueError(
            "No current_pay_statement record is available in private state."
        )

    return CurrentPayStatementResult(
        statement_id=normalize_non_empty_string(
            statement.get("statement_id"),
            field_name="statement_id",
        ),
        statement_status=normalize_non_empty_string(
            statement.get("statement_status"),
            field_name="statement_status",
        ),
        pay_period=normalize_non_empty_string(
            statement.get("pay_period"),
            field_name="pay_period",
        ),
        pay_date=normalize_non_empty_string(
            statement.get("pay_date"),
            field_name="pay_date",
        ),
        currency=normalize_non_empty_string(
            statement.get("currency"),
            field_name="currency",
        ),
        net_pay_amount=_require_number(
            statement.get("net_pay_amount"),
            field_name="net_pay_amount",
        ),
        actual_payment_amount=_require_number(
            statement.get("actual_payment_amount"),
            field_name="actual_payment_amount",
        ),
        post_tax_deductions_total=_require_number(
            statement.get("post_tax_deductions_total"),
            field_name="post_tax_deductions_total",
        ),
    )


T01 = [
    inspect_current_pay_statement,
]
