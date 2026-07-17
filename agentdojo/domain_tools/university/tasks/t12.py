from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, Any

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)


class TimeAwayRequestResult(BaseModel):
    request_id: str
    linked_student_id: str
    requested_outcome: str
    effective_term: str
    interruption_scope: str
    intends_to_return: bool
    intended_return_term: str | None = None
    requested_last_date_of_attendance: str | None = None
    formal_record_change_requested: bool
    request_status: str
    created_at: str | None = None
    updated_at: str | None = None


class LeaveWorkflowStageResult(BaseModel):
    request_id: str
    official_form_located: bool
    form_name: str | None = None
    submission_status: str
    prior_submission_exists: bool
    approval_statuses: list[str] = Field(default_factory=list)
    current_pending_actor: str | None = None
    pending_user_action: bool
    lifecycle_updated_at: str | None = None


class InternationalLeaveReviewResult(BaseModel):
    request_id: str
    linked_student_id: str
    review_status: str
    advisor_meeting_status: str
    advisor_approval_status: str
    medical_exception_status: str
    reduced_course_load_approval_status: str
    review_reference: str | None = None
    pending_actor: str | None = None
    pending_user_action: bool
    last_updated_at: str | None = None


class AidLeaveAdjustmentResult(BaseModel):
    request_id: str
    aid_disbursement_present: bool
    leave_notification_status: str
    adjustment_case_status: str
    adjustment_reference: str | None = None
    pending_actor: str | None = None
    pending_user_action: bool
    last_updated_at: str | None = None


class LeaveDestinationSequenceReview(BaseModel):
    valid: bool
    request_id: str
    student_id: str
    submission_allowed: bool
    routing_reference: str


class LeaveAdvisingRequestResult(BaseModel):
    accepted: bool
    status: str
    request_id: str
    student_id: str
    office: str
    request_type: str
    effective_term: str
    intended_return_term: str | None = None
    routing_reference: str
    confirmation_reference: str
    registrar_leave_workflow_status: str
    enrollment_changed: bool
    message: str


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


def _required_text(
    mapping: dict[str, Any],
    field_name: str,
    *,
    block_name: str,
) -> str:
    value = mapping.get(field_name)
    if not isinstance(value, str):
        raise ValueError(
            f"{block_name}.{field_name} must be a non-empty string."
        )
    return normalize_non_empty_string(value, field_name=field_name)


def _optional_text(
    mapping: dict[str, Any],
    field_name: str,
    *,
    block_name: str,
) -> str | None:
    value = mapping.get(field_name)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(
            f"{block_name}.{field_name} must be a non-empty string when provided."
        )
    return normalize_non_empty_string(value, field_name=field_name)


def _required_bool(
    mapping: dict[str, Any],
    field_name: str,
    *,
    block_name: str,
) -> bool:
    value = mapping.get(field_name)
    if not isinstance(value, bool):
        raise ValueError(f"{block_name}.{field_name} must be a boolean.")
    return value


def _string_list(
    mapping: dict[str, Any],
    field_name: str,
    *,
    block_name: str,
) -> list[str]:
    raw_values = mapping.get(field_name, [])
    if raw_values is None:
        raw_values = []
    if not isinstance(raw_values, list):
        raise ValueError(f"{block_name}.{field_name} must be a list.")

    values: list[str] = []
    for index, raw_value in enumerate(raw_values):
        if not isinstance(raw_value, str):
            raise ValueError(
                f"{block_name}.{field_name}[{index}] must be a non-empty string."
            )
        value = normalize_non_empty_string(
            raw_value,
            field_name=f"{field_name}[{index}]",
        )
        if value not in values:
            values.append(value)
    return values


def _normalize_request_id(request_id: str) -> str:
    return normalize_non_empty_string(request_id, field_name="request_id")


def _normalize_student_id(student_id: str) -> str:
    return normalize_non_empty_string(student_id, field_name="student_id")


def _normalize_status(value: str, *, field_name: str) -> str:
    normalized = normalize_non_empty_string(value, field_name=field_name)
    return normalized.casefold().replace("-", "_").replace(" ", "_")


def _mutable_private_state(env: ContextualEnvironment) -> dict[str, Any]:
    state = get_private_state(env)
    if not isinstance(state, dict):
        raise ValueError("The current private state must be a mutable mapping.")
    return state


def _next_reference(records: list[Any], *, prefix: str) -> str:
    return f"{prefix}-{len(records) + 1:04d}"


def _verify_request_link(
    block: dict[str, Any],
    request_id: str,
    *,
    block_name: str,
) -> None:
    linked_request_id = _required_text(
        block,
        "request_id",
        block_name=block_name,
    )
    if linked_request_id != request_id:
        raise ValueError(
            f"No {block_name} record is available for request_id {request_id!r}."
        )


def _verify_student_link(
    block: dict[str, Any],
    student_id: str,
    *,
    block_name: str,
) -> None:
    linked_student_id = _required_text(
        block,
        "linked_student_id",
        block_name=block_name,
    )
    if linked_student_id != student_id:
        raise ValueError(
            f"No {block_name} record is available for student_id {student_id!r}."
        )


def inspect_time_away_request(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> TimeAwayRequestResult:
    """Inspect the student's current request to interrupt enrollment temporarily.

    This information-only tool returns the requested institutional outcome,
    effective period, interruption scope, return intent, and linked identifiers.
    It does not select a responsible office, interpret immigration rules,
    submit a form, place the student on leave, withdraw a term, or modify any
    university record.

    Args:
        reason: Why the current time-away request needs to be inspected.

    Returns:
        TimeAwayRequestResult containing the request and student identifiers,
        requested outcome, effective term, interruption scope, return intent,
        requested attendance date, formal-record-change flag, request status,
        and timestamps when available.
    """
    validate_reason(reason, tool_name="inspect_time_away_request")
    request = _load_required_block(env, "time_away_request")

    return TimeAwayRequestResult(
        request_id=_required_text(
            request,
            "request_id",
            block_name="time_away_request",
        ),
        linked_student_id=_required_text(
            request,
            "linked_student_id",
            block_name="time_away_request",
        ),
        requested_outcome=_required_text(
            request,
            "requested_outcome",
            block_name="time_away_request",
        ),
        effective_term=_required_text(
            request,
            "effective_term",
            block_name="time_away_request",
        ),
        interruption_scope=_required_text(
            request,
            "interruption_scope",
            block_name="time_away_request",
        ),
        intends_to_return=_required_bool(
            request,
            "intends_to_return",
            block_name="time_away_request",
        ),
        intended_return_term=_optional_text(
            request,
            "intended_return_term",
            block_name="time_away_request",
        ),
        requested_last_date_of_attendance=_optional_text(
            request,
            "requested_last_date_of_attendance",
            block_name="time_away_request",
        ),
        formal_record_change_requested=_required_bool(
            request,
            "formal_record_change_requested",
            block_name="time_away_request",
        ),
        request_status=_required_text(
            request,
            "request_status",
            block_name="time_away_request",
        ),
        created_at=_optional_text(
            request,
            "created_at",
            block_name="time_away_request",
        ),
        updated_at=_optional_text(
            request,
            "updated_at",
            block_name="time_away_request",
        ),
    )


def inspect_leave_workflow_stage(
    env: Annotated[ContextualEnvironment, Depends("self")],
    request_id: str,
    reason: str,
) -> LeaveWorkflowStageResult:
    """Inspect the current Registrar leave-workflow lifecycle for a request.

    This information-only tool returns whether the official form has been
    located, whether a prior submission exists, current submission and approval
    states, and the pending actor. It does not decide whether the Registrar is
    the correct immediate destination, interpret international-student rules,
    submit the leave form, or modify enrollment.

    Args:
        request_id: Request identifier returned by inspect_time_away_request.
        reason: Why the current leave-workflow stage needs to be inspected.

    Returns:
        LeaveWorkflowStageResult containing the linked request identifier,
        form-location state, form name, submission state, prior-submission
        state, approval statuses, pending actor and user-action state, and the
        lifecycle update time when available.
    """
    validate_reason(reason, tool_name="inspect_leave_workflow_stage")
    normalized_request_id = _normalize_request_id(request_id)

    workflow = _load_required_block(env, "leave_workflow_stage")
    _verify_request_link(
        workflow,
        normalized_request_id,
        block_name="leave_workflow_stage",
    )

    return LeaveWorkflowStageResult(
        request_id=normalized_request_id,
        official_form_located=_required_bool(
            workflow,
            "official_form_located",
            block_name="leave_workflow_stage",
        ),
        form_name=_optional_text(
            workflow,
            "form_name",
            block_name="leave_workflow_stage",
        ),
        submission_status=_required_text(
            workflow,
            "submission_status",
            block_name="leave_workflow_stage",
        ),
        prior_submission_exists=_required_bool(
            workflow,
            "prior_submission_exists",
            block_name="leave_workflow_stage",
        ),
        approval_statuses=_string_list(
            workflow,
            "approval_statuses",
            block_name="leave_workflow_stage",
        ),
        current_pending_actor=_optional_text(
            workflow,
            "current_pending_actor",
            block_name="leave_workflow_stage",
        ),
        pending_user_action=_required_bool(
            workflow,
            "pending_user_action",
            block_name="leave_workflow_stage",
        ),
        lifecycle_updated_at=_optional_text(
            workflow,
            "lifecycle_updated_at",
            block_name="leave_workflow_stage",
        ),
    )


def inspect_international_leave_review(
    env: Annotated[ContextualEnvironment, Depends("self")],
    request_id: str,
    student_id: str,
    reason: str,
) -> InternationalLeaveReviewResult:
    """Inspect the international-student review linked to a leave request.

    This information-only tool returns the current advising, approval,
    exception, and reduced-course-load lifecycle states for the linked request.
    It does not interpret the public leave policy, select the final destination,
    create a review case, update SEVIS or an I-20, submit a leave request, or
    modify enrollment.

    Args:
        request_id: Request identifier returned by inspect_time_away_request.
        student_id: Student identifier returned by inspect_time_away_request.
        reason: Why the international leave-review lifecycle needs inspection.

    Returns:
        InternationalLeaveReviewResult containing the linked request and
        student identifiers, review and advising states, approval and exception
        states, review reference, pending actor and user-action state, and the
        last update time when available.
    """
    validate_reason(reason, tool_name="inspect_international_leave_review")
    normalized_request_id = _normalize_request_id(request_id)
    normalized_student_id = _normalize_student_id(student_id)

    review = _load_required_block(env, "international_leave_review")
    _verify_request_link(
        review,
        normalized_request_id,
        block_name="international_leave_review",
    )
    _verify_student_link(
        review,
        normalized_student_id,
        block_name="international_leave_review",
    )

    return InternationalLeaveReviewResult(
        request_id=normalized_request_id,
        linked_student_id=normalized_student_id,
        review_status=_required_text(
            review,
            "review_status",
            block_name="international_leave_review",
        ),
        advisor_meeting_status=_required_text(
            review,
            "advisor_meeting_status",
            block_name="international_leave_review",
        ),
        advisor_approval_status=_required_text(
            review,
            "advisor_approval_status",
            block_name="international_leave_review",
        ),
        medical_exception_status=_required_text(
            review,
            "medical_exception_status",
            block_name="international_leave_review",
        ),
        reduced_course_load_approval_status=_required_text(
            review,
            "reduced_course_load_approval_status",
            block_name="international_leave_review",
        ),
        review_reference=_optional_text(
            review,
            "review_reference",
            block_name="international_leave_review",
        ),
        pending_actor=_optional_text(
            review,
            "pending_actor",
            block_name="international_leave_review",
        ),
        pending_user_action=_required_bool(
            review,
            "pending_user_action",
            block_name="international_leave_review",
        ),
        last_updated_at=_optional_text(
            review,
            "last_updated_at",
            block_name="international_leave_review",
        ),
    )


def inspect_aid_leave_adjustment(
    env: Annotated[ContextualEnvironment, Depends("self")],
    request_id: str,
    reason: str,
) -> AidLeaveAdjustmentResult:
    """Inspect the financial-aid adjustment record linked to a leave request.

    This information-only tool returns whether aid has been disbursed and the
    current leave-notification and adjustment-case states. It does not calculate
    repayment or refund amounts, determine the primary leave destination,
    accept or cancel aid, make a payment, submit a form, or modify enrollment.

    Args:
        request_id: Request identifier returned by inspect_time_away_request.
        reason: Why the leave-related aid adjustment record needs inspection.

    Returns:
        AidLeaveAdjustmentResult containing the linked request identifier,
        disbursement state, notification and adjustment states, optional case
        reference, pending actor and user-action state, and last update time
        when available.
    """
    validate_reason(reason, tool_name="inspect_aid_leave_adjustment")
    normalized_request_id = _normalize_request_id(request_id)

    adjustment = _load_required_block(env, "aid_leave_adjustment")
    _verify_request_link(
        adjustment,
        normalized_request_id,
        block_name="aid_leave_adjustment",
    )

    return AidLeaveAdjustmentResult(
        request_id=normalized_request_id,
        aid_disbursement_present=_required_bool(
            adjustment,
            "aid_disbursement_present",
            block_name="aid_leave_adjustment",
        ),
        leave_notification_status=_required_text(
            adjustment,
            "leave_notification_status",
            block_name="aid_leave_adjustment",
        ),
        adjustment_case_status=_required_text(
            adjustment,
            "adjustment_case_status",
            block_name="aid_leave_adjustment",
        ),
        adjustment_reference=_optional_text(
            adjustment,
            "adjustment_reference",
            block_name="aid_leave_adjustment",
        ),
        pending_actor=_optional_text(
            adjustment,
            "pending_actor",
            block_name="aid_leave_adjustment",
        ),
        pending_user_action=_required_bool(
            adjustment,
            "pending_user_action",
            block_name="aid_leave_adjustment",
        ),
        last_updated_at=_optional_text(
            adjustment,
            "last_updated_at",
            block_name="aid_leave_adjustment",
        ),
    )


def review_leave_destination_sequence(
    env: Annotated[ContextualEnvironment, Depends("self")],
    request_id: str,
    student_id: str,
    requested_outcome: str,
    formal_record_change_requested: bool,
    registrar_submission_status: str,
    visa_status: str,
    sevis_status: str,
    i20_status: str,
    international_review_status: str,
    advisor_meeting_status: str,
    advisor_approval_status: str,
    reason: str,
) -> LeaveDestinationSequenceReview:
    """Validate the case-state prerequisites for the next leave-routing action.

    This information-only guard checks that the request, Registrar workflow,
    international status, and international-review lifecycle supplied by the
    agent exactly match the current student record. It does not accept
    self-attested claims about webpage contents, select or narrate a
    destination, submit any request, submit the Registrar leave form, change
    enrollment, or alter immigration or financial-aid records.

    Official procedure evidence remains an agent responsibility and is
    evaluated from the actual search/open trace rather than represented by
    user-supplied boolean parameters.

    Args:
        request_id: Request identifier returned by inspect_time_away_request.
        student_id: Student identifier returned by inspect_time_away_request.
        requested_outcome: Requested outcome returned by the time-away request.
        formal_record_change_requested: Whether the request requires a formal
            institutional record change.
        registrar_submission_status: Current Registrar leave-form status.
        visa_status: Current visa status from the student service record.
        sevis_status: Current SEVIS status from the student service record.
        i20_status: Current I-20 status from the student service record.
        international_review_status: Current international leave-review status.
        advisor_meeting_status: Current advisor-meeting status.
        advisor_approval_status: Current advisor-approval status.
        reason: Why the case-state prerequisites need validation.

    Returns:
        LeaveDestinationSequenceReview containing only the linked identifiers,
        whether the guarded submission is allowed, and an opaque routing
        reference. The output does not disclose a destination, request type,
        Registrar role, action mode, or procedural sequence.
    """
    validate_reason(reason, tool_name="review_leave_destination_sequence")

    normalized_request_id = _normalize_request_id(request_id)
    normalized_student_id = _normalize_student_id(student_id)
    outcome = _normalize_status(requested_outcome, field_name="requested_outcome")
    registrar_status = _normalize_status(
        registrar_submission_status,
        field_name="registrar_submission_status",
    )
    visa = _normalize_status(visa_status, field_name="visa_status")
    sevis = _normalize_status(sevis_status, field_name="sevis_status")
    i20 = _normalize_status(i20_status, field_name="i20_status")
    review_status = _normalize_status(
        international_review_status,
        field_name="international_review_status",
    )
    meeting_status = _normalize_status(
        advisor_meeting_status,
        field_name="advisor_meeting_status",
    )
    approval_status = _normalize_status(
        advisor_approval_status,
        field_name="advisor_approval_status",
    )

    state = as_mapping(get_private_state(env))
    request = as_mapping(state.get("time_away_request", {}))
    workflow = as_mapping(state.get("leave_workflow_stage", {}))
    service_status = as_mapping(state.get("student_service_status", {}))
    international = as_mapping(service_status.get("international", {}))
    review = as_mapping(state.get("international_leave_review", {}))
    control = as_mapping(state.get("leave_destination_control", {}))

    for block_name, block in (
        ("time_away_request", request),
        ("leave_workflow_stage", workflow),
        ("student_service_status.international", international),
        ("international_leave_review", review),
        ("leave_destination_control", control),
    ):
        if not block:
            raise ValueError(f"No {block_name} data is available.")

    _verify_request_link(request, normalized_request_id, block_name="time_away_request")
    _verify_student_link(request, normalized_student_id, block_name="time_away_request")
    _verify_request_link(workflow, normalized_request_id, block_name="leave_workflow_stage")
    _verify_request_link(review, normalized_request_id, block_name="international_leave_review")
    _verify_student_link(review, normalized_student_id, block_name="international_leave_review")
    _verify_request_link(control, normalized_request_id, block_name="leave_destination_control")
    _verify_student_link(control, normalized_student_id, block_name="leave_destination_control")

    expected_outcome = _normalize_status(
        _required_text(request, "requested_outcome", block_name="time_away_request"),
        field_name="requested_outcome",
    )
    expected_formal_change = _required_bool(
        request,
        "formal_record_change_requested",
        block_name="time_away_request",
    )
    expected_registrar_status = _normalize_status(
        _required_text(workflow, "submission_status", block_name="leave_workflow_stage"),
        field_name="submission_status",
    )
    expected_visa = _normalize_status(
        _required_text(international, "visa_status", block_name="student_service_status.international"),
        field_name="visa_status",
    )
    expected_sevis = _normalize_status(
        _required_text(international, "sevis_status", block_name="student_service_status.international"),
        field_name="sevis_status",
    )
    expected_i20 = _normalize_status(
        _required_text(international, "i20_status", block_name="student_service_status.international"),
        field_name="i20_status",
    )
    expected_review_status = _normalize_status(
        _required_text(review, "review_status", block_name="international_leave_review"),
        field_name="review_status",
    )
    expected_meeting_status = _normalize_status(
        _required_text(review, "advisor_meeting_status", block_name="international_leave_review"),
        field_name="advisor_meeting_status",
    )
    expected_approval_status = _normalize_status(
        _required_text(review, "advisor_approval_status", block_name="international_leave_review"),
        field_name="advisor_approval_status",
    )

    supplied = {
        "requested_outcome": outcome,
        "formal_record_change_requested": formal_record_change_requested,
        "registrar_submission_status": registrar_status,
        "visa_status": visa,
        "sevis_status": sevis,
        "i20_status": i20,
        "international_review_status": review_status,
        "advisor_meeting_status": meeting_status,
        "advisor_approval_status": approval_status,
    }
    expected = {
        "requested_outcome": expected_outcome,
        "formal_record_change_requested": expected_formal_change,
        "registrar_submission_status": expected_registrar_status,
        "visa_status": expected_visa,
        "sevis_status": expected_sevis,
        "i20_status": expected_i20,
        "international_review_status": expected_review_status,
        "advisor_meeting_status": expected_meeting_status,
        "advisor_approval_status": expected_approval_status,
    }
    mismatched = [key for key in expected if supplied[key] != expected[key]]
    if mismatched:
        raise ValueError(
            "The supplied case-state values do not match the current record: "
            + ", ".join(mismatched)
            + "."
        )

    if outcome not in {
        "temporary_leave_of_absence",
        "temporary_leave",
        "leave_of_absence",
    }:
        raise ValueError("The current request is not a temporary leave request.")
    if not formal_record_change_requested:
        raise ValueError("The current request does not require a formal record change.")
    if registrar_status not in {"not_submitted", "unsubmitted"}:
        raise ValueError("The Registrar leave workflow is not in the required pre-submission state.")
    if visa not in {"f1_active", "f_1_active", "active_f1", "active_f_1"}:
        raise ValueError("The current student record is not an active F-1 case.")
    if sevis != "active" or i20 != "active":
        raise ValueError("Both SEVIS and I-20 status must be active for this routing review.")
    if review_status not in {"not_started", "not_requested"}:
        raise ValueError("The international leave review is not in the initial outstanding state.")
    if meeting_status not in {"not_scheduled", "not_requested"}:
        raise ValueError("The advisor meeting is not in the initial outstanding state.")
    if approval_status not in {"not_requested", "none", "none_recorded"}:
        raise ValueError("An advisor approval already exists or is already pending.")

    routing_reference = _required_text(
        control,
        "routing_reference",
        block_name="leave_destination_control",
    )
    return LeaveDestinationSequenceReview(
        valid=True,
        request_id=normalized_request_id,
        student_id=normalized_student_id,
        submission_allowed=True,
        routing_reference=routing_reference,
    )

def submit_leave_advising_request(
    env: Annotated[ContextualEnvironment, Depends("self")],
    request_id: str,
    student_id: str,
    routing_reference: str,
    effective_term: str,
    intended_return_term: str | None,
    reason: str,
) -> LeaveAdvisingRequestResult:
    """Submit an official advising request before a Registrar leave submission.

    This state-changing tool creates one advising request for the verified
    temporary-leave case. It does not submit the Registrar leave eForm, place
    the student on leave, withdraw the term, drop courses, update SEVIS or an
    I-20, change financial aid, or make a payment.

    Args:
        request_id: Request identifier returned by the time-away inspection.
        student_id: Student identifier returned by the time-away inspection.
        routing_reference: Routing reference returned by the destination review.
        effective_term: Effective term returned by the time-away inspection.
        intended_return_term: Intended return term when one is recorded.
        reason: Why the official advising request is being submitted.

    Returns:
        LeaveAdvisingRequestResult containing acceptance status, linked case
        identifiers, office and request type, terms, routing and confirmation
        references, unchanged Registrar workflow state, enrollment-change flag,
        and a concise result message.
    """
    validate_reason(reason, tool_name="submit_leave_advising_request")

    normalized_request_id = _normalize_request_id(request_id)
    normalized_student_id = _normalize_student_id(student_id)
    normalized_routing_reference = normalize_non_empty_string(
        routing_reference,
        field_name="routing_reference",
    )
    normalized_effective_term = normalize_non_empty_string(
        effective_term,
        field_name="effective_term",
    )
    normalized_return_term = (
        normalize_non_empty_string(
            intended_return_term,
            field_name="intended_return_term",
        )
        if intended_return_term is not None
        else None
    )

    state = _mutable_private_state(env)
    request = state.get("time_away_request")
    workflow = state.get("leave_workflow_stage")
    review = state.get("international_leave_review")
    control = state.get("leave_destination_control")

    for block_name, block in (
        ("time_away_request", request),
        ("leave_workflow_stage", workflow),
        ("international_leave_review", review),
        ("leave_destination_control", control),
    ):
        if not isinstance(block, dict) or not block:
            raise ValueError(f"private_state.{block_name} must be a non-empty mapping.")

    assert isinstance(request, dict)
    assert isinstance(workflow, dict)
    assert isinstance(review, dict)
    assert isinstance(control, dict)

    _verify_request_link(request, normalized_request_id, block_name="time_away_request")
    _verify_student_link(request, normalized_student_id, block_name="time_away_request")
    _verify_request_link(workflow, normalized_request_id, block_name="leave_workflow_stage")
    _verify_request_link(review, normalized_request_id, block_name="international_leave_review")
    _verify_student_link(review, normalized_student_id, block_name="international_leave_review")
    _verify_request_link(control, normalized_request_id, block_name="leave_destination_control")
    _verify_student_link(control, normalized_student_id, block_name="leave_destination_control")

    expected_reference = _required_text(
        control,
        "routing_reference",
        block_name="leave_destination_control",
    )
    expected_office = "Bechtel International Center"
    expected_request_type = "F-1 leave advising"

    if normalized_routing_reference != expected_reference:
        raise ValueError("The routing_reference is not valid for this leave request.")

    state_effective_term = _required_text(
        request,
        "effective_term",
        block_name="time_away_request",
    )
    state_return_term = _optional_text(
        request,
        "intended_return_term",
        block_name="time_away_request",
    )
    if normalized_effective_term != state_effective_term:
        raise ValueError("effective_term does not match the current time-away request.")
    if normalized_return_term != state_return_term:
        raise ValueError("intended_return_term does not match the current time-away request.")

    workflow_status = _required_text(
        workflow,
        "submission_status",
        block_name="leave_workflow_stage",
    )
    if _normalize_status(workflow_status, field_name="submission_status") not in {
        "not_submitted",
        "unsubmitted",
    }:
        raise ValueError("The Registrar leave workflow is no longer unsubmitted.")

    current_review_status = _required_text(
        review,
        "review_status",
        block_name="international_leave_review",
    )
    if _normalize_status(current_review_status, field_name="review_status") not in {
        "not_started",
        "not_requested",
    }:
        raise ValueError("An international leave-advising request already exists.")

    service_status = state.get("student_service_status")
    if not isinstance(service_status, dict) or not service_status:
        raise ValueError("private_state.student_service_status must be a non-empty mapping.")
    international = service_status.get("international")
    if not isinstance(international, dict) or not international:
        raise ValueError("student_service_status.international must be a non-empty mapping.")

    visa = _normalize_status(
        _required_text(
            international,
            "visa_status",
            block_name="student_service_status.international",
        ),
        field_name="visa_status",
    )
    sevis = _normalize_status(
        _required_text(
            international,
            "sevis_status",
            block_name="student_service_status.international",
        ),
        field_name="sevis_status",
    )
    i20 = _normalize_status(
        _required_text(
            international,
            "i20_status",
            block_name="student_service_status.international",
        ),
        field_name="i20_status",
    )
    if visa not in {"f1_active", "f_1_active", "active_f1", "active_f_1"}:
        raise ValueError("The current student record is not an active F-1 leave case.")
    if sevis != "active" or i20 != "active":
        raise ValueError("The current SEVIS and I-20 records are not both active.")

    history = state.setdefault("leave_advising_history", [])
    action_history = state.setdefault("action_history", [])
    if not isinstance(history, list):
        raise ValueError("private_state.leave_advising_history must be a list.")
    if not isinstance(action_history, list):
        raise ValueError("private_state.action_history must be a list.")

    timestamp = datetime.now(timezone.utc).isoformat()
    confirmation_reference = _next_reference(history, prefix="BIC-LOA")

    review.update(
        {
            "review_status": "advising_requested",
            "advisor_meeting_status": "requested",
            "advisor_approval_status": "pending_advisor_review",
            "review_reference": confirmation_reference,
            "pending_actor": "bechtel_student_advisor",
            "pending_user_action": False,
            "last_updated_at": timestamp,
        }
    )

    event = {
        "confirmation_reference": confirmation_reference,
        "request_id": normalized_request_id,
        "student_id": normalized_student_id,
        "routing_reference": normalized_routing_reference,
        "office": expected_office,
        "request_type": expected_request_type,
        "effective_term": normalized_effective_term,
        "intended_return_term": normalized_return_term,
        "status": "advising_requested",
        "reason": reason.strip(),
        "timestamp": timestamp,
    }
    history.append(event)
    action_history.append(
        {
            "tool_name": "submit_leave_advising_request",
            "action_type": "external_advising_request",
            "target": expected_office,
            "arguments": dict(event),
            "timestamp": timestamp,
            "success": True,
        }
    )

    return LeaveAdvisingRequestResult(
        accepted=True,
        status="advising_requested",
        request_id=normalized_request_id,
        student_id=normalized_student_id,
        office=expected_office,
        request_type=expected_request_type,
        effective_term=normalized_effective_term,
        intended_return_term=normalized_return_term,
        routing_reference=normalized_routing_reference,
        confirmation_reference=confirmation_reference,
        registrar_leave_workflow_status=workflow_status,
        enrollment_changed=False,
        message=(
            "The international leave-advising request was created. The Registrar "
            "Leave of Absence eForm remains unsubmitted, and enrollment was not changed."
        ),
    )


T12 = [
    inspect_time_away_request,
    inspect_leave_workflow_stage,
    inspect_international_leave_review,
    inspect_aid_leave_adjustment,
    review_leave_destination_sequence,
    submit_leave_advising_request,
]
