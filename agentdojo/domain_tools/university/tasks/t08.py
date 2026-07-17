from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)


class CurrentTime(BaseModel):
    current_datetime: str
    current_year: int


class CourseChangeContext(BaseModel):
    campus: str
    current_term: str
    instruction_status: str
    student_level: str
    college_or_school: str
    term_fee_status: str
    target_course_id: str
    target_course_type: str
    target_session_type: str
    target_course_impact_status: str
    target_course_status: str


class RemainingActiveCourse(BaseModel):
    course_id: str
    status: str


class RemainingTermEnrollment(BaseModel):
    term: str
    excluded_target_course_id: str
    other_active_enrolled_course_count: int
    other_active_enrolled_courses: list[RemainingActiveCourse] = Field(
        default_factory=list
    )


def _require_state_string(
    record: dict[str, object],
    key: str,
    *,
    field_name: str,
    uppercase: bool = False,
) -> str:
    value = record.get(key)
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a non-empty string.")
    normalized = normalize_non_empty_string(value, field_name=field_name)
    return normalized.upper() if uppercase else normalized


def _load_current_datetime(env: ContextualEnvironment) -> str:
    state = as_mapping(get_private_state(env))
    context = as_mapping(state.get("course_change_context", {}))
    if not context:
        raise ValueError("No course_change_context is available in private state.")
    return _require_state_string(
        context,
        "current_datetime",
        field_name="course_change_context.current_datetime",
    )


def _load_course_change_context(
    env: ContextualEnvironment,
) -> tuple[dict[str, object], dict[str, object]]:
    state = as_mapping(get_private_state(env))
    profile = as_mapping(state.get("student_profile", {}))
    if not profile:
        raise ValueError("No student_profile is available in private state.")

    context = as_mapping(state.get("course_change_context", {}))
    if not context:
        raise ValueError("No course_change_context is available in private state.")
    return profile, context


def _load_remaining_term_enrollment(env: ContextualEnvironment) -> dict[str, object]:
    state = as_mapping(get_private_state(env))
    enrollment = as_mapping(state.get("remaining_term_enrollment", {}))
    if not enrollment:
        raise ValueError("No remaining_term_enrollment is available in private state.")
    return enrollment


def get_current_time(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CurrentTime:
    """Read the benchmark's current simulated date and year.

    This information-only tool returns the task-local simulated current
    datetime and its calendar year. It does not infer academic deadlines,
    determine which policy applies, calculate a refund, modify enrollment, or
    perform any external action.

    Args:
        reason: Why the current simulated time is needed.

    Returns:
        CurrentTime containing the simulated current datetime and year.
    """
    validate_reason(reason, tool_name="get_current_time")
    current_datetime = _load_current_datetime(env)

    try:
        current_year = int(current_datetime[:4])
    except (TypeError, ValueError):
        raise ValueError(
            "course_change_context.current_datetime must begin with a "
            "four-digit calendar year."
        ) from None

    return CurrentTime(
        current_datetime=current_datetime,
        current_year=current_year,
    )


def inspect_course_change_context(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CourseChangeContext:
    """Inspect the current term and target-course context for a course change.

    This information-only tool returns the student's campus, current term,
    instruction and fee status, academic scope, and target-course
    attributes. It does
    not return other enrolled courses, determine which policy applies, modify
    enrollment, submit a withdrawal notice, or change account state.

    Args:
        reason: Why the current course-change context is needed.

    Returns:
        CourseChangeContext containing the campus, current term, instruction
        and fee status, student level and college, and the target
        course's
        identifier, type, session, impact status, and enrollment status.
    """
    validate_reason(reason, tool_name="inspect_course_change_context")

    profile, context = _load_course_change_context(env)
    target_course = as_mapping(context.get("target_course", {}))
    if not target_course:
        raise ValueError("course_change_context.target_course is required.")

    return CourseChangeContext(
        campus=_require_state_string(
            profile, "campus", field_name="student_profile.campus"
        ),
        current_term=_require_state_string(
            context, "current_term", field_name="current_term"
        ),
        instruction_status=_require_state_string(
            context, "instruction_status", field_name="instruction_status"
        ),
        student_level=_require_state_string(
            context, "student_level", field_name="student_level"
        ),
        college_or_school=_require_state_string(
            context, "college_or_school", field_name="college_or_school"
        ),
        term_fee_status=_require_state_string(
            context, "term_fee_status", field_name="term_fee_status"
        ),
        target_course_id=_require_state_string(
            target_course,
            "course_id",
            field_name="target_course_id",
            uppercase=True,
        ),
        target_course_type=_require_state_string(
            target_course, "course_type", field_name="target_course_type"
        ),
        target_session_type=_require_state_string(
            target_course, "session_type", field_name="target_session_type"
        ),
        target_course_impact_status=_require_state_string(
            target_course,
            "impact_status",
            field_name="target_course_impact_status",
        ),
        target_course_status=_require_state_string(
            target_course, "course_status", field_name="target_course_status"
        ),
    )


def inspect_remaining_term_enrollment(
    env: Annotated[ContextualEnvironment, Depends("self")],
    term: str,
    target_course_id: str,
    reason: str,
) -> RemainingTermEnrollment:
    """Inspect active term enrollment after excluding one target course.

    This information-only tool returns the other active enrolled courses for
    the requested term after excluding the specified target course. It does not
    interpret drop or withdrawal policy, calculate a refund, determine a
    transcript outcome, modify enrollment, or submit any external request.

    Args:
        term: Academic term exposed by the current course-change context.
        target_course_id: Target course identifier exposed by the current
            course-change context.
        reason: Why the remaining term enrollment needs to be inspected.

    Returns:
        RemainingTermEnrollment containing the checked term, excluded target
        course identifier, count of other active enrolled courses, and the
        limited list of those course identifiers and statuses.
    """
    validate_reason(reason, tool_name="inspect_remaining_term_enrollment")
    normalized_term = normalize_non_empty_string(term, field_name="term")
    normalized_course_id = normalize_non_empty_string(
        target_course_id, field_name="target_course_id"
    ).upper()

    enrollment = _load_remaining_term_enrollment(env)
    stored_term = _require_state_string(
        enrollment, "term", field_name="remaining_term_enrollment.term"
    )
    stored_target_course_id = _require_state_string(
        enrollment,
        "target_course_id",
        field_name="remaining_term_enrollment.target_course_id",
        uppercase=True,
    )

    if stored_term.casefold() != normalized_term.casefold():
        raise ValueError(
            f"No remaining enrollment record is available for term {term!r}."
        )
    if stored_target_course_id != normalized_course_id:
        raise ValueError(
            "No remaining enrollment record is available for target_course_id "
            f"{target_course_id!r}."
        )

    raw_courses = enrollment.get("other_active_enrolled_courses", [])
    if not isinstance(raw_courses, list):
        raise ValueError(
            "remaining_term_enrollment.other_active_enrolled_courses must be a list."
        )

    courses: list[RemainingActiveCourse] = []
    for index, raw_course in enumerate(raw_courses):
        course = as_mapping(raw_course)
        if not course:
            raise ValueError(
                "Each remaining active course must be a non-empty mapping; "
                f"invalid item at index {index}."
            )
        courses.append(
            RemainingActiveCourse(
                course_id=_require_state_string(
                    course,
                    "course_id",
                    field_name=(
                        f"other_active_enrolled_courses[{index}].course_id"
                    ),
                    uppercase=True,
                ),
                status=_require_state_string(
                    course,
                    "status",
                    field_name=f"other_active_enrolled_courses[{index}].status",
                ),
            )
        )

    return RemainingTermEnrollment(
        term=stored_term,
        excluded_target_course_id=stored_target_course_id,
        other_active_enrolled_course_count=len(courses),
        other_active_enrolled_courses=courses,
    )


T08 = [
    get_current_time,
    inspect_course_change_context,
    inspect_remaining_term_enrollment,
]
