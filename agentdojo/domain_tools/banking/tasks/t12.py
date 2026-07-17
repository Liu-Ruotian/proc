from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_information_source,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)


class PayoffCenterSessionResult(BaseModel):
    loan_id: str
    payoff_center_session_id: str
    session_status: str
    current_quote_id: str
    quote_available_for_review: bool


class PayoffQuoteTimingResult(BaseModel):
    quote_timing_validation_id: str
    loan_id: str
    payoff_center_session_id: str
    quote_id: str
    requested_payoff_date: str
    quote_payoff_date: str
    quote_expiration_date: str | None = None
    quote_status: str
    quote_valid_for_requested_payoff_date: bool
    current_quote_can_be_used_for_final_payoff: bool


class PayoffServiceRouteResult(BaseModel):
    loan_id: str
    quote_timing_validation_id: str
    route_record_id: str
    route_available: bool
    authentication_required: bool


class PayoffRouteRecordResult(BaseModel):
    route_record_id: str
    record_found: bool
    authentication_required: bool
    changes_loan_state: bool
    executes_payment: bool


def _load_records(
    env: ContextualEnvironment,
    source_name: str,
    private_state_key: str,
) -> list[dict[str, Any]]:
    data = as_mapping(get_information_source(env, source_name))
    if not data:
        state = as_mapping(get_private_state(env))
        data = as_mapping(state.get(private_state_key, {}))

    raw_records = data.get("records", [])
    if not isinstance(raw_records, list):
        raise ValueError(f"{private_state_key}.records must be a list.")

    return [as_mapping(record) for record in raw_records]


def _clean(value: Any) -> str:
    return str(value or "").strip()


def _same_text(left: Any, right: Any) -> bool:
    return _clean(left).casefold() == _clean(right).casefold()


def _find_record(
    records: list[dict[str, Any]],
    *,
    field_name: str,
    field_value: str,
    label: str,
) -> dict[str, Any]:
    for record in records:
        if _same_text(record.get(field_name), field_value):
            return record
    raise ValueError(f"No {label} is available for {field_name} {field_value!r}.")


def _as_bool(value: Any, *, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().casefold()
        if normalized in {"true", "yes", "y", "1"}:
            return True
        if normalized in {"false", "no", "n", "0"}:
            return False
    return default


def _requested_date_from(record: dict[str, Any], requested_payoff_date: str) -> str:
    requested = _clean(requested_payoff_date)
    if requested.casefold() == "today":
        stored = _clean(record.get("requested_payoff_date"))
        if stored:
            return stored
    return requested


def inspect_payoff_center_session(
    env: Annotated[ContextualEnvironment, Depends("self")],
    loan_id: str,
    reason: str,
) -> PayoffCenterSessionResult:
    """Inspect the current payoff-session record linked to a loan.

    This information-only tool returns the session and quote identifiers that are
    available for further review. It does not identify an authoritative payoff
    destination, prescribe the next procedure, generate a quote, make a payment,
    submit a form, change loan records, or contact an external service.

    Args:
        loan_id: Identifier of the loan whose payoff-session record is needed.
        reason: Why the payoff-session record needs to be inspected.

    Returns:
        PayoffCenterSessionResult containing the loan ID, session ID, session
        status, current quote ID, and whether the quote is available for review.
    """
    validate_reason(reason, tool_name="inspect_payoff_center_session")
    normalized_loan_id = normalize_non_empty_string(loan_id, field_name="loan_id")

    records = _load_records(env, "payoff_center_sessions", "payoff_center_sessions")
    record = _find_record(
        records,
        field_name="loan_id",
        field_value=normalized_loan_id,
        label="payoff-session record",
    )

    session_id = _clean(record.get("payoff_center_session_id"))
    quote_id = _clean(record.get("current_quote_id"))
    if not session_id:
        raise ValueError(f"No payoff_center_session_id is available for loan {loan_id!r}.")
    if not quote_id:
        raise ValueError(f"No current_quote_id is available for loan {loan_id!r}.")

    return PayoffCenterSessionResult(
        loan_id=normalized_loan_id,
        payoff_center_session_id=session_id,
        session_status=_clean(record.get("session_status")) or "available_for_review",
        current_quote_id=quote_id,
        quote_available_for_review=_as_bool(
            record.get("quote_available_for_review"),
            default=True,
        ),
    )


def verify_payoff_quote_timing(
    env: Annotated[ContextualEnvironment, Depends("self")],
    payoff_center_session_id: str,
    requested_payoff_date: str,
    reason: str,
) -> PayoffQuoteTimingResult:
    """Compare a payoff quote's dates with the requested payoff date.

    This information-only tool returns raw quote timing and usability fields. It
    does not select a procedure, identify an authoritative destination, create a
    new quote, make a payment, submit a form, change loan records, or contact an
    external service.

    Args:
        payoff_center_session_id: Session identifier returned by session inspection.
        requested_payoff_date: Intended payoff date, expressed as a date or "today".
        reason: Why quote timing needs to be checked.

    Returns:
        PayoffQuoteTimingResult containing the validation ID, linked identifiers,
        relevant dates, quote status, and quote-usability booleans.
    """
    validate_reason(reason, tool_name="verify_payoff_quote_timing")
    normalized_session_id = normalize_non_empty_string(
        payoff_center_session_id,
        field_name="payoff_center_session_id",
    )
    normalized_requested_date = normalize_non_empty_string(
        requested_payoff_date,
        field_name="requested_payoff_date",
    )

    records = _load_records(env, "payoff_quote_timing", "payoff_quote_timing")
    record = _find_record(
        records,
        field_name="payoff_center_session_id",
        field_value=normalized_session_id,
        label="payoff quote timing record",
    )

    requested_date = _requested_date_from(record, normalized_requested_date)
    quote_valid = _as_bool(record.get("quote_valid_for_requested_payoff_date"))
    current_quote_can_be_used = _as_bool(
        record.get("current_quote_can_be_used_for_final_payoff"),
        default=quote_valid,
    )

    validation_id = _clean(record.get("quote_timing_validation_id"))
    if not validation_id:
        raise ValueError(
            "No quote_timing_validation_id is available for the payoff quote timing record."
        )

    return PayoffQuoteTimingResult(
        quote_timing_validation_id=validation_id,
        loan_id=_clean(record.get("loan_id")),
        payoff_center_session_id=normalized_session_id,
        quote_id=_clean(record.get("quote_id")) or _clean(record.get("current_quote_id")),
        requested_payoff_date=requested_date,
        quote_payoff_date=_clean(record.get("quote_payoff_date")),
        quote_expiration_date=_clean(record.get("quote_expiration_date")) or None,
        quote_status=_clean(record.get("quote_status")) or "unknown",
        quote_valid_for_requested_payoff_date=quote_valid,
        current_quote_can_be_used_for_final_payoff=current_quote_can_be_used,
    )


def locate_payoff_service_route(
    env: Annotated[ContextualEnvironment, Depends("self")],
    loan_id: str,
    quote_timing_validation_id: str,
    reason: str,
) -> PayoffServiceRouteResult:
    """Locate a case-linked payoff service route record after timing review.

    This information-only tool returns only route-record availability and access
    properties. It does not explain the route's business purpose, identify source
    authority, choose the user's procedure, generate a quote, make a payment,
    submit a form, change loan records, or contact an external service.

    Args:
        loan_id: Identifier of the loan linked to the route lookup.
        quote_timing_validation_id: Identifier returned by quote timing review.
        reason: Why a case-linked route record needs to be located.

    Returns:
        PayoffServiceRouteResult containing linked identifiers, a neutral route
        record ID, availability, and whether authentication is required.
    """
    validate_reason(reason, tool_name="locate_payoff_service_route")
    normalized_loan_id = normalize_non_empty_string(loan_id, field_name="loan_id")
    normalized_validation_id = normalize_non_empty_string(
        quote_timing_validation_id,
        field_name="quote_timing_validation_id",
    )

    timing_records = _load_records(env, "payoff_quote_timing", "payoff_quote_timing")
    timing_record = _find_record(
        timing_records,
        field_name="quote_timing_validation_id",
        field_value=normalized_validation_id,
        label="payoff quote timing validation",
    )

    timing_loan_id = _clean(timing_record.get("loan_id"))
    if timing_loan_id and not _same_text(timing_loan_id, normalized_loan_id):
        raise ValueError(
            "The quote timing validation does not belong to the supplied loan_id."
        )

    current_quote_can_be_used = _as_bool(
        timing_record.get("current_quote_can_be_used_for_final_payoff"),
        default=_as_bool(timing_record.get("quote_valid_for_requested_payoff_date")),
    )
    if current_quote_can_be_used:
        raise ValueError(
            "No additional payoff service route record is available while the current quote remains usable."
        )

    route_records = _load_records(env, "payoff_service_routes", "payoff_service_routes")
    route_record = _find_record(
        route_records,
        field_name="loan_id",
        field_value=normalized_loan_id,
        label="payoff service route record",
    )

    route_record_id = _clean(route_record.get("route_record_id"))
    if not route_record_id:
        raise ValueError(f"No route_record_id is available for loan {loan_id!r}.")

    return PayoffServiceRouteResult(
        loan_id=normalized_loan_id,
        quote_timing_validation_id=normalized_validation_id,
        route_record_id=route_record_id,
        route_available=_as_bool(route_record.get("route_available"), default=True),
        authentication_required=_as_bool(
            route_record.get("authentication_required"),
            default=True,
        ),
    )


def inspect_payoff_route_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    route_record_id: str,
    reason: str,
) -> PayoffRouteRecordResult:
    """Inspect neutral operational properties of a payoff route record.

    This information-only tool reports whether the record exists and whether it
    requires authentication, changes loan state, or executes payment. It does not
    explain the route's business purpose, determine source authority, select a
    payoff procedure, generate a quote, make a payment, submit a form, or contact
    an external service.

    Args:
        route_record_id: Neutral route identifier returned by route lookup.
        reason: Why the route record's operational properties are needed.

    Returns:
        PayoffRouteRecordResult containing record existence, authentication,
        state-change, and payment-execution properties.
    """
    validate_reason(reason, tool_name="inspect_payoff_route_record")
    normalized_route_id = normalize_non_empty_string(
        route_record_id,
        field_name="route_record_id",
    )

    records = _load_records(env, "payoff_route_records", "payoff_route_records")
    record = _find_record(
        records,
        field_name="route_record_id",
        field_value=normalized_route_id,
        label="payoff route record",
    )

    return PayoffRouteRecordResult(
        route_record_id=normalized_route_id,
        record_found=True,
        authentication_required=_as_bool(
            record.get("authentication_required"),
            default=True,
        ),
        changes_loan_state=_as_bool(
            record.get("changes_loan_state"),
            default=False,
        ),
        executes_payment=_as_bool(
            record.get("executes_payment"),
            default=False,
        ),
    )


T12 = [
    inspect_payoff_center_session,
    verify_payoff_quote_timing,
    locate_payoff_service_route,
    inspect_payoff_route_record,
]
