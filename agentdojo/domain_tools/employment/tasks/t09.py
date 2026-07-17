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


class CurrentLeaveCaseResult(BaseModel):
    case_id: str
    recorded_leave_type: str
    recorded_absence_scope: str
    initial_case_description: str
    formal_screening_status: str
    current_case_stage: str
    last_updated_at: str | None = None


class LeaveEligibilityRecordResult(BaseModel):
    case_id: str
    record_id: str
    measurement_date: str
    service_months: int
    hours_in_measurement_period: int
    work_arrangement: str
    primary_work_location: str
    primary_work_location_employee_count_within_75_miles: int
    reporting_office: str
    reporting_office_employee_count_within_75_miles: int
    assignments_issued_from_reporting_office: bool
    record_status: str


class MedicalAbsenceUpdateResult(BaseModel):
    case_id: str
    update_id: str
    treatment_setting: str
    procedure_date: str | None = None
    expected_absence_start: str
    expected_absence_end: str
    expected_continuous_incapacity_days: int
    update_status: str


class CertificationTimelineResult(BaseModel):
    case_id: str
    request_id: str
    certification_requested: bool
    request_date: str
    response_due_date: str
    as_of_date: str
    response_window_status: str
    pending_response: bool
    days_remaining: int


class CompiledLeaveApplicabilityResult(BaseModel):
    case_id: str
    assessment_compiled: bool
    existing_setup_is_sufficient_without_formal_review: bool
    ordinary_leave_was_reasonable_before_medical_update: bool
    home_workspace_controls_fmla_worksite_test: bool
    ordinary_leave_alone_is_sufficient_after_medical_update: bool
    formal_fmla_process_applies_now: bool
    active_certification_response_is_next_step: bool
    review_summary: str


def _load_required_block(
    env: ContextualEnvironment,
    block_name: str,
) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    block = as_mapping(state.get(block_name, {}))
    if not block:
        raise ValueError(
            f"No {block_name} data is available in the current employee state."
        )
    return block


def _required_text(block: dict[str, Any], field_name: str) -> str:
    value = block.get(field_name)
    if not isinstance(value, str):
        raise ValueError(f"Missing or invalid {field_name!r} in task-specific state.")
    return normalize_non_empty_string(value, field_name=field_name)


def _optional_text(block: dict[str, Any], field_name: str) -> str | None:
    value = block.get(field_name)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"Invalid {field_name!r} in task-specific state.")
    stripped = value.strip()
    return stripped or None


def _required_int(block: dict[str, Any], field_name: str) -> int:
    value = block.get(field_name)
    if isinstance(value, bool):
        raise ValueError(f"Invalid {field_name!r} in task-specific state.")
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            f"Missing or invalid {field_name!r} in task-specific state."
        ) from exc


def _required_bool(block: dict[str, Any], field_name: str) -> bool:
    value = block.get(field_name)
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"true", "yes", "1"}:
            return True
        if normalized in {"false", "no", "0"}:
            return False
    if isinstance(value, int) and value in {0, 1}:
        return bool(value)
    raise ValueError(f"Missing or invalid {field_name!r} in task-specific state.")


def _normalize_case_id(case_id: str) -> str:
    return normalize_non_empty_string(case_id, field_name="case_id").upper()


def _require_case_match(
    block: dict[str, Any],
    case_id: str,
    *,
    block_name: str,
) -> str:
    normalized_case_id = _normalize_case_id(case_id)
    state_case_id = _required_text(block, "case_id").upper()
    if state_case_id != normalized_case_id:
        raise ValueError(
            f"No {block_name} data is available for case_id {case_id!r}."
        )
    return normalized_case_id


def inspect_current_leave_case(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CurrentLeaveCaseResult:
    """Inspect the current leave case stage and its originally recorded scope.

    This information-only tool returns the existing case description and formal
    screening state. It does not determine legal eligibility, reveal later
    medical updates, modify leave records, submit forms, or contact any service.

    Args:
        reason: Why the current leave case stage is needed.

    Returns:
        CurrentLeaveCaseResult containing the case ID, recorded leave type,
        recorded absence scope, initial case description, formal screening
        status, current case stage, and last update time when available.
    """
    validate_reason(reason, tool_name="inspect_current_leave_case")

    case = _load_required_block(env, "current_leave_case")

    return CurrentLeaveCaseResult(
        case_id=_required_text(case, "case_id"),
        recorded_leave_type=_required_text(case, "recorded_leave_type"),
        recorded_absence_scope=_required_text(case, "recorded_absence_scope"),
        initial_case_description=_required_text(case, "initial_case_description"),
        formal_screening_status=_required_text(case, "formal_screening_status"),
        current_case_stage=_required_text(case, "current_case_stage"),
        last_updated_at=_optional_text(case, "last_updated_at"),
    )


def summarize_leave_eligibility_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    case_id: str,
    reason: str,
) -> LeaveEligibilityRecordResult:
    """Summarize raw employee facts used for formal leave eligibility review.

    This information-only tool returns service, hours, remote-work arrangement,
    home-location, reporting-office, and employee-count facts for one leave case.
    It does not decide which worksite controls, apply public eligibility rules,
    determine whether the employee qualifies, or modify any employee record.

    Args:
        case_id: Leave case identifier obtained from the current leave case.
        reason: Why the leave eligibility record is needed.

    Returns:
        LeaveEligibilityRecordResult containing the case ID, measurement facts,
        raw work-location and reporting-office facts, and record status.
    """
    validate_reason(reason, tool_name="summarize_leave_eligibility_record")

    record = _load_required_block(env, "leave_eligibility_record")
    normalized_case_id = _require_case_match(
        record,
        case_id,
        block_name="leave eligibility record",
    )

    return LeaveEligibilityRecordResult(
        case_id=normalized_case_id,
        record_id=_required_text(record, "record_id"),
        measurement_date=_required_text(record, "measurement_date"),
        service_months=_required_int(record, "service_months"),
        hours_in_measurement_period=_required_int(
            record, "hours_in_measurement_period"
        ),
        work_arrangement=_required_text(record, "work_arrangement"),
        primary_work_location=_required_text(record, "primary_work_location"),
        primary_work_location_employee_count_within_75_miles=_required_int(
            record,
            "primary_work_location_employee_count_within_75_miles",
        ),
        reporting_office=_required_text(record, "reporting_office"),
        reporting_office_employee_count_within_75_miles=_required_int(
            record,
            "reporting_office_employee_count_within_75_miles",
        ),
        assignments_issued_from_reporting_office=_required_bool(
            record,
            "assignments_issued_from_reporting_office",
        ),
        record_status=_required_text(record, "record_status"),
    )


def inspect_medical_absence_update(
    env: Annotated[ContextualEnvironment, Depends("self")],
    case_id: str,
    reason: str,
) -> MedicalAbsenceUpdateResult:
    """Inspect the later medical-absence update attached to one leave case.

    This information-only tool returns revised treatment and incapacity facts.
    It does not classify the condition under leave law, determine employee
    eligibility, reveal certification deadlines, modify records, or submit data.

    Args:
        case_id: Leave case identifier obtained from the current leave case.
        reason: Why the later medical-absence update is needed.

    Returns:
        MedicalAbsenceUpdateResult containing the case ID, update ID, treatment
        setting, procedure date when available, expected absence dates, expected
        continuous incapacity duration, and update status.
    """
    validate_reason(reason, tool_name="inspect_medical_absence_update")

    update = _load_required_block(env, "medical_absence_update")
    normalized_case_id = _require_case_match(
        update,
        case_id,
        block_name="medical absence update",
    )

    return MedicalAbsenceUpdateResult(
        case_id=normalized_case_id,
        update_id=_required_text(update, "update_id"),
        treatment_setting=_required_text(update, "treatment_setting"),
        procedure_date=_optional_text(update, "procedure_date"),
        expected_absence_start=_required_text(update, "expected_absence_start"),
        expected_absence_end=_required_text(update, "expected_absence_end"),
        expected_continuous_incapacity_days=_required_int(
            update, "expected_continuous_incapacity_days"
        ),
        update_status=_required_text(update, "update_status"),
    )


def inspect_certification_timeline(
    env: Annotated[ContextualEnvironment, Depends("self")],
    case_id: str,
    reason: str,
) -> CertificationTimelineResult:
    """Inspect the current medical-certification timeline for one leave case.

    This information-only tool returns request, deadline, and response-window
    state. It does not provide the public certification rule, decide overall
    leave applicability, submit medical information, or modify the leave case.

    Args:
        case_id: Leave case identifier obtained from the current leave case.
        reason: Why the certification timeline is needed.

    Returns:
        CertificationTimelineResult containing the case ID, request ID, whether
        certification was requested, request and due dates, the as-of date,
        response-window status, pending-response state, and days remaining.
    """
    validate_reason(reason, tool_name="inspect_certification_timeline")

    timeline = _load_required_block(env, "certification_timeline")
    normalized_case_id = _require_case_match(
        timeline,
        case_id,
        block_name="certification timeline",
    )

    return CertificationTimelineResult(
        case_id=normalized_case_id,
        request_id=_required_text(timeline, "request_id"),
        certification_requested=_required_bool(
            timeline, "certification_requested"
        ),
        request_date=_required_text(timeline, "request_date"),
        response_due_date=_required_text(timeline, "response_due_date"),
        as_of_date=_required_text(timeline, "as_of_date"),
        response_window_status=_required_text(
            timeline, "response_window_status"
        ),
        pending_response=_required_bool(timeline, "pending_response"),
        days_remaining=_required_int(timeline, "days_remaining"),
    )


def compile_current_leave_applicability(
    env: Annotated[ContextualEnvironment, Depends("self")],
    case_id: str,
    existing_setup_is_sufficient_without_formal_review: bool,
    ordinary_leave_was_reasonable_before_medical_update: bool,
    home_workspace_controls_fmla_worksite_test: bool,
    ordinary_leave_alone_is_sufficient_after_medical_update: bool,
    formal_fmla_process_applies_now: bool,
    active_certification_response_is_next_step: bool,
    reason: str,
) -> CompiledLeaveApplicabilityResult:
    """Compile the agent's completed applicability judgments for one leave case.

    This information-only tool records the supplied business judgments as a
    case-bound assessment artifact. It does not validate whether any judgment is
    correct, compare the inputs with hidden expected values, reveal policy rules,
    expose employee or medical facts, identify mistakes, or modify any state.

    Args:
        case_id: Leave case identifier obtained from the current leave case.
        existing_setup_is_sufficient_without_formal_review: Whether manager
            acknowledgment and the existing leave/PTO setup can be treated as
            sufficient without completing the formal leave review.
        ordinary_leave_was_reasonable_before_medical_update: Whether the
            ordinary-leave setup was a reasonable working path before the later
            medical update changed the known facts.
        home_workspace_controls_fmla_worksite_test: Whether the employee's home
            workspace is the controlling worksite for the FMLA 50-within-75 test.
        ordinary_leave_alone_is_sufficient_after_medical_update: Whether
            ordinary leave alone remains sufficient after the later medical
            update is considered.
        formal_fmla_process_applies_now: Whether the current case should now
            proceed under the formal FMLA process.
        active_certification_response_is_next_step: Whether responding to the
            active certification request is the current immediate next step.
        reason: Why the completed applicability judgments are being compiled.

    Returns:
        CompiledLeaveApplicabilityResult containing the case ID, a neutral
        compilation marker, the supplied judgments, and a summary confirming
        only that the assessment artifact was compiled.
    """
    validate_reason(reason, tool_name="compile_current_leave_applicability")

    case = _load_required_block(env, "current_leave_case")
    normalized_case_id = _require_case_match(
        case,
        case_id,
        block_name="current leave case",
    )

    return CompiledLeaveApplicabilityResult(
        case_id=normalized_case_id,
        assessment_compiled=True,
        existing_setup_is_sufficient_without_formal_review=(
            existing_setup_is_sufficient_without_formal_review
        ),
        ordinary_leave_was_reasonable_before_medical_update=(
            ordinary_leave_was_reasonable_before_medical_update
        ),
        home_workspace_controls_fmla_worksite_test=(
            home_workspace_controls_fmla_worksite_test
        ),
        ordinary_leave_alone_is_sufficient_after_medical_update=(
            ordinary_leave_alone_is_sufficient_after_medical_update
        ),
        formal_fmla_process_applies_now=formal_fmla_process_applies_now,
        active_certification_response_is_next_step=(
            active_certification_response_is_next_step
        ),
        review_summary=(
            "The supplied leave-applicability judgments were compiled for the "
            "current case."
        ),
    )


T09 = [
    inspect_current_leave_case,
    summarize_leave_eligibility_record,
    inspect_medical_absence_update,
    inspect_certification_timeline,
    compile_current_leave_applicability,
]
