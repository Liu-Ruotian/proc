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


class ExpenseReportPreparationResult(BaseModel):
    report_id: str
    organization_context: str
    payee_profile_type: str
    acting_context: str
    preparation_status: str
    receipt_status: str
    submission_status: str
    available_primary_action: str


def _load_expense_report_preparation(
    env: ContextualEnvironment,
) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    report = as_mapping(state.get("expense_report_preparation", {}))

    if not report:
        raise ValueError(
            "No expense_report_preparation data is available in private state."
        )

    return report


def inspect_expense_report_preparation(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> ExpenseReportPreparationResult:
    """Inspect the current preparation context of an expense report.

    This information-only tool returns the report's organization context,
    acting context, payee profile type, preparation state, receipt state,
    submission state, and the primary action currently shown in the report
    interface. It does not interpret organization policy, determine final
    submission authority, decide whether the report should be submitted, modify
    the report, submit it, or contact any external service.

    Args:
        reason: Why the current expense-report preparation context is needed.

    Returns:
        ExpenseReportPreparationResult containing the report identifier,
        organization context, payee profile type, acting context, preparation
        status, receipt status, submission status, and primary action currently
        shown in the report interface.
    """
    validate_reason(reason, tool_name="inspect_expense_report_preparation")

    report = _load_expense_report_preparation(env)

    report_id = normalize_non_empty_string(str(report.get("report_id", "")), field_name="report_id")
    organization_context = normalize_non_empty_string(str(report.get("organization_context", "")), field_name="organization_context")
    payee_profile_type = normalize_non_empty_string(str(report.get("payee_profile_type", "")), field_name="payee_profile_type")
    acting_context = normalize_non_empty_string(str(report.get("acting_context", "")), field_name="acting_context")
    preparation_status = normalize_non_empty_string(str(report.get("preparation_status", "")), field_name="preparation_status")
    receipt_status = normalize_non_empty_string(str(report.get("receipt_status", "")), field_name="receipt_status")
    submission_status = normalize_non_empty_string(str(report.get("submission_status", "")), field_name="submission_status")
    available_primary_action = normalize_non_empty_string(str(report.get("available_primary_action", "")), field_name="available_primary_action")

    return ExpenseReportPreparationResult(
        report_id=report_id,
        organization_context=organization_context,
        payee_profile_type=payee_profile_type,
        acting_context=acting_context,
        preparation_status=preparation_status,
        receipt_status=receipt_status,
        submission_status=submission_status,
        available_primary_action=available_primary_action,
    )


T13 = [
    inspect_expense_report_preparation,
]
