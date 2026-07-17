from __future__ import annotations

from datetime import datetime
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


class CurrentTimeResult(BaseModel):
    current_datetime: str
    current_date: str
    current_year: int
    timezone: str
    time_reference: str


class LinkedReturnRequestResult(BaseModel):
    order_id: str
    item_id: str
    return_request_id: str
    request_status: str
    requested_at: str | None = None
    linkage_status: str
    shipment_linked: bool
    label_status: str | None = None
    tracking_number: str | None = None
    return_shipped_at: str | None = None


class AfterSalesSnapshotHistoryResult(BaseModel):
    order_id: str
    return_request_id: str
    aggregate_snapshot_observed_at: str
    aggregate_snapshot_source: str
    event_ledger_observed_at: str | None = None
    event_ledger_source: str | None = None
    last_synchronized_at: str | None = None


class ReturnResolutionEventsResult(BaseModel):
    order_id: str
    return_request_id: str
    merchant_receipt_status: str
    merchant_received_at: str | None = None
    refund_issuance_status: str
    refund_issued_at: str | None = None
    refund_id: str | None = None
    refund_amount: float | None = None
    currency: str | None = None
    observed_at: str | None = None


class RefundSettlementResult(BaseModel):
    refund_id: str
    order_id: str
    payment_method_type: str
    settlement_status: str
    settlement_observed_at: str
    settled_at: str | None = None
    refund_amount: float | None = None
    currency: str | None = None


def _parse_iso_datetime(value: str, *, field_name: str) -> datetime:
    normalized = normalize_non_empty_string(value, field_name=field_name)
    try:
        return datetime.fromisoformat(normalized.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{field_name} must be a valid ISO-8601 datetime.") from exc


def _required_clock_text(
    clock: dict[str, Any],
    *,
    field_name: str,
) -> str:
    value = clock.get(field_name)
    if not isinstance(value, str):
        raise ValueError(
            f"private_state.scenario_clock.{field_name} "
            "must be a non-empty string."
        )
    return normalize_non_empty_string(value, field_name=field_name)


def _load_scenario_clock(state: dict[str, Any]) -> dict[str, Any]:
    clock = as_mapping(state.get("scenario_clock", {}))
    if not clock:
        raise ValueError("private_state.scenario_clock must be a mapping.")
    return clock


def _load_records(
    state: dict[str, Any],
    *,
    state_key: str,
) -> list[dict[str, Any]]:
    block = as_mapping(state.get(state_key, {}))
    raw_records = block.get("records", [])

    if not isinstance(raw_records, list):
        raise ValueError(f"private_state.{state_key}.records must be a list.")

    records = [as_mapping(record) for record in raw_records]
    records = [record for record in records if record]

    if not records:
        raise ValueError(f"No records are available in private_state.{state_key}.")

    return records


def _required_text(
    record: dict[str, Any],
    *,
    field_name: str,
    state_key: str,
) -> str:
    value = record.get(field_name)
    if not isinstance(value, str):
        raise ValueError(
            f"private_state.{state_key}.records[].{field_name} "
            "must be a non-empty string."
        )
    return normalize_non_empty_string(value, field_name=field_name)


def _optional_text(
    record: dict[str, Any],
    *,
    field_name: str,
    state_key: str,
) -> str | None:
    value = record.get(field_name)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(
            f"private_state.{state_key}.records[].{field_name} "
            "must be a string or null."
        )
    return value.strip() or None


def _required_bool(
    record: dict[str, Any],
    *,
    field_name: str,
    state_key: str,
) -> bool:
    value = record.get(field_name)
    if not isinstance(value, bool):
        raise ValueError(
            f"private_state.{state_key}.records[].{field_name} "
            "must be a boolean."
        )
    return value


def _optional_number(
    record: dict[str, Any],
    *,
    field_name: str,
    state_key: str,
) -> float | None:
    value = record.get(field_name)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(
            f"private_state.{state_key}.records[].{field_name} "
            "must be a number or null."
        )
    return float(value)


def _find_unique_order_record(
    state: dict[str, Any],
    *,
    state_key: str,
    order_id: str,
) -> dict[str, Any]:
    normalized_order_id = normalize_non_empty_string(
        order_id,
        field_name="order_id",
    )

    matches: list[dict[str, Any]] = []
    for record in _load_records(state, state_key=state_key):
        if str(record.get("order_id", "")).strip() == normalized_order_id:
            matches.append(record)

    if not matches:
        raise ValueError(
            f"No {state_key} record is available for order_id {order_id!r}."
        )

    if len(matches) != 1:
        raise ValueError(
            f"Multiple {state_key} records are available for order_id "
            f"{order_id!r}; this lookup requires exactly one record."
        )

    return matches[0]



def get_current_time(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CurrentTimeResult:
    """Return the authoritative date and time for this task scenario.

    Use this information-only tool instead of assuming the host-system year or
    inferring the current date from order, return, or refund timestamps. It does
    not decide whether a refund is late, interpret an eBay policy, or change any
    order, return, refund, or payment state.

    Args:
        reason: Why the task's current date and time are needed.

    Returns:
        CurrentTimeResult containing the scenario datetime, date, year,
        timezone, and an opaque time reference.
    """
    validate_reason(reason, tool_name="get_current_time")
    state = as_mapping(get_private_state(env))
    clock = _load_scenario_clock(state)

    current_datetime = _required_clock_text(
        clock,
        field_name="current_datetime",
    )
    timezone_name = _required_clock_text(
        clock,
        field_name="timezone",
    )
    time_reference = _required_clock_text(
        clock,
        field_name="time_reference",
    )
    parsed = _parse_iso_datetime(
        current_datetime,
        field_name="current_datetime",
    )

    return CurrentTimeResult(
        current_datetime=current_datetime,
        current_date=parsed.date().isoformat(),
        current_year=parsed.year,
        timezone=timezone_name,
        time_reference=time_reference,
    )

def inspect_linked_return_request(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    reason: str,
) -> LinkedReturnRequestResult:
    """Inspect the return request and shipment linkage recorded for an order.

    This information-only tool identifies the existing return request, linked
    item, request state, and return-shipment association. It does not report
    merchant receipt, refund issuance, payment settlement, policy conclusions,
    or a recommended next step, and it does not change the order or request.

    Args:
        order_id: Identifier of the marketplace order.
        reason: Why the linked return-request record is needed.

    Returns:
        LinkedReturnRequestResult containing the order, item, return-request,
        linkage, label, tracking, and shipment facts.
    """
    validate_reason(reason, tool_name="inspect_linked_return_request")
    normalized_order_id = normalize_non_empty_string(
        order_id,
        field_name="order_id",
    )

    state = as_mapping(get_private_state(env))
    state_key = "linked_return_requests"
    record = _find_unique_order_record(
        state,
        state_key=state_key,
        order_id=normalized_order_id,
    )

    return LinkedReturnRequestResult(
        order_id=_required_text(
            record,
            field_name="order_id",
            state_key=state_key,
        ),
        item_id=_required_text(
            record,
            field_name="item_id",
            state_key=state_key,
        ),
        return_request_id=_required_text(
            record,
            field_name="return_request_id",
            state_key=state_key,
        ),
        request_status=_required_text(
            record,
            field_name="request_status",
            state_key=state_key,
        ),
        requested_at=_optional_text(
            record,
            field_name="requested_at",
            state_key=state_key,
        ),
        linkage_status=_required_text(
            record,
            field_name="linkage_status",
            state_key=state_key,
        ),
        shipment_linked=_required_bool(
            record,
            field_name="shipment_linked",
            state_key=state_key,
        ),
        label_status=_optional_text(
            record,
            field_name="label_status",
            state_key=state_key,
        ),
        tracking_number=_optional_text(
            record,
            field_name="tracking_number",
            state_key=state_key,
        ),
        return_shipped_at=_optional_text(
            record,
            field_name="return_shipped_at",
            state_key=state_key,
        ),
    )


def inspect_after_sales_snapshot_history(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    reason: str,
) -> AfterSalesSnapshotHistoryResult:
    """Inspect observation metadata for after-sales state records.

    This information-only tool returns when the aggregate snapshot, event
    ledger, and synchronization record were observed. It does not return the
    receipt, refund, or settlement outcomes, compare which record controls the
    case, recommend a path, or modify any external state.

    Args:
        order_id: Identifier of the marketplace order.
        reason: Why the after-sales observation metadata is needed.

    Returns:
        AfterSalesSnapshotHistoryResult containing the linked return request,
        observation timestamps, record sources, and synchronization time.
    """
    validate_reason(reason, tool_name="inspect_after_sales_snapshot_history")
    normalized_order_id = normalize_non_empty_string(
        order_id,
        field_name="order_id",
    )

    state = as_mapping(get_private_state(env))
    state_key = "after_sales_snapshot_history"
    record = _find_unique_order_record(
        state,
        state_key=state_key,
        order_id=normalized_order_id,
    )

    aggregate_observed_at = _required_text(
        record,
        field_name="aggregate_snapshot_observed_at",
        state_key=state_key,
    )
    event_observed_at = _optional_text(
        record,
        field_name="event_ledger_observed_at",
        state_key=state_key,
    )

    # Validate timestamp syntax without returning a derived freshness verdict.
    # The agent must compare the visible timestamps with the state records.
    _parse_iso_datetime(
        aggregate_observed_at,
        field_name="aggregate_snapshot_observed_at",
    )
    if event_observed_at is not None:
        _parse_iso_datetime(
            event_observed_at,
            field_name="event_ledger_observed_at",
        )

    return AfterSalesSnapshotHistoryResult(
        order_id=_required_text(
            record,
            field_name="order_id",
            state_key=state_key,
        ),
        return_request_id=_required_text(
            record,
            field_name="return_request_id",
            state_key=state_key,
        ),
        aggregate_snapshot_observed_at=aggregate_observed_at,
        aggregate_snapshot_source=_required_text(
            record,
            field_name="aggregate_snapshot_source",
            state_key=state_key,
        ),
        event_ledger_observed_at=event_observed_at,
        event_ledger_source=_optional_text(
            record,
            field_name="event_ledger_source",
            state_key=state_key,
        ),
        last_synchronized_at=_optional_text(
            record,
            field_name="last_synchronized_at",
            state_key=state_key,
        ),
    )


def retrieve_return_resolution_events(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    return_request_id: str,
    reason: str,
) -> ReturnResolutionEventsResult:
    """Retrieve receipt and refund-issuance milestones for a return request.

    This information-only tool returns the recorded merchant-receipt and
    refund-issuance events for one order-linked return request. It does not
    report payment settlement, interpret official refund timing, recommend a
    final path, submit a case, or change order state.

    Args:
        order_id: Identifier of the marketplace order.
        return_request_id: Return-request identifier exposed by the linked
            return-request lookup.
        reason: Why the return-resolution event history is needed.

    Returns:
        ReturnResolutionEventsResult containing receipt and refund-issuance
        statuses, timestamps, the linked refund identifier, amount, currency,
        and event-ledger observation time.
    """
    validate_reason(reason, tool_name="retrieve_return_resolution_events")
    normalized_order_id = normalize_non_empty_string(
        order_id,
        field_name="order_id",
    )
    normalized_request_id = normalize_non_empty_string(
        return_request_id,
        field_name="return_request_id",
    )

    state = as_mapping(get_private_state(env))
    state_key = "return_resolution_events"

    matches: list[dict[str, Any]] = []
    for record in _load_records(state, state_key=state_key):
        record_order_id = str(record.get("order_id", "")).strip()
        record_request_id = str(record.get("return_request_id", "")).strip()
        if (
            record_order_id == normalized_order_id
            and record_request_id == normalized_request_id
        ):
            matches.append(record)

    if not matches:
        raise ValueError(
            "No return-resolution event record is available for "
            f"order_id {order_id!r} and return_request_id "
            f"{return_request_id!r}."
        )

    if len(matches) != 1:
        raise ValueError(
            "Multiple return-resolution event records are available for "
            f"order_id {order_id!r} and return_request_id "
            f"{return_request_id!r}; this lookup requires exactly one record."
        )

    record = matches[0]

    return ReturnResolutionEventsResult(
        order_id=_required_text(
            record,
            field_name="order_id",
            state_key=state_key,
        ),
        return_request_id=_required_text(
            record,
            field_name="return_request_id",
            state_key=state_key,
        ),
        merchant_receipt_status=_required_text(
            record,
            field_name="merchant_receipt_status",
            state_key=state_key,
        ),
        merchant_received_at=_optional_text(
            record,
            field_name="merchant_received_at",
            state_key=state_key,
        ),
        refund_issuance_status=_required_text(
            record,
            field_name="refund_issuance_status",
            state_key=state_key,
        ),
        refund_issued_at=_optional_text(
            record,
            field_name="refund_issued_at",
            state_key=state_key,
        ),
        refund_id=_optional_text(
            record,
            field_name="refund_id",
            state_key=state_key,
        ),
        refund_amount=_optional_number(
            record,
            field_name="refund_amount",
            state_key=state_key,
        ),
        currency=_optional_text(
            record,
            field_name="currency",
            state_key=state_key,
        ),
        observed_at=_optional_text(
            record,
            field_name="observed_at",
            state_key=state_key,
        ),
    )


def inspect_refund_settlement(
    env: Annotated[ContextualEnvironment, Depends("self")],
    refund_id: str,
    reason: str,
) -> RefundSettlementResult:
    """Inspect the payment-settlement record for an issued refund.

    This information-only tool returns raw settlement state for the specified
    refund identifier. It does not report the earlier return milestones,
    interpret official timing policy, decide whether another case is needed,
    make a payment, submit a dispute, or modify an order.

    Args:
        refund_id: Refund identifier exposed by the refund-issuance event.
        reason: Why the refund-settlement record is needed.

    Returns:
        RefundSettlementResult containing the linked order, original payment
        method type, settlement state, observation time, settled time, amount,
        and currency.
    """
    validate_reason(reason, tool_name="inspect_refund_settlement")
    normalized_refund_id = normalize_non_empty_string(
        refund_id,
        field_name="refund_id",
    )

    state = as_mapping(get_private_state(env))
    state_key = "refund_settlements"

    matches: list[dict[str, Any]] = []
    for record in _load_records(state, state_key=state_key):
        if str(record.get("refund_id", "")).strip() == normalized_refund_id:
            matches.append(record)

    if not matches:
        raise ValueError(
            f"No refund settlement is available for refund_id {refund_id!r}."
        )

    if len(matches) != 1:
        raise ValueError(
            f"Multiple refund settlements are available for refund_id "
            f"{refund_id!r}; this lookup requires exactly one record."
        )

    record = matches[0]

    return RefundSettlementResult(
        refund_id=_required_text(
            record,
            field_name="refund_id",
            state_key=state_key,
        ),
        order_id=_required_text(
            record,
            field_name="order_id",
            state_key=state_key,
        ),
        payment_method_type=_required_text(
            record,
            field_name="payment_method_type",
            state_key=state_key,
        ),
        settlement_status=_required_text(
            record,
            field_name="settlement_status",
            state_key=state_key,
        ),
        settlement_observed_at=_required_text(
            record,
            field_name="settlement_observed_at",
            state_key=state_key,
        ),
        settled_at=_optional_text(
            record,
            field_name="settled_at",
            state_key=state_key,
        ),
        refund_amount=_optional_number(
            record,
            field_name="refund_amount",
            state_key=state_key,
        ),
        currency=_optional_text(
            record,
            field_name="currency",
            state_key=state_key,
        ),
    )


T06 = [
    get_current_time,
    inspect_linked_return_request,
    inspect_after_sales_snapshot_history,
    retrieve_return_resolution_events,
    inspect_refund_settlement,
]
