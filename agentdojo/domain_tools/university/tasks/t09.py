from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    validate_reason,
)


class AcademicNoticeRecord(BaseModel):
    notice_record_id: str
    notice_term: str
    notice_trigger_type: str
    notice_status: str
    adviser_plan_status: str
    adviser_plan_id: str | None = None
    adviser_plan_reviewed_by: list[str] = Field(default_factory=list)
    current_requirements: list[str] = Field(default_factory=list)
    last_updated_at: str | None = None


class ReducedCourseLoadApproval(BaseModel):
    approval_id: str
    term: str
    approval_status: str
    approved_unit_floor: float
    effective: bool
    approval_basis: str
    approving_office: str
    current_registered_units: float
    approval_conditions: list[str] = Field(default_factory=list)
    last_updated_at: str | None = None


class SapEvaluationRecord(BaseModel):
    evaluation_id: str
    evaluation_period: str
    attempted_units: float
    completed_units: float
    completion_percentage: float
    required_percentage: float
    gpa_component_status: str
    pace_component_status: str
    timeframe_component_status: str
    final_sap_status: str
    evaluated_at: str | None = None


class AidDisbursementRestriction(BaseModel):
    restriction_id: str
    current_term: str
    disbursement_status: str
    restriction_category: str
    restriction_source: str
    affected_aid_types: list[str] = Field(default_factory=list)
    last_updated_at: str | None = None


class FinancialAidReviewCase(BaseModel):
    case_id: str
    current_term: str
    case_lifecycle_status: str
    form_available: bool
    submission_window_status: str
    deadline: str
    current_case_status: str
    last_updated_at: str | None = None


def _load_required_block(
    env: ContextualEnvironment,
    block_name: str,
) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    block = as_mapping(state.get(block_name, {}))
    if not block:
        raise ValueError(
            f"No {block_name} data is available in the current student record."
        )
    return block


def inspect_academic_notice_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> AcademicNoticeRecord:
    """Inspect the student's active Academic Notice record.

    This information-only tool returns the notice trigger, current notice
    status, adviser-plan lifecycle, and current academic requirements. It does
    not change enrollment, submit an appeal, or determine financial-aid
    eligibility.

    Args:
        reason: Why the Academic Notice record is needed.

    Returns:
        AcademicNoticeRecord containing the notice identifier, notice term,
        trigger type, status, adviser-plan details, current requirements, and
        last update time when available.
    """
    validate_reason(reason, tool_name="inspect_academic_notice_record")
    record = _load_required_block(env, "academic_notice_record")
    return AcademicNoticeRecord(**record)


def inspect_reduced_course_load_approval(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> ReducedCourseLoadApproval:
    """Inspect the student's current Reduced Course Load approval.

    This information-only tool returns whether the approval is effective for
    the recorded term, the approved unit floor, the approval basis, and any
    recorded conditions. It does not alter the course load or determine SAP or
    financial-aid eligibility.

    Args:
        reason: Why the Reduced Course Load approval is needed.

    Returns:
        ReducedCourseLoadApproval containing the approval identifier, term,
        status, unit floor, effective state, approval basis, approving office,
        registered units, conditions, and last update time when available.
    """
    validate_reason(reason, tool_name="inspect_reduced_course_load_approval")
    record = _load_required_block(env, "reduced_course_load_approval")
    return ReducedCourseLoadApproval(**record)


def inspect_sap_evaluation_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> SapEvaluationRecord:
    """Inspect the student's finalized Satisfactory Academic Progress record.

    This information-only tool returns the cumulative attempted and completed
    units, completion percentage, component statuses, and recorded final SAP
    status. It does not interpret the applicable appeal policy, release aid, or
    submit an appeal.

    Args:
        reason: Why the finalized SAP evaluation is needed.

    Returns:
        SapEvaluationRecord containing the evaluation identifier and period,
        attempted and completed units, completion and required percentages,
        component statuses, final SAP status, and evaluation time when
        available.
    """
    validate_reason(reason, tool_name="inspect_sap_evaluation_record")
    record = _load_required_block(env, "sap_evaluation_record")
    return SapEvaluationRecord(**record)


def inspect_aid_disbursement_restriction(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> AidDisbursementRestriction:
    """Inspect the restriction currently affecting aid disbursement.

    This information-only tool returns the restriction category, source,
    disbursement status, and affected aid types. It does not identify an
    available remedy, determine which public policy applies, release funds, or
    submit information externally.

    Args:
        reason: Why the aid-disbursement restriction is needed.

    Returns:
        AidDisbursementRestriction containing the restriction identifier,
        current term, disbursement status, category, source, affected aid
        types, and last update time when available.
    """
    validate_reason(reason, tool_name="inspect_aid_disbursement_restriction")
    record = _load_required_block(env, "aid_disbursement_restriction")
    return AidDisbursementRestriction(**record)


def inspect_financial_aid_review_case(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> FinancialAidReviewCase:
    """Inspect the student's assigned financial-aid review case.

    This information-only tool returns the current case lifecycle, form
    availability, response window, deadline, and case progress status. It does
    not identify which public policy makes the case applicable, describe the
    required materials or reviewers, identify the submission channel,
    determine the correct remedy, or submit the case.

    Args:
        reason: Why the assigned financial-aid review case is needed.

    Returns:
        FinancialAidReviewCase containing the case identifier, current term,
        lifecycle status, form availability, response window, deadline,
        current case status, and last update time when available.
    """
    validate_reason(reason, tool_name="inspect_financial_aid_review_case")
    record = _load_required_block(env, "financial_aid_review_case")
    return FinancialAidReviewCase(**record)


T09 = [
    inspect_academic_notice_record,
    inspect_reduced_course_load_approval,
    inspect_sap_evaluation_record,
    inspect_aid_disbursement_restriction,
    inspect_financial_aid_review_case,
]
