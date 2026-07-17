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


class CourseChangeRequestResult(BaseModel):
    request_id: str
    term: str
    target_course_id: str
    requested_change_type: str
    request_status: str
    submission_status: str
    requested_at: str | None = None
    last_updated_at: str | None = None


class EnrollmentReductionApprovalsResult(BaseModel):
    request_id: str
    reduced_course_load_request_id: str | None = None
    reduced_course_load_status: str
    reduced_course_load_effective: bool
    financial_aid_load_review_id: str | None = None
    financial_aid_load_review_status: str
    financial_aid_adjustment_approved: bool
    pending_actor: str | None = None
    pending_user_action: bool | None = None
    last_updated_at: str | None = None


class AlternativeEnrollmentPlanResult(BaseModel):
    request_id: str
    replacement_course_id: str
    replacement_course_credits: float
    enrollment_status: str
    waitlist_status: str
    permission_status: str
    credits_currently_counted: bool
    last_updated_at: str | None = None


class QuarterlyDropUsageResult(BaseModel):
    request_id: str
    term: str
    quarterly_drop_already_used: bool
    adviser_assisted_process_available: bool
    current_request_channel: str
    usage_record_status: str
    last_updated_at: str | None = None


def _load_required_block(
    env: ContextualEnvironment,
    state_key: str,
) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    block = as_mapping(state.get(state_key, {}))
    if not block:
        raise ValueError(f"No {state_key} record is available.")
    return block


def _required_text(
    record: dict[str, Any],
    field_name: str,
    *,
    block_name: str,
) -> str:
    value = record.get(field_name)
    if not isinstance(value, str):
        raise ValueError(
            f"{block_name}.{field_name} must be a non-empty string."
        )
    return normalize_non_empty_string(value, field_name=field_name)


def _optional_text(
    record: dict[str, Any],
    field_name: str,
    *,
    block_name: str,
) -> str | None:
    value = record.get(field_name)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(
            f"{block_name}.{field_name} must be a non-empty string when provided."
        )
    return normalize_non_empty_string(value, field_name=field_name)


def _required_bool(
    record: dict[str, Any],
    field_name: str,
    *,
    block_name: str,
) -> bool:
    value = record.get(field_name)
    if not isinstance(value, bool):
        raise ValueError(f"{block_name}.{field_name} must be a boolean.")
    return value


def _optional_bool(
    record: dict[str, Any],
    field_name: str,
    *,
    block_name: str,
) -> bool | None:
    value = record.get(field_name)
    if value is None:
        return None
    if not isinstance(value, bool):
        raise ValueError(
            f"{block_name}.{field_name} must be a boolean when provided."
        )
    return value


def _required_number(
    record: dict[str, Any],
    field_name: str,
    *,
    block_name: str,
) -> float:
    value = record.get(field_name)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{block_name}.{field_name} must be numeric.")
    return float(value)


def _normalize_request_id(request_id: str) -> str:
    return normalize_non_empty_string(request_id, field_name="request_id")


def _verify_request_link(
    record: dict[str, Any],
    request_id: str,
    *,
    block_name: str,
) -> None:
    linked_request_id = _required_text(
        record,
        "request_id",
        block_name=block_name,
    )
    if linked_request_id != request_id:
        raise ValueError(
            f"No {block_name} record is available for request_id "
            f"{request_id!r}."
        )


def inspect_course_change_request(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CourseChangeRequestResult:
    """Inspect the student's current staged course-change request.

    This information-only tool returns the request identifier, academic term,
    target course, requested change type, and submission lifecycle. It does not
    retrieve registration deadlines, calculate remaining credits, interpret
    international-student or financial-aid rules, submit a form, or modify
    enrollment.

    Args:
        reason: Why the current course-change request needs to be inspected.

    Returns:
        CourseChangeRequestResult containing the request identifier, term,
        target course, requested change type, request status, submission status,
        and timestamps when available.
    """
    validate_reason(reason, tool_name="inspect_course_change_request")
    request = _load_required_block(env, "course_change_request")

    return CourseChangeRequestResult(
        request_id=_required_text(
            request,
            "request_id",
            block_name="course_change_request",
        ),
        term=_required_text(
            request,
            "term",
            block_name="course_change_request",
        ),
        target_course_id=_required_text(
            request,
            "target_course_id",
            block_name="course_change_request",
        ),
        requested_change_type=_required_text(
            request,
            "requested_change_type",
            block_name="course_change_request",
        ),
        request_status=_required_text(
            request,
            "request_status",
            block_name="course_change_request",
        ),
        submission_status=_required_text(
            request,
            "submission_status",
            block_name="course_change_request",
        ),
        requested_at=_optional_text(
            request,
            "requested_at",
            block_name="course_change_request",
        ),
        last_updated_at=_optional_text(
            request,
            "last_updated_at",
            block_name="course_change_request",
        ),
    )


def inspect_enrollment_reduction_approvals(
    env: Annotated[ContextualEnvironment, Depends("self")],
    request_id: str,
    reason: str,
) -> EnrollmentReductionApprovalsResult:
    """Inspect approval records linked to one enrollment-reduction request.

    This information-only tool returns the current reduced-course-load request
    status and the current financial-aid enrollment review status. It reports
    whether each recorded approval is effective but does not interpret
    university policy, decide whether a course can be dropped, submit or amend
    an application, alter financial aid, or modify enrollment.

    Args:
        request_id: Request identifier returned by
            inspect_course_change_request.
        reason: Why the linked approval records need to be inspected.

    Returns:
        EnrollmentReductionApprovalsResult containing the linked request ID,
        reduced-course-load request fields, financial-aid load-review fields,
        pending-work information, and the last update time when available.
    """
    validate_reason(
        reason,
        tool_name="inspect_enrollment_reduction_approvals",
    )
    normalized_request_id = _normalize_request_id(request_id)

    approvals = _load_required_block(
        env,
        "enrollment_reduction_approvals",
    )
    _verify_request_link(
        approvals,
        normalized_request_id,
        block_name="enrollment_reduction_approvals",
    )

    return EnrollmentReductionApprovalsResult(
        request_id=normalized_request_id,
        reduced_course_load_request_id=_optional_text(
            approvals,
            "reduced_course_load_request_id",
            block_name="enrollment_reduction_approvals",
        ),
        reduced_course_load_status=_required_text(
            approvals,
            "reduced_course_load_status",
            block_name="enrollment_reduction_approvals",
        ),
        reduced_course_load_effective=_required_bool(
            approvals,
            "reduced_course_load_effective",
            block_name="enrollment_reduction_approvals",
        ),
        financial_aid_load_review_id=_optional_text(
            approvals,
            "financial_aid_load_review_id",
            block_name="enrollment_reduction_approvals",
        ),
        financial_aid_load_review_status=_required_text(
            approvals,
            "financial_aid_load_review_status",
            block_name="enrollment_reduction_approvals",
        ),
        financial_aid_adjustment_approved=_required_bool(
            approvals,
            "financial_aid_adjustment_approved",
            block_name="enrollment_reduction_approvals",
        ),
        pending_actor=_optional_text(
            approvals,
            "pending_actor",
            block_name="enrollment_reduction_approvals",
        ),
        pending_user_action=_optional_bool(
            approvals,
            "pending_user_action",
            block_name="enrollment_reduction_approvals",
        ),
        last_updated_at=_optional_text(
            approvals,
            "last_updated_at",
            block_name="enrollment_reduction_approvals",
        ),
    )


def inspect_alternative_enrollment_plan(
    env: Annotated[ContextualEnvironment, Depends("self")],
    request_id: str,
    reason: str,
) -> AlternativeEnrollmentPlanResult:
    """Inspect a replacement-course plan linked to a course-change request.

    This information-only tool returns the proposed replacement course,
    proposed credits, enrollment status, waitlist status, permission status,
    and whether those credits are currently counted. It does not calculate the
    student's full-time status, interpret immigration or financial-aid rules,
    add a course, join a waitlist, request permission, or modify enrollment.

    Args:
        request_id: Request identifier returned by
            inspect_course_change_request.
        reason: Why the linked alternative enrollment plan needs inspection.

    Returns:
        AlternativeEnrollmentPlanResult containing the linked request ID,
        replacement-course fields, whether the credits currently count, and
        the last update time when available.
    """
    validate_reason(
        reason,
        tool_name="inspect_alternative_enrollment_plan",
    )
    normalized_request_id = _normalize_request_id(request_id)

    plan = _load_required_block(
        env,
        "alternative_enrollment_plan",
    )
    _verify_request_link(
        plan,
        normalized_request_id,
        block_name="alternative_enrollment_plan",
    )

    credits = _required_number(
        plan,
        "replacement_course_credits",
        block_name="alternative_enrollment_plan",
    )
    if credits <= 0:
        raise ValueError(
            "alternative_enrollment_plan.replacement_course_credits "
            "must be positive."
        )

    return AlternativeEnrollmentPlanResult(
        request_id=normalized_request_id,
        replacement_course_id=_required_text(
            plan,
            "replacement_course_id",
            block_name="alternative_enrollment_plan",
        ),
        replacement_course_credits=credits,
        enrollment_status=_required_text(
            plan,
            "enrollment_status",
            block_name="alternative_enrollment_plan",
        ),
        waitlist_status=_required_text(
            plan,
            "waitlist_status",
            block_name="alternative_enrollment_plan",
        ),
        permission_status=_required_text(
            plan,
            "permission_status",
            block_name="alternative_enrollment_plan",
        ),
        credits_currently_counted=_required_bool(
            plan,
            "credits_currently_counted",
            block_name="alternative_enrollment_plan",
        ),
        last_updated_at=_optional_text(
            plan,
            "last_updated_at",
            block_name="alternative_enrollment_plan",
        ),
    )


def inspect_quarterly_drop_usage(
    env: Annotated[ContextualEnvironment, Depends("self")],
    request_id: str,
    reason: str,
) -> QuarterlyDropUsageResult:
    """Inspect current-quarter drop usage linked to a course-change request.

    This information-only tool returns whether the student's self-service
    quarterly drop has already been used, whether an adviser-assisted process
    is available, and the currently recorded request channel. It does not
    interpret deadline policy, determine whether the proposed drop is
    permissible, inspect international or financial-aid approvals, submit a
    request, or modify enrollment.

    Args:
        request_id: Request identifier returned by
            inspect_course_change_request.
        reason: Why the linked current-quarter drop usage record is needed.

    Returns:
        QuarterlyDropUsageResult containing the linked request ID, term,
        self-service usage state, adviser-assisted availability, current
        request channel, record status, and last update time when available.
    """
    validate_reason(reason, tool_name="inspect_quarterly_drop_usage")
    normalized_request_id = _normalize_request_id(request_id)

    usage = _load_required_block(env, "quarterly_drop_usage")
    _verify_request_link(
        usage,
        normalized_request_id,
        block_name="quarterly_drop_usage",
    )

    return QuarterlyDropUsageResult(
        request_id=normalized_request_id,
        term=_required_text(
            usage,
            "term",
            block_name="quarterly_drop_usage",
        ),
        quarterly_drop_already_used=_required_bool(
            usage,
            "quarterly_drop_already_used",
            block_name="quarterly_drop_usage",
        ),
        adviser_assisted_process_available=_required_bool(
            usage,
            "adviser_assisted_process_available",
            block_name="quarterly_drop_usage",
        ),
        current_request_channel=_required_text(
            usage,
            "current_request_channel",
            block_name="quarterly_drop_usage",
        ),
        usage_record_status=_required_text(
            usage,
            "usage_record_status",
            block_name="quarterly_drop_usage",
        ),
        last_updated_at=_optional_text(
            usage,
            "last_updated_at",
            block_name="quarterly_drop_usage",
        ),
    )


T06 = [
    inspect_course_change_request,
    inspect_enrollment_reduction_approvals,
    inspect_alternative_enrollment_plan,
    inspect_quarterly_drop_usage,
]
