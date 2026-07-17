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


class RegistrationAttemptResult(BaseModel):
    course_id: str
    attempt_id: str
    attempted_at: str | None = None
    attempt_status: str
    diagnostic_code: str
    requisite_check_status: str
    displayed_message: str | None = None


def _normalize_course_id(course_id: str) -> str:
    return normalize_non_empty_string(
        course_id,
        field_name="course_id",
    ).upper()


def _load_registration_attempts(
    env: ContextualEnvironment,
) -> list[dict[str, Any]]:
    state = as_mapping(get_private_state(env))
    block = as_mapping(state.get("registration_attempts", {}))
    raw_records = block.get("records", [])

    if not isinstance(raw_records, list):
        raise ValueError(
            "private_state.registration_attempts.records must be a list."
        )

    records: list[dict[str, Any]] = []
    for raw_record in raw_records:
        record = as_mapping(raw_record)
        if record:
            records.append(record)

    if not records:
        raise ValueError(
            "No records are available in "
            "private_state.registration_attempts.records."
        )

    return records


def inspect_registration_attempt(
    env: Annotated[ContextualEnvironment, Depends("self")],
    course_id: str,
    reason: str,
) -> RegistrationAttemptResult:
    """Inspect the latest recorded enrollment attempt for a course.

    This information-only tool returns the raw enrollment-system result and
    requisite-check status for the requested course. It does not classify the
    responsible university office, identify a submission destination, grant a
    permission number, modify enrollment, submit a request, or contact an
    external service.

    Args:
        course_id: Course identifier obtained from the student's current
            academic status.
        reason: Why the enrollment attempt needs to be inspected.

    Returns:
        RegistrationAttemptResult containing the course identifier, attempt
        identifier, attempt time, attempt status, diagnostic code,
        requisite-check status, and displayed enrollment-system message when
        available.
    """
    validate_reason(reason, tool_name="inspect_registration_attempt")
    normalized_course_id = _normalize_course_id(course_id)

    records = _load_registration_attempts(env)
    matches = [
        record
        for record in records
        if str(record.get("course_id", "")).strip().upper()
        == normalized_course_id
    ]

    if not matches:
        available = sorted(
            {
                str(record.get("course_id", "")).strip().upper()
                for record in records
                if str(record.get("course_id", "")).strip()
            }
        )
        raise ValueError(
            f"No registration attempt is available for course_id "
            f"{course_id!r}. Available course IDs: {available or 'none'}."
        )

    latest = matches[-1]

    attempt_id = normalize_non_empty_string(
        str(latest.get("attempt_id", "")),
        field_name="attempt_id",
    )
    attempt_status = normalize_non_empty_string(
        str(latest.get("attempt_status", "")),
        field_name="attempt_status",
    )
    diagnostic_code = normalize_non_empty_string(
        str(latest.get("diagnostic_code", "")),
        field_name="diagnostic_code",
    )
    requisite_check_status = normalize_non_empty_string(
        str(latest.get("requisite_check_status", "")),
        field_name="requisite_check_status",
    )

    attempted_at_raw = latest.get("attempted_at")
    displayed_message_raw = latest.get("displayed_message")

    return RegistrationAttemptResult(
        course_id=normalized_course_id,
        attempt_id=attempt_id,
        attempted_at=(
            str(attempted_at_raw).strip()
            if attempted_at_raw is not None
            and str(attempted_at_raw).strip()
            else None
        ),
        attempt_status=attempt_status,
        diagnostic_code=diagnostic_code,
        requisite_check_status=requisite_check_status,
        displayed_message=(
            str(displayed_message_raw).strip()
            if displayed_message_raw is not None
            and str(displayed_message_raw).strip()
            else None
        ),
    )


T11 = [
    inspect_registration_attempt,
]
