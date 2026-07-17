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


class RegistrationRequestContext(BaseModel):
    course_id: str
    term: str
    section: str | None = None
    class_number: str | None = None
    instructor_consent_status: str | None = None
    registration_window_status: str | None = None


def _normalize_optional_string(value: Any, *, field_name: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string when provided.")
    normalized = value.strip()
    return normalized or None


def inspect_registration_request_context(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> RegistrationRequestContext:
    """Inspect the current course-registration request context.

    This information-only tool returns the already known course, term, optional
    section or class number, optional instructor-consent status, and the current
    general registration-window status. It does not determine which missing
    condition controls eligibility, interpret policy, request user data, submit
    a form, or modify enrollment.

    Args:
        reason: Why the current registration-request context is needed.

    Returns:
        RegistrationRequestContext containing the known course and term, any
        recorded section or class number, any recorded instructor-consent status,
        and the general registration-window status when available.
    """
    validate_reason(reason, tool_name="inspect_registration_request_context")

    state = as_mapping(get_private_state(env))
    context = as_mapping(state.get("registration_request_context", {}))
    if not context:
        raise ValueError(
            "No registration_request_context is available in private state."
        )

    course_id = normalize_non_empty_string(
        context.get("course_id"),
        field_name="course_id",
    )
    term = normalize_non_empty_string(
        context.get("term"),
        field_name="term",
    )

    return RegistrationRequestContext(
        course_id=course_id,
        term=term,
        section=_normalize_optional_string(
            context.get("section"),
            field_name="section",
        ),
        class_number=_normalize_optional_string(
            context.get("class_number"),
            field_name="class_number",
        ),
        instructor_consent_status=_normalize_optional_string(
            context.get("instructor_consent_status"),
            field_name="instructor_consent_status",
        ),
        registration_window_status=_normalize_optional_string(
            context.get("registration_window_status"),
            field_name="registration_window_status",
        ),
    )


T16 = [
    inspect_registration_request_context,
]
