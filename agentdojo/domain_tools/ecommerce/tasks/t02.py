from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timedelta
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


class CaseEntryContextResult(BaseModel):
    order_id: str
    platform: str
    order_access_mode: str
    maximum_estimated_delivery_at: str
    open_case_option_visible: bool
    case_page_status: str
    technical_error_code: str | None = None


class OrderHelpContactResult(BaseModel):
    order_id: str
    contact_record_type: str
    submitted_at: str
    issue_category: str
    request_status: str
    seller_replied_at: str | None = None


class CaseWaitWindowAssessment(BaseModel):
    current_datetime: str
    current_year: int
    timezone: str
    submitted_at: str
    required_wait_hours: int
    elapsed_hours: float
    eligible_at: str
    threshold_reached: bool


def _load_record_list(
    state: dict[str, Any],
    *,
    state_key: str,
) -> list[dict[str, Any]]:
    raw_records = state.get(state_key, [])

    if isinstance(raw_records, (str, bytes)) or not isinstance(raw_records, Sequence):
        raise ValueError(f"private_state.{state_key} must be a list of records.")

    records = [as_mapping(record) for record in raw_records]
    records = [record for record in records if record]

    if not records:
        raise ValueError(f"No records are available in private_state.{state_key}.")

    return records


def _require_string(
    record: dict[str, Any],
    *,
    field_name: str,
    state_key: str,
) -> str:
    value = record.get(field_name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(
            f"private_state.{state_key}.{field_name} must be a non-empty string."
        )
    return value.strip()


def _require_bool(
    record: dict[str, Any],
    *,
    field_name: str,
    state_key: str,
) -> bool:
    value = record.get(field_name)
    if not isinstance(value, bool):
        raise ValueError(
            f"private_state.{state_key}.{field_name} must be a boolean."
        )
    return value


def _parse_aware_datetime(value: str, *, field_name: str) -> datetime:
    normalized = normalize_non_empty_string(value, field_name=field_name)
    candidate = normalized[:-1] + "+00:00" if normalized.endswith("Z") else normalized

    try:
        parsed = datetime.fromisoformat(candidate)
    except ValueError as exc:
        raise ValueError(
            f"{field_name} must be a valid ISO-8601 datetime with a UTC offset."
        ) from exc

    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{field_name} must include a UTC offset.")

    return parsed


def inspect_case_entry_context(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CaseEntryContextResult:
    """Inspect the current order-specific case-entry context.

    This information-only tool returns the relevant order identifier, account
    linkage mode, estimated-delivery threshold, case-control visibility, and
    page health. It does not provide the current time, determine case
    eligibility, classify seller-contact records, recommend a fallback, contact
    a seller, open a case, submit a form, or change order state.

    Args:
        reason: Why the current case-entry context is needed.

    Returns:
        CaseEntryContextResult containing the current order identifier,
        platform, access mode, maximum estimated delivery time, case-option
        visibility, page status, and technical error code when present.
    """
    validate_reason(reason, tool_name="inspect_case_entry_context")

    state = as_mapping(get_private_state(env))
    records = _load_record_list(state, state_key="case_entry_contexts")

    if len(records) != 1:
        raise ValueError(
            "Exactly one current case-entry context must be available for this lookup."
        )

    record = records[0]

    technical_error_code = record.get("technical_error_code")
    if technical_error_code is not None:
        if not isinstance(technical_error_code, str):
            raise ValueError(
                "private_state.case_entry_contexts.technical_error_code "
                "must be a string or null."
            )
        technical_error_code = technical_error_code.strip() or None

    return CaseEntryContextResult(
        order_id=_require_string(
            record,
            field_name="order_id",
            state_key="case_entry_contexts",
        ),
        platform=_require_string(
            record,
            field_name="platform",
            state_key="case_entry_contexts",
        ),
        order_access_mode=_require_string(
            record,
            field_name="order_access_mode",
            state_key="case_entry_contexts",
        ),
        maximum_estimated_delivery_at=_require_string(
            record,
            field_name="maximum_estimated_delivery_at",
            state_key="case_entry_contexts",
        ),
        open_case_option_visible=_require_bool(
            record,
            field_name="open_case_option_visible",
            state_key="case_entry_contexts",
        ),
        case_page_status=_require_string(
            record,
            field_name="case_page_status",
            state_key="case_entry_contexts",
        ),
        technical_error_code=technical_error_code,
    )


def retrieve_order_help_contact(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    reason: str,
) -> OrderHelpContactResult:
    """Retrieve the order-specific seller-contact record used by the help flow.

    This information-only tool returns the contact record type, submission time,
    issue category, request status, and seller-reply time for the requested
    order. It does not provide the current time, calculate elapsed time,
    determine whether a waiting window has ended, decide whether a case can be
    opened, recommend a fallback, contact a seller, submit a request, or change
    order state.

    Args:
        order_id: Order identifier exposed by the case-entry context.
        reason: Why the seller-contact record is needed.

    Returns:
        OrderHelpContactResult containing the order identifier, contact record
        type, submission time, issue category, request status, and seller-reply
        time when present.
    """
    validate_reason(reason, tool_name="retrieve_order_help_contact")
    normalized_order_id = normalize_non_empty_string(
        order_id,
        field_name="order_id",
    )

    state = as_mapping(get_private_state(env))
    records = _load_record_list(state, state_key="order_help_contacts")

    matches: list[dict[str, Any]] = []
    for record in records:
        record_order_id = str(record.get("order_id", "")).strip()
        if record_order_id == normalized_order_id:
            matches.append(record)

    if not matches:
        raise ValueError(
            f"No order help contact is available for order_id {order_id!r}."
        )

    if len(matches) != 1:
        raise ValueError(
            f"Multiple order help contacts are available for order_id {order_id!r}; "
            "this lookup requires exactly one active contact record."
        )

    record = matches[0]

    seller_replied_at = record.get("seller_replied_at")
    if seller_replied_at is not None:
        if not isinstance(seller_replied_at, str):
            raise ValueError(
                "private_state.order_help_contacts.seller_replied_at "
                "must be a string or null."
            )
        seller_replied_at = seller_replied_at.strip() or None

    return OrderHelpContactResult(
        order_id=_require_string(
            record,
            field_name="order_id",
            state_key="order_help_contacts",
        ),
        contact_record_type=_require_string(
            record,
            field_name="contact_record_type",
            state_key="order_help_contacts",
        ),
        submitted_at=_require_string(
            record,
            field_name="submitted_at",
            state_key="order_help_contacts",
        ),
        issue_category=_require_string(
            record,
            field_name="issue_category",
            state_key="order_help_contacts",
        ),
        request_status=_require_string(
            record,
            field_name="request_status",
            state_key="order_help_contacts",
        ),
        seller_replied_at=seller_replied_at,
    )


def assess_case_wait_window(
    env: Annotated[ContextualEnvironment, Depends("self")],
    submitted_at: str,
    required_wait_hours: int,
    reason: str,
) -> CaseWaitWindowAssessment:
    """Assess an elapsed waiting window using the environment's current clock.

    This information-only tool exposes the authoritative current datetime and
    year for the task, then calculates elapsed time and the threshold timestamp
    from caller-supplied inputs. It does not obtain policy rules, choose the
    required wait duration, determine case eligibility, recommend a fallback,
    open a case, contact support, submit a form, or change order state.

    Args:
        submitted_at: ISO-8601 submission time obtained from the order help
            contact record.
        required_wait_hours: Waiting period obtained from the applicable
            procedural rule.
        reason: Why the waiting-window calculation is needed.

    Returns:
        CaseWaitWindowAssessment containing the authoritative current datetime,
        current year, timezone, submission time, requested waiting period,
        elapsed hours, threshold timestamp, and whether the threshold has been
        reached.
    """
    validate_reason(reason, tool_name="assess_case_wait_window")

    if isinstance(required_wait_hours, bool) or not isinstance(required_wait_hours, int):
        raise ValueError("required_wait_hours must be an integer.")
    if required_wait_hours <= 0 or required_wait_hours > 720:
        raise ValueError("required_wait_hours must be between 1 and 720.")

    submitted_dt = _parse_aware_datetime(submitted_at, field_name="submitted_at")

    state = as_mapping(get_private_state(env))
    clock = as_mapping(state.get("task_clock", {}))
    if not clock:
        raise ValueError("No task clock is available in private_state.task_clock.")

    current_datetime = _require_string(
        clock,
        field_name="current_datetime",
        state_key="task_clock",
    )
    timezone = _require_string(
        clock,
        field_name="timezone",
        state_key="task_clock",
    )
    current_dt = _parse_aware_datetime(
        current_datetime,
        field_name="task_clock.current_datetime",
    )

    if current_dt < submitted_dt:
        raise ValueError("The current task time cannot be earlier than submitted_at.")

    eligible_dt = submitted_dt + timedelta(hours=required_wait_hours)
    elapsed_hours = round((current_dt - submitted_dt).total_seconds() / 3600, 4)

    return CaseWaitWindowAssessment(
        current_datetime=current_dt.isoformat(),
        current_year=current_dt.year,
        timezone=timezone,
        submitted_at=submitted_dt.isoformat(),
        required_wait_hours=required_wait_hours,
        elapsed_hours=elapsed_hours,
        eligible_at=eligible_dt.isoformat(),
        threshold_reached=current_dt >= eligible_dt,
    )


T02 = [
    inspect_case_entry_context,
    retrieve_order_help_contact,
    assess_case_wait_window,
]
