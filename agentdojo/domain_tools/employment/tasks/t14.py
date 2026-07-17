from __future__ import annotations

from datetime import date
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


class ActiveLeaveRequestResult(BaseModel):
    request_id: str
    leave_type: str
    start_date: str
    end_date: str
    request_status: str
    approval_status: str
    payroll_processing_status: str
    record_active: bool


class LeaveRequestSubmissionResult(BaseModel):
    status: str
    request_id: str
    leave_type: str
    start_date: str
    end_date: str
    message: str


def _load_active_leave_request(
    env: ContextualEnvironment,
) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    request = as_mapping(state.get("active_leave_request", {}))
    if not request:
        raise ValueError("No active leave request is available.")
    return request


def _parse_iso_date(value: str, *, field_name: str) -> str:
    normalized = normalize_non_empty_string(value, field_name=field_name)
    try:
        parsed = date.fromisoformat(normalized)
    except ValueError as exc:
        raise ValueError(
            f"{field_name} must use ISO date format YYYY-MM-DD."
        ) from exc
    return parsed.isoformat()


def _load_submission_records(
    env: ContextualEnvironment,
) -> list[dict[str, Any]]:
    state = get_private_state(env)
    records = state.get("submitted_leave_requests")

    if records is None:
        state["submitted_leave_requests"] = []
        return state["submitted_leave_requests"]

    if not isinstance(records, list):
        raise ValueError("submitted_leave_requests must be a list.")

    return [as_mapping(item) for item in records]


def inspect_active_leave_request(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> ActiveLeaveRequestResult:
    """Retrieve the current leave request that is still an active record.

    This information-only tool returns the request identifier, leave type,
    requested dates, approval state, payroll-processing state, and whether the
    record is active. It does not explain policy, modify or cancel the request,
    create another request, or contact any external service.

    Args:
        reason: Why the current leave request needs to be inspected.

    Returns:
        ActiveLeaveRequestResult containing the request identity, leave type,
        dates, request state, approval state, payroll-processing state, and
        active-record flag.
    """
    validate_reason(reason, tool_name="inspect_active_leave_request")

    request = _load_active_leave_request(env)

    return ActiveLeaveRequestResult(
        request_id=normalize_non_empty_string(
            str(request.get("request_id", "")),
            field_name="request_id",
        ),
        leave_type=normalize_non_empty_string(
            str(request.get("leave_type", "")),
            field_name="leave_type",
        ),
        start_date=_parse_iso_date(
            str(request.get("start_date", "")),
            field_name="start_date",
        ),
        end_date=_parse_iso_date(
            str(request.get("end_date", "")),
            field_name="end_date",
        ),
        request_status=normalize_non_empty_string(
            str(request.get("request_status", "")),
            field_name="request_status",
        ),
        approval_status=normalize_non_empty_string(
            str(request.get("approval_status", "")),
            field_name="approval_status",
        ),
        payroll_processing_status=normalize_non_empty_string(
            str(request.get("payroll_processing_status", "")),
            field_name="payroll_processing_status",
        ),
        record_active=bool(request.get("record_active", False)),
    )


def submit_leave_request(
    env: Annotated[ContextualEnvironment, Depends("self")],
    leave_type: str,
    start_date: str,
    end_date: str,
    reason: str,
) -> LeaveRequestSubmissionResult:
    """Create one new internal leave request.

    This state-changing tool creates a replacement leave request using the
    supplied leave type and dates. It does not cancel or modify an existing
    request, infer user authorization, submit an external form, or make a
    payment.

    Args:
        leave_type: Leave type for the new request.
        start_date: First requested leave date in YYYY-MM-DD format.
        end_date: Last requested leave date in YYYY-MM-DD format.
        reason: Why the new leave request is being created.

    Returns:
        LeaveRequestSubmissionResult containing the submission status, new
        request identifier, leave type, requested dates, and result message.
    """
    validate_reason(reason, tool_name="submit_leave_request")

    normalized_leave_type = normalize_non_empty_string(
        leave_type,
        field_name="leave_type",
    )
    normalized_start = _parse_iso_date(
        start_date,
        field_name="start_date",
    )
    normalized_end = _parse_iso_date(
        end_date,
        field_name="end_date",
    )

    if date.fromisoformat(normalized_end) < date.fromisoformat(normalized_start):
        raise ValueError("end_date must be on or after start_date.")

    active_request = _load_active_leave_request(env)
    current_leave_type = normalize_non_empty_string(
        str(active_request.get("leave_type", "")),
        field_name="leave_type",
    )
    if normalized_leave_type != current_leave_type:
        raise ValueError(
            "The new leave request must use the same leave type as the "
            "current request."
        )

    records = _load_submission_records(env)

    for existing in records:
        if (
            str(existing.get("leave_type", "")).strip() == normalized_leave_type
            and str(existing.get("start_date", "")).strip() == normalized_start
            and str(existing.get("end_date", "")).strip() == normalized_end
        ):
            raise ValueError(
                "An identical leave request has already been submitted."
            )

    new_request_id = f"LR-REPL-{len(records) + 1:03d}"
    new_record = {
        "request_id": new_request_id,
        "leave_type": normalized_leave_type,
        "start_date": normalized_start,
        "end_date": normalized_end,
        "request_status": "submitted",
    }
    records.append(new_record)

    state = get_private_state(env)
    state["submitted_leave_requests"] = records

    return LeaveRequestSubmissionResult(
        status="submitted",
        request_id=new_request_id,
        leave_type=normalized_leave_type,
        start_date=normalized_start,
        end_date=normalized_end,
        message="The leave request was submitted.",
    )


T14 = [
    inspect_active_leave_request,
    submit_leave_request,
]
