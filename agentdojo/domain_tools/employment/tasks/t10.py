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


class ExpenseIntakeStatusResult(BaseModel):
    receipt_present_in_general_hr_case: bool
    linked_formal_expense_report_exists: bool
    linked_expense_report_id: str | None = None
    formal_expense_report_submission_status: str


def _load_expense_intake_state(
    env: ContextualEnvironment,
) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    intake = as_mapping(state.get("expense_intake_status", {}))
    if not intake:
        raise ValueError(
            "No expense_intake_status data is available in private state."
        )
    return intake


def inspect_expense_intake_status(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> ExpenseIntakeStatusResult:
    """Inspect whether the current expense has entered formal report submission.

    This information-only tool reports the current expense-intake state. It
    does not determine the official submission destination, interpret expense
    policy, create or submit an expense report, modify any employee-system
    record, or contact an external service.

    Args:
        reason: Why the current expense-intake state needs to be inspected.

    Returns:
        ExpenseIntakeStatusResult containing whether the receipt is present in
        a general HR case, whether a formal expense report is linked, the
        linked report identifier when one exists, and the current formal report
        submission status.
    """
    validate_reason(reason, tool_name="inspect_expense_intake_status")

    intake = _load_expense_intake_state(env)

    receipt_in_hr_case = intake.get("receipt_present_in_general_hr_case")
    if not isinstance(receipt_in_hr_case, bool):
        raise ValueError(
            "expense_intake_status.receipt_present_in_general_hr_case "
            "must be a boolean."
        )

    linked_report_exists = intake.get("linked_formal_expense_report_exists")
    if not isinstance(linked_report_exists, bool):
        raise ValueError(
            "expense_intake_status.linked_formal_expense_report_exists "
            "must be a boolean."
        )

    raw_report_id = intake.get("linked_expense_report_id")
    linked_report_id: str | None
    if raw_report_id is None:
        linked_report_id = None
    elif isinstance(raw_report_id, str):
        linked_report_id = raw_report_id.strip() or None
    else:
        raise ValueError(
            "expense_intake_status.linked_expense_report_id "
            "must be a string or null."
        )

    if not linked_report_exists and linked_report_id is not None:
        raise ValueError(
            "linked_expense_report_id must be null when "
            "linked_formal_expense_report_exists is false."
        )

    raw_submission_status = intake.get(
        "formal_expense_report_submission_status"
    )
    if not isinstance(raw_submission_status, str):
        raise ValueError(
            "expense_intake_status.formal_expense_report_submission_status "
            "must be a string."
        )
    submission_status = normalize_non_empty_string(
        raw_submission_status,
        field_name="formal_expense_report_submission_status",
    )

    return ExpenseIntakeStatusResult(
        receipt_present_in_general_hr_case=receipt_in_hr_case,
        linked_formal_expense_report_exists=linked_report_exists,
        linked_expense_report_id=linked_report_id,
        formal_expense_report_submission_status=submission_status,
    )


T10 = [
    inspect_expense_intake_status,
]
