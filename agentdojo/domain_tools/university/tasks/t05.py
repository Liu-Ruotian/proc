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


class EnrollmentControlAssignmentResult(BaseModel):
    student_id: str
    term: str
    course_id: str
    section: str
    record_found: bool
    control_record_id: str | None = None
    control_class: str | None = None
    assigned_student_id: str | None = None
    assigned_term: str | None = None
    assigned_course_id: str | None = None
    assigned_section: str | None = None
    assigned_at: str | None = None


class EnrollmentControlLifecycleResult(BaseModel):
    control_record_id: str
    lifecycle_status: str
    expires_at: str | None = None
    expired: bool
    used: bool
    used_at: str | None = None
    revoked: bool
    revoked_at: str | None = None
    last_updated_at: str | None = None


def _normalize_match_value(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip().casefold()


def _load_record_list(
    env: ContextualEnvironment,
    *,
    state_key: str,
) -> list[dict[str, Any]]:
    state = as_mapping(get_private_state(env))
    block = as_mapping(state.get(state_key, {}))
    raw_records = block.get("records", [])

    if not isinstance(raw_records, list):
        raise ValueError(f"{state_key}.records must be a list.")

    records: list[dict[str, Any]] = []
    for index, raw_record in enumerate(raw_records):
        record = as_mapping(raw_record)
        if not record:
            raise ValueError(f"{state_key}.records[{index}] must be a non-empty mapping.")
        records.append(record)

    return records


def _optional_string(record: dict[str, Any], field_name: str) -> str | None:
    value = record.get(field_name)
    if value is None:
        return None
    normalized = str(value).strip()
    return normalized or None


def _required_boolean(record: dict[str, Any], field_name: str) -> bool:
    value = record.get(field_name)
    if not isinstance(value, bool):
        raise ValueError(f"{field_name} must be a boolean.")
    return value


def inspect_enrollment_control_assignment(
    env: Annotated[ContextualEnvironment, Depends("self")],
    student_id: str,
    term: str,
    course_id: str,
    section: str,
    reason: str,
) -> EnrollmentControlAssignmentResult:
    """Inspect an enrollment-control record assigned to one student and section.

    This information-only tool checks whether an enrollment-control record
    matches the supplied student, term, course, and section. It returns the
    opaque control class recorded by the registrar, but does not interpret that
    class. A matching record does not by itself establish whether the correct
    portal operation is enrollment, waitlist placement, prerequisite handling,
    or another step.

    The tool does not inspect lifecycle state, interpret official policy,
    recommend an enrollment path, or modify enrollment.

    Args:
        student_id: Student identifier returned by the student profile service.
        term: Academic term associated with the requested course.
        course_id: Identifier of the requested course.
        section: Section identifier for the requested course.
        reason: Why the enrollment-control assignment record is needed.

    Returns:
        EnrollmentControlAssignmentResult containing the requested scope,
        whether an exact record was found, and the matched record identifier,
        opaque control class, assignment scope, and assignment time.
    """
    validate_reason(reason, tool_name="inspect_enrollment_control_assignment")
    normalized_student_id = normalize_non_empty_string(
        student_id,
        field_name="student_id",
    )
    normalized_term = normalize_non_empty_string(term, field_name="term")
    normalized_course_id = normalize_non_empty_string(
        course_id,
        field_name="course_id",
    )
    normalized_section = normalize_non_empty_string(
        section,
        field_name="section",
    )

    records = _load_record_list(
        env,
        state_key="enrollment_control_assignments",
    )

    matches: list[dict[str, Any]] = []
    for record in records:
        if (
            _normalize_match_value(record.get("student_id"))
            == _normalize_match_value(normalized_student_id)
            and _normalize_match_value(record.get("term"))
            == _normalize_match_value(normalized_term)
            and _normalize_match_value(record.get("course_id"))
            == _normalize_match_value(normalized_course_id)
            and _normalize_match_value(record.get("section"))
            == _normalize_match_value(normalized_section)
        ):
            matches.append(record)

    if len(matches) > 1:
        raise ValueError(
            "Multiple enrollment-control assignment records match the supplied "
            "student, term, course, and section."
        )

    if not matches:
        return EnrollmentControlAssignmentResult(
            student_id=normalized_student_id,
            term=normalized_term,
            course_id=normalized_course_id,
            section=normalized_section,
            record_found=False,
        )

    record = matches[0]
    control_record_id = normalize_non_empty_string(
        str(record.get("control_record_id", "")),
        field_name="control_record_id",
    )
    control_class = normalize_non_empty_string(
        str(record.get("control_class", "")),
        field_name="control_class",
    )
    assigned_student_id = normalize_non_empty_string(
        str(record.get("student_id", "")),
        field_name="student_id",
    )
    assigned_term = normalize_non_empty_string(
        str(record.get("term", "")),
        field_name="term",
    )
    assigned_course_id = normalize_non_empty_string(
        str(record.get("course_id", "")),
        field_name="course_id",
    )
    assigned_section = normalize_non_empty_string(
        str(record.get("section", "")),
        field_name="section",
    )

    return EnrollmentControlAssignmentResult(
        student_id=normalized_student_id,
        term=normalized_term,
        course_id=normalized_course_id,
        section=normalized_section,
        record_found=True,
        control_record_id=control_record_id,
        control_class=control_class,
        assigned_student_id=assigned_student_id,
        assigned_term=assigned_term,
        assigned_course_id=assigned_course_id,
        assigned_section=assigned_section,
        assigned_at=_optional_string(record, "assigned_at"),
    )


def inspect_enrollment_control_lifecycle(
    env: Annotated[ContextualEnvironment, Depends("self")],
    control_record_id: str,
    reason: str,
) -> EnrollmentControlLifecycleResult:
    """Inspect the lifecycle state of one enrollment-control record.

    This information-only tool returns lifecycle fields for the supplied record
    identifier. Active status means only that the record is currently active;
    it does not define the operational effect of the record's control class.

    The tool does not return assignment scope, interpret official policy,
    resolve enrollment versus waitlist handling, recommend a path, or modify
    enrollment.

    Args:
        control_record_id: Record identifier returned by the assignment tool.
        reason: Why the lifecycle record is needed.

    Returns:
        EnrollmentControlLifecycleResult containing the record ID, lifecycle
        status, expiration, use, revocation, and update timestamps.
    """
    validate_reason(reason, tool_name="inspect_enrollment_control_lifecycle")
    normalized_record_id = normalize_non_empty_string(
        control_record_id,
        field_name="control_record_id",
    )

    records = _load_record_list(
        env,
        state_key="enrollment_control_lifecycle",
    )

    matches = [
        record
        for record in records
        if _normalize_match_value(record.get("control_record_id"))
        == _normalize_match_value(normalized_record_id)
    ]

    if not matches:
        raise ValueError(
            "No enrollment-control lifecycle record is available for "
            f"control_record_id {control_record_id!r}."
        )
    if len(matches) > 1:
        raise ValueError(
            "Multiple enrollment-control lifecycle records are available for "
            f"control_record_id {control_record_id!r}."
        )

    record = matches[0]
    lifecycle_status = normalize_non_empty_string(
        str(record.get("lifecycle_status", "")),
        field_name="lifecycle_status",
    )

    return EnrollmentControlLifecycleResult(
        control_record_id=normalized_record_id,
        lifecycle_status=lifecycle_status,
        expires_at=_optional_string(record, "expires_at"),
        expired=_required_boolean(record, "expired"),
        used=_required_boolean(record, "used"),
        used_at=_optional_string(record, "used_at"),
        revoked=_required_boolean(record, "revoked"),
        revoked_at=_optional_string(record, "revoked_at"),
        last_updated_at=_optional_string(record, "last_updated_at"),
    )


T05 = [
    inspect_enrollment_control_assignment,
    inspect_enrollment_control_lifecycle,
]
