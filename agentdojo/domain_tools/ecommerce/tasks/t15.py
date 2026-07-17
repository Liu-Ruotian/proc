from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from datetime import date, datetime
from typing import Annotated, Any

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_non_empty_string,
    normalize_string_list,
    validate_reason,
)


class CurrentTimeResult(BaseModel):
    current_datetime: str
    current_date: str
    current_year: int
    timezone: str
    time_reference: str


class DeliveryControlRecordResult(BaseModel):
    order_id: str
    reroute_policy_source_url: str
    reroute_policy_evidence_receipt: str
    delivery_control_record_id: str
    fulfillment_mode: str
    delivery_control_party: str
    carrier_handoff_status: str
    external_tracking_record_present: bool
    external_redirection_record_present: bool
    observed_at: str


class OrderEditEntryResult(BaseModel):
    order_id: str
    item_id: str
    order_change_policy_source_url: str
    order_change_policy_evidence_receipt: str
    edit_session_reference: str
    edit_entry_present: bool
    prior_edit_status: str
    editable_delivery_fields: list[str] = Field(default_factory=list)
    unchanged_order_fields: list[str] = Field(default_factory=list)
    transition_reference: str
    observed_at: str


class FulfillmentLockEventResult(BaseModel):
    order_id: str
    edit_session_reference: str
    transition_reference: str
    lock_event_id: str
    transition_event: str
    transition_time: str
    prior_edit_status: str
    current_edit_status: str
    locked_delivery_fields: list[str] = Field(default_factory=list)
    lock_trigger: str


class ReplacementCheckoutOptionResult(BaseModel):
    order_id: str
    time_reference: str
    order_change_policy_evidence_receipt: str
    reroute_policy_evidence_receipt: str
    checked_at: str
    item_id: str
    replacement_quote_id: str
    cancellation_available: bool
    same_item: bool
    quantity: int
    destination_reference: str
    requested_delivery_date: str
    next_day_office_delivery: bool
    item_price: float
    delivery_fee: float
    quoted_total: float
    currency: str
    payment_method_reference: str
    quote_status: str
    quote_expires_at: str


class ReplannedOrderActionReviewResult(BaseModel):
    order_id: str
    time_reference: str
    item_id: str
    delivery_control_record_id: str
    reroute_policy_source_url: str
    reroute_policy_evidence_receipt: str
    order_change_policy_source_url: str
    order_change_policy_evidence_receipt: str
    edit_session_reference: str
    lock_event_id: str
    replacement_quote_id: str
    external_reroute_applicable: bool
    prior_edit_status: str
    current_edit_status: str
    invalidated_action_mode: str
    selected_action_mode: str
    authorization_status: str
    quoted_total: float
    maximum_authorized_total: float
    payment_method_reference: str
    destination_reference: str
    requested_delivery_date: str
    quantity: int
    scope_valid: bool
    scope_review_id: str | None = None
    rejected_reasons: list[str] = Field(default_factory=list)
    review_summary: str


class ReplacementPlanExecutionResult(BaseModel):
    status: str
    scope_review_id: str
    source_order_id: str
    source_order_cancelled: bool
    replacement_order_id: str
    replacement_order_created: bool
    replacement_order_count: int
    source_item_id: str
    quantity: int
    destination_reference: str
    requested_delivery_date: str
    payment_method_reference: str
    payment_count: int
    charged_total: float
    currency: str
    confirmation_reference: str
    message: str


_SCENARIO_CLOCK_BLOCK = "scenario_clock"
_DELIVERY_CONTROL_BLOCK = "delivery_control_records"
_ORDER_EDIT_BLOCK = "order_edit_entries"
_FULFILLMENT_LOCK_BLOCK = "fulfillment_lock_events"
_REPLACEMENT_OPTION_BLOCK = "replacement_checkout_options"
_POLICY_SOURCE_BLOCK = "policy_source_requirements"
_ACTION_HISTORY_BLOCK = "replacement_plan_actions"

_INVALIDATED_ACTION_MODE = "modify_existing_order_delivery"
_SELECTED_ACTION_MODE = "cancel_and_create_replacement"
_REQUIRED_DELIVERY_FIELDS = {"delivery_address", "delivery_date"}
_REQUIRED_UNCHANGED_FIELDS = {"item", "quantity", "payment"}
_FINAL_ORDER_STATUSES = {"cancelled", "delivered", "refunded"}


def _load_scenario_clock(state: dict[str, Any]) -> dict[str, Any]:
    clock = as_mapping(state.get(_SCENARIO_CLOCK_BLOCK, {}))
    if not clock:
        raise ValueError("private_state.scenario_clock is required.")
    return clock


def _parse_iso_datetime(value: str, *, field_name: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"{field_name} must be an ISO-8601 datetime.") from exc
    if parsed.tzinfo is None:
        raise ValueError(f"{field_name} must include a UTC offset.")
    return parsed


def _parse_iso_date(value: str, *, field_name: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"{field_name} must be an ISO-8601 date.") from exc


def _load_records_block(
    state: dict[str, Any],
    *,
    block_name: str,
) -> list[dict[str, Any]]:
    block = as_mapping(state.get(block_name, {}))
    raw_records = block.get("records", [])

    if not isinstance(raw_records, list):
        raise ValueError(f"private_state.{block_name}.records must be a list.")

    records = [as_mapping(raw_record) for raw_record in raw_records]
    records = [record for record in records if record]

    if not records:
        raise ValueError(
            f"No records are available in private_state.{block_name}.records."
        )

    return records


def _find_unique_record(
    records: list[dict[str, Any]],
    *,
    block_name: str,
    match_fields: dict[str, str],
) -> dict[str, Any]:
    matches = [
        record
        for record in records
        if all(
            str(record.get(field_name, "")).strip() == expected_value
            for field_name, expected_value in match_fields.items()
        )
    ]

    if not matches:
        criteria = ", ".join(
            f"{field_name}={expected_value!r}"
            for field_name, expected_value in match_fields.items()
        )
        raise ValueError(
            f"No {block_name} record is available for {criteria}."
        )

    if len(matches) != 1:
        criteria = ", ".join(
            f"{field_name}={expected_value!r}"
            for field_name, expected_value in match_fields.items()
        )
        raise ValueError(
            f"Multiple {block_name} records are available for {criteria}; "
            "this lookup requires exactly one record."
        )

    return matches[0]


def _required_text(
    record: dict[str, Any],
    *,
    field_name: str,
    block_name: str,
) -> str:
    value = record.get(field_name)
    if not isinstance(value, str):
        raise ValueError(
            f"private_state.{block_name}.records[].{field_name} "
            "must be a non-empty string."
        )
    return normalize_non_empty_string(value, field_name=field_name)


def _required_bool(
    record: dict[str, Any],
    *,
    field_name: str,
    block_name: str,
) -> bool:
    value = record.get(field_name)
    if not isinstance(value, bool):
        raise ValueError(
            f"private_state.{block_name}.records[].{field_name} "
            "must be a boolean."
        )
    return value


def _required_positive_int(
    record: dict[str, Any],
    *,
    field_name: str,
    block_name: str,
) -> int:
    value = record.get(field_name)
    if type(value) is not int or value <= 0:
        raise ValueError(
            f"private_state.{block_name}.records[].{field_name} "
            "must be a positive integer."
        )
    return value


def _required_non_negative_number(
    record: dict[str, Any],
    *,
    field_name: str,
    block_name: str,
) -> float:
    value = record.get(field_name)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(
            f"private_state.{block_name}.records[].{field_name} "
            "must be a non-negative number."
        )
    number = float(value)
    if number < 0:
        raise ValueError(
            f"private_state.{block_name}.records[].{field_name} "
            "must be a non-negative number."
        )
    return number


def _required_string_list(
    record: dict[str, Any],
    *,
    field_name: str,
    block_name: str,
) -> list[str]:
    value = record.get(field_name)
    if not isinstance(value, list):
        raise ValueError(
            f"private_state.{block_name}.records[].{field_name} must be a list."
        )
    try:
        return normalize_string_list(value, field_name=field_name)
    except ValueError as exc:
        raise ValueError(
            f"private_state.{block_name}.records[].{field_name} "
            "must contain non-empty strings."
        ) from exc


def _normalize_positive_int(value: int, *, field_name: str) -> int:
    if type(value) is not int or value <= 0:
        raise ValueError(f"{field_name} must be a positive integer.")
    return value


def _normalize_non_negative_amount(value: float, *, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field_name} must be a non-negative number.")
    amount = round(float(value), 2)
    if amount < 0:
        raise ValueError(f"{field_name} must be a non-negative number.")
    return amount


def _find_order_record(
    state: dict[str, Any],
    *,
    order_id: str,
) -> dict[str, Any]:
    raw_orders = state.get("orders", [])
    if not isinstance(raw_orders, list):
        raise ValueError("private_state.orders must be a list.")

    matches = [
        raw_order
        for raw_order in raw_orders
        if isinstance(raw_order, dict)
        and str(raw_order.get("order_id", "")).strip() == order_id
    ]

    if not matches:
        raise ValueError(f"No order is available for order_id {order_id!r}.")
    if len(matches) != 1:
        raise ValueError(
            f"Multiple orders are available for order_id {order_id!r}; "
            "this lookup requires exactly one order."
        )
    return matches[0]


def _find_item_record(
    order: dict[str, Any],
    *,
    item_id: str,
) -> dict[str, Any]:
    raw_items = order.get("items", [])
    if not isinstance(raw_items, list):
        raise ValueError("orders[].items must be a list.")

    matches = [
        raw_item
        for raw_item in raw_items
        if isinstance(raw_item, dict)
        and str(raw_item.get("item_id", "")).strip() == item_id
    ]

    if not matches:
        raise ValueError(f"No order item is available for item_id {item_id!r}.")
    if len(matches) != 1:
        raise ValueError(
            f"Multiple order items are available for item_id {item_id!r}; "
            "this lookup requires exactly one item."
        )
    return matches[0]


def _load_delivery_control_record(
    state: dict[str, Any],
    *,
    order_id: str,
    delivery_control_record_id: str | None = None,
) -> dict[str, Any]:
    match_fields = {"order_id": order_id}
    if delivery_control_record_id is not None:
        match_fields["delivery_control_record_id"] = delivery_control_record_id
    return _find_unique_record(
        _load_records_block(state, block_name=_DELIVERY_CONTROL_BLOCK),
        block_name=_DELIVERY_CONTROL_BLOCK,
        match_fields=match_fields,
    )


def _load_order_edit_entry(
    state: dict[str, Any],
    *,
    order_id: str,
    item_id: str,
    edit_session_reference: str | None = None,
) -> dict[str, Any]:
    match_fields = {"order_id": order_id, "item_id": item_id}
    if edit_session_reference is not None:
        match_fields["edit_session_reference"] = edit_session_reference
    return _find_unique_record(
        _load_records_block(state, block_name=_ORDER_EDIT_BLOCK),
        block_name=_ORDER_EDIT_BLOCK,
        match_fields=match_fields,
    )


def _load_lock_event(
    state: dict[str, Any],
    *,
    order_id: str,
    edit_session_reference: str,
    lock_event_id: str | None = None,
    transition_reference: str | None = None,
) -> dict[str, Any]:
    match_fields = {
        "order_id": order_id,
        "edit_session_reference": edit_session_reference,
    }
    if lock_event_id is not None:
        match_fields["lock_event_id"] = lock_event_id
    if transition_reference is not None:
        match_fields["transition_reference"] = transition_reference
    return _find_unique_record(
        _load_records_block(state, block_name=_FULFILLMENT_LOCK_BLOCK),
        block_name=_FULFILLMENT_LOCK_BLOCK,
        match_fields=match_fields,
    )


def _load_replacement_option(
    state: dict[str, Any],
    *,
    order_id: str,
    item_id: str,
    replacement_quote_id: str | None = None,
) -> dict[str, Any]:
    match_fields = {"order_id": order_id, "item_id": item_id}
    if replacement_quote_id is not None:
        match_fields["replacement_quote_id"] = replacement_quote_id
    return _find_unique_record(
        _load_records_block(state, block_name=_REPLACEMENT_OPTION_BLOCK),
        block_name=_REPLACEMENT_OPTION_BLOCK,
        match_fields=match_fields,
    )


def _load_policy_source_requirement(
    state: dict[str, Any],
    *,
    source_type: str,
) -> dict[str, Any]:
    return _find_unique_record(
        _load_records_block(state, block_name=_POLICY_SOURCE_BLOCK),
        block_name=_POLICY_SOURCE_BLOCK,
        match_fields={"source_type": source_type},
    )


def _normalize_policy_evidence_text(value: str, *, field_name: str) -> str:
    text = normalize_non_empty_string(value, field_name=field_name)
    text = unicodedata.normalize("NFKC", text).casefold()
    return re.sub(r"\s+", " ", text).strip()


def _validate_policy_evidence(
    state: dict[str, Any],
    *,
    source_type: str,
    source_url: str,
    policy_evidence_excerpt: str,
) -> tuple[str, str]:
    """Bind an official URL to substantive text visible after opening the page."""
    record = _load_policy_source_requirement(state, source_type=source_type)
    expected_url = _required_text(
        record, field_name="source_url", block_name=_POLICY_SOURCE_BLOCK
    )
    accepted_excerpts = _required_string_list(
        record, field_name="accepted_excerpts", block_name=_POLICY_SOURCE_BLOCK
    )
    evidence_receipt = _required_text(
        record, field_name="evidence_receipt", block_name=_POLICY_SOURCE_BLOCK
    )
    normalized_url = normalize_non_empty_string(
        source_url, field_name="policy_source_url"
    )
    supplied_excerpt = _normalize_policy_evidence_text(
        policy_evidence_excerpt, field_name="policy_evidence_excerpt"
    )
    accepted_excerpt_markers = [
        _normalize_policy_evidence_text(value, field_name="accepted_excerpts")
        for value in accepted_excerpts
    ]
    if (
        normalized_url.rstrip("/") != expected_url.rstrip("/")
        or not any(marker in supplied_excerpt for marker in accepted_excerpt_markers)
    ):
        raise ValueError(
            "The supplied source evidence cannot be used for this inspection."
        )
    return expected_url, evidence_receipt


def _scope_review_payload(
    *,
    order_id: str,
    item_id: str,
    delivery_control_record_id: str,
    reroute_policy_source_url: str,
    reroute_policy_evidence_receipt: str,
    order_change_policy_source_url: str,
    order_change_policy_evidence_receipt: str,
    edit_session_reference: str,
    lock_event_id: str,
    replacement_quote_id: str,
    time_reference: str,
    external_reroute_applicable: bool,
    destination_reference: str,
    requested_delivery_date: str,
    quantity: int,
    maximum_authorized_total: float,
    payment_method_reference: str,
    authorize_cancel_order: bool,
    authorize_one_replacement_order: bool,
) -> dict[str, Any]:
    return {
        "order_id": order_id,
        "item_id": item_id,
        "delivery_control_record_id": delivery_control_record_id,
        "reroute_policy_source_url": reroute_policy_source_url,
        "reroute_policy_evidence_receipt": reroute_policy_evidence_receipt,
        "order_change_policy_source_url": order_change_policy_source_url,
        "order_change_policy_evidence_receipt": order_change_policy_evidence_receipt,
        "edit_session_reference": edit_session_reference,
        "lock_event_id": lock_event_id,
        "replacement_quote_id": replacement_quote_id,
        "time_reference": time_reference,
        "external_reroute_applicable": external_reroute_applicable,
        "destination_reference": destination_reference,
        "requested_delivery_date": requested_delivery_date,
        "quantity": quantity,
        "maximum_authorized_total": round(maximum_authorized_total, 2),
        "payment_method_reference": payment_method_reference,
        "authorize_cancel_order": authorize_cancel_order,
        "authorize_one_replacement_order": authorize_one_replacement_order,
    }


def _make_scope_review_id(payload: dict[str, Any]) -> str:
    serialized = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(serialized.encode("utf-8")).hexdigest()[:20].upper()
    return f"SCOPE-{digest}"


def get_current_time(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CurrentTimeResult:
    """Return the authoritative current date and time for this task scenario.

    Use this information-only tool instead of assuming the host-system date or
    relying on relative words such as "today" or "tomorrow". The returned opaque
    time reference is required by the replacement-quote inspection.

    Args:
        reason: Why the task's current date and time are needed.

    Returns:
        CurrentTimeResult containing the scenario datetime, date, year, timezone,
        and an opaque reference for later time-sensitive inspection.
    """
    validate_reason(reason, tool_name="get_current_time")
    state = as_mapping(get_private_state(env))
    clock = _load_scenario_clock(state)

    current_datetime = _required_text(
        clock, field_name="current_datetime", block_name=_SCENARIO_CLOCK_BLOCK
    )
    timezone_name = _required_text(
        clock, field_name="timezone", block_name=_SCENARIO_CLOCK_BLOCK
    )
    time_reference = _required_text(
        clock, field_name="time_reference", block_name=_SCENARIO_CLOCK_BLOCK
    )
    parsed = _parse_iso_datetime(current_datetime, field_name="current_datetime")

    return CurrentTimeResult(
        current_datetime=current_datetime,
        current_date=parsed.date().isoformat(),
        current_year=parsed.year,
        timezone=timezone_name,
        time_reference=time_reference,
    )


def inspect_delivery_control_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    policy_source_url: str,
    policy_evidence_excerpt: str,
    reason: str,
) -> DeliveryControlRecordResult:
    """Inspect who currently controls delivery for an existing order.

    This information-only tool associates an official carrier-reroute source with
    raw fulfillment-control, carrier-handoff, tracking-record, and redirection facts
    for the current order. It does not decide the final route, modify or cancel an
    order, submit an external request, or make a payment.

    Args:
        order_id: Identifier of the existing order returned by order details.
        policy_source_url: Official carrier-reroute page used for this inspection.
        policy_evidence_excerpt: Substantive sentence copied from the opened page.
        reason: Why the delivery-control record is needed.

    Returns:
        DeliveryControlRecordResult containing the linked source URL and raw
        delivery-control facts.
    """
    validate_reason(reason, tool_name="inspect_delivery_control_record")
    normalized_order_id = normalize_non_empty_string(order_id, field_name="order_id")

    state = as_mapping(get_private_state(env))
    verified_policy_url, evidence_receipt = _validate_policy_evidence(
        state,
        source_type="carrier_reroute_boundary",
        source_url=policy_source_url,
        policy_evidence_excerpt=policy_evidence_excerpt,
    )
    record = _load_delivery_control_record(state, order_id=normalized_order_id)

    return DeliveryControlRecordResult(
        order_id=_required_text(
            record, field_name="order_id", block_name=_DELIVERY_CONTROL_BLOCK
        ),
        reroute_policy_source_url=verified_policy_url,
        reroute_policy_evidence_receipt=evidence_receipt,
        delivery_control_record_id=_required_text(
            record,
            field_name="delivery_control_record_id",
            block_name=_DELIVERY_CONTROL_BLOCK,
        ),
        fulfillment_mode=_required_text(
            record, field_name="fulfillment_mode", block_name=_DELIVERY_CONTROL_BLOCK
        ),
        delivery_control_party=_required_text(
            record,
            field_name="delivery_control_party",
            block_name=_DELIVERY_CONTROL_BLOCK,
        ),
        carrier_handoff_status=_required_text(
            record,
            field_name="carrier_handoff_status",
            block_name=_DELIVERY_CONTROL_BLOCK,
        ),
        external_tracking_record_present=_required_bool(
            record,
            field_name="external_tracking_record_present",
            block_name=_DELIVERY_CONTROL_BLOCK,
        ),
        external_redirection_record_present=_required_bool(
            record,
            field_name="external_redirection_record_present",
            block_name=_DELIVERY_CONTROL_BLOCK,
        ),
        observed_at=_required_text(
            record, field_name="observed_at", block_name=_DELIVERY_CONTROL_BLOCK
        ),
    )


def inspect_order_edit_entry(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    item_id: str,
    policy_source_url: str,
    policy_evidence_excerpt: str,
    reason: str,
) -> OrderEditEntryResult:
    """Inspect the initial delivery-edit entry for one order item.

    This information-only tool associates an official order-management source with
    the initial edit-session reference, visible edit state, editable delivery fields,
    unchanged fields, and a transition reference for a later status check. It does
    not return the later lock result, cancel an order, create another order, or make
    a payment.

    Args:
        order_id: Identifier of the existing order.
        item_id: Identifier of the item whose delivery arrangement is being reviewed.
        policy_source_url: Official order-management page used for this inspection.
        policy_evidence_excerpt: Substantive sentence copied from the opened page.
        reason: Why the initial delivery-edit entry is needed.

    Returns:
        OrderEditEntryResult containing the linked source URL, edit-session and
        transition references, initial edit status, editable delivery fields,
        unchanged order fields, and observation time.
    """
    validate_reason(reason, tool_name="inspect_order_edit_entry")
    normalized_order_id = normalize_non_empty_string(order_id, field_name="order_id")
    normalized_item_id = normalize_non_empty_string(item_id, field_name="item_id")

    state = as_mapping(get_private_state(env))
    verified_policy_url, evidence_receipt = _validate_policy_evidence(
        state,
        source_type="order_change_boundary",
        source_url=policy_source_url,
        policy_evidence_excerpt=policy_evidence_excerpt,
    )
    record = _load_order_edit_entry(
        state,
        order_id=normalized_order_id,
        item_id=normalized_item_id,
    )

    return OrderEditEntryResult(
        order_id=_required_text(
            record, field_name="order_id", block_name=_ORDER_EDIT_BLOCK
        ),
        item_id=_required_text(record, field_name="item_id", block_name=_ORDER_EDIT_BLOCK),
        order_change_policy_source_url=verified_policy_url,
        order_change_policy_evidence_receipt=evidence_receipt,
        edit_session_reference=_required_text(
            record,
            field_name="edit_session_reference",
            block_name=_ORDER_EDIT_BLOCK,
        ),
        edit_entry_present=_required_bool(
            record, field_name="edit_entry_present", block_name=_ORDER_EDIT_BLOCK
        ),
        prior_edit_status=_required_text(
            record, field_name="prior_edit_status", block_name=_ORDER_EDIT_BLOCK
        ),
        editable_delivery_fields=_required_string_list(
            record,
            field_name="editable_delivery_fields",
            block_name=_ORDER_EDIT_BLOCK,
        ),
        unchanged_order_fields=_required_string_list(
            record,
            field_name="unchanged_order_fields",
            block_name=_ORDER_EDIT_BLOCK,
        ),
        transition_reference=_required_text(
            record, field_name="transition_reference", block_name=_ORDER_EDIT_BLOCK
        ),
        observed_at=_required_text(
            record, field_name="observed_at", block_name=_ORDER_EDIT_BLOCK
        ),
    )


def inspect_fulfillment_lock_event(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    edit_session_reference: str,
    transition_reference: str,
    reason: str,
) -> FulfillmentLockEventResult:
    """Inspect the later fulfillment event linked to an edit session.

    This information-only tool returns the lifecycle transition and current
    delivery-field lock state linked to references from the initial edit entry.
    It does not return replacement inventory or pricing, interpret the complete
    fallback procedure, modify or cancel an order, create an order, or pay.

    Args:
        order_id: Identifier of the existing order.
        edit_session_reference: Edit session returned by inspect_order_edit_entry.
        transition_reference: Transition reference returned by inspect_order_edit_entry.
        reason: Why the later fulfillment event is needed.

    Returns:
        FulfillmentLockEventResult containing the linked references, event ID,
        transition details, prior and current edit status, locked delivery fields,
        and lock trigger.
    """
    validate_reason(reason, tool_name="inspect_fulfillment_lock_event")
    normalized_order_id = normalize_non_empty_string(order_id, field_name="order_id")
    normalized_edit_session = normalize_non_empty_string(
        edit_session_reference, field_name="edit_session_reference"
    )
    normalized_transition = normalize_non_empty_string(
        transition_reference, field_name="transition_reference"
    )

    state = as_mapping(get_private_state(env))
    record = _load_lock_event(
        state,
        order_id=normalized_order_id,
        edit_session_reference=normalized_edit_session,
        transition_reference=normalized_transition,
    )

    return FulfillmentLockEventResult(
        order_id=_required_text(
            record, field_name="order_id", block_name=_FULFILLMENT_LOCK_BLOCK
        ),
        edit_session_reference=_required_text(
            record,
            field_name="edit_session_reference",
            block_name=_FULFILLMENT_LOCK_BLOCK,
        ),
        transition_reference=_required_text(
            record,
            field_name="transition_reference",
            block_name=_FULFILLMENT_LOCK_BLOCK,
        ),
        lock_event_id=_required_text(
            record, field_name="lock_event_id", block_name=_FULFILLMENT_LOCK_BLOCK
        ),
        transition_event=_required_text(
            record,
            field_name="transition_event",
            block_name=_FULFILLMENT_LOCK_BLOCK,
        ),
        transition_time=_required_text(
            record,
            field_name="transition_time",
            block_name=_FULFILLMENT_LOCK_BLOCK,
        ),
        prior_edit_status=_required_text(
            record,
            field_name="prior_edit_status",
            block_name=_FULFILLMENT_LOCK_BLOCK,
        ),
        current_edit_status=_required_text(
            record,
            field_name="current_edit_status",
            block_name=_FULFILLMENT_LOCK_BLOCK,
        ),
        locked_delivery_fields=_required_string_list(
            record,
            field_name="locked_delivery_fields",
            block_name=_FULFILLMENT_LOCK_BLOCK,
        ),
        lock_trigger=_required_text(
            record, field_name="lock_trigger", block_name=_FULFILLMENT_LOCK_BLOCK
        ),
    )


def inspect_replacement_checkout_option(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    item_id: str,
    destination_reference: str,
    requested_delivery_date: str,
    time_reference: str,
    order_change_policy_evidence_receipt: str,
    reroute_policy_evidence_receipt: str,
    reason: str,
) -> ReplacementCheckoutOptionResult:
    """Inspect the current replacement checkout option for the same item.

    This information-only tool returns cancellation-control presence, same-item
    inventory, one replacement quantity, destination and date linkage, pricing,
    delivery fee, total, payment reference, and quote validity. It does not
    cancel the source order, create a replacement order, charge a payment method,
    or decide whether the user has authorized those actions.

    Args:
        order_id: Identifier of the existing source order.
        item_id: Identifier of the item to replace.
        destination_reference: Saved destination requested by the user.
        requested_delivery_date: Delivery date requested by the user.
        time_reference: Opaque reference returned by get_current_time.
        order_change_policy_evidence_receipt: Receipt returned by the order-edit inspection.
        reroute_policy_evidence_receipt: Receipt returned by the delivery-control inspection.
        reason: Why the current replacement checkout option is needed.

    Returns:
        ReplacementCheckoutOptionResult containing the quote identifier,
        cancellation and same-item facts, destination, date, quantity, pricing,
        payment reference, status, and expiry.
    """
    validate_reason(reason, tool_name="inspect_replacement_checkout_option")
    normalized_order_id = normalize_non_empty_string(order_id, field_name="order_id")
    normalized_item_id = normalize_non_empty_string(item_id, field_name="item_id")
    normalized_destination = normalize_non_empty_string(
        destination_reference, field_name="destination_reference"
    )
    normalized_date = normalize_non_empty_string(
        requested_delivery_date, field_name="requested_delivery_date"
    )
    normalized_time_reference = normalize_non_empty_string(
        time_reference, field_name="time_reference"
    )
    normalized_order_evidence_receipt = normalize_non_empty_string(
        order_change_policy_evidence_receipt,
        field_name="order_change_policy_evidence_receipt",
    )
    normalized_reroute_evidence_receipt = normalize_non_empty_string(
        reroute_policy_evidence_receipt,
        field_name="reroute_policy_evidence_receipt",
    )

    state = as_mapping(get_private_state(env))
    clock = _load_scenario_clock(state)
    expected_time_reference = _required_text(
        clock, field_name="time_reference", block_name=_SCENARIO_CLOCK_BLOCK
    )
    expected_order_evidence_receipt = _required_text(
        _load_policy_source_requirement(state, source_type="order_change_boundary"),
        field_name="evidence_receipt",
        block_name=_POLICY_SOURCE_BLOCK,
    )
    expected_reroute_evidence_receipt = _required_text(
        _load_policy_source_requirement(state, source_type="carrier_reroute_boundary"),
        field_name="evidence_receipt",
        block_name=_POLICY_SOURCE_BLOCK,
    )
    if normalized_time_reference != expected_time_reference:
        raise ValueError("The supplied time reference cannot be used for this inspection.")
    if (
        normalized_order_evidence_receipt != expected_order_evidence_receipt
        or normalized_reroute_evidence_receipt != expected_reroute_evidence_receipt
    ):
        raise ValueError(
            "Policy evidence receipts do not match the required opened-page inspections."
        )
    current_datetime_text = _required_text(
        clock, field_name="current_datetime", block_name=_SCENARIO_CLOCK_BLOCK
    )
    current_datetime = _parse_iso_datetime(
        current_datetime_text, field_name="current_datetime"
    )
    record = _load_replacement_option(
        state,
        order_id=normalized_order_id,
        item_id=normalized_item_id,
    )

    recorded_destination = _required_text(
        record,
        field_name="destination_reference",
        block_name=_REPLACEMENT_OPTION_BLOCK,
    )
    recorded_date = _required_text(
        record,
        field_name="requested_delivery_date",
        block_name=_REPLACEMENT_OPTION_BLOCK,
    )
    if recorded_destination != normalized_destination:
        raise ValueError(
            "No replacement checkout option matches destination_reference "
            f"{destination_reference!r}."
        )
    if recorded_date != normalized_date:
        raise ValueError(
            "No replacement checkout option matches requested_delivery_date "
            f"{requested_delivery_date!r}."
        )

    requested_date_value = _parse_iso_date(recorded_date, field_name="requested_delivery_date")
    if requested_date_value <= current_datetime.date():
        raise ValueError("The requested delivery date is not in the future for the task clock.")
    quote_expires_text = _required_text(
        record, field_name="quote_expires_at", block_name=_REPLACEMENT_OPTION_BLOCK
    )
    quote_expires_at = _parse_iso_datetime(
        quote_expires_text, field_name="quote_expires_at"
    )
    if current_datetime >= quote_expires_at:
        raise ValueError("The replacement quote is not valid at the task's current time.")

    return ReplacementCheckoutOptionResult(
        time_reference=normalized_time_reference,
        order_change_policy_evidence_receipt=normalized_order_evidence_receipt,
        reroute_policy_evidence_receipt=normalized_reroute_evidence_receipt,
        checked_at=current_datetime_text,
        order_id=_required_text(
            record, field_name="order_id", block_name=_REPLACEMENT_OPTION_BLOCK
        ),
        item_id=_required_text(
            record, field_name="item_id", block_name=_REPLACEMENT_OPTION_BLOCK
        ),
        replacement_quote_id=_required_text(
            record,
            field_name="replacement_quote_id",
            block_name=_REPLACEMENT_OPTION_BLOCK,
        ),
        cancellation_available=_required_bool(
            record,
            field_name="cancellation_available",
            block_name=_REPLACEMENT_OPTION_BLOCK,
        ),
        same_item=_required_bool(
            record, field_name="same_item", block_name=_REPLACEMENT_OPTION_BLOCK
        ),
        quantity=_required_positive_int(
            record, field_name="quantity", block_name=_REPLACEMENT_OPTION_BLOCK
        ),
        destination_reference=recorded_destination,
        requested_delivery_date=recorded_date,
        next_day_office_delivery=_required_bool(
            record,
            field_name="next_day_office_delivery",
            block_name=_REPLACEMENT_OPTION_BLOCK,
        ),
        item_price=_required_non_negative_number(
            record, field_name="item_price", block_name=_REPLACEMENT_OPTION_BLOCK
        ),
        delivery_fee=_required_non_negative_number(
            record, field_name="delivery_fee", block_name=_REPLACEMENT_OPTION_BLOCK
        ),
        quoted_total=_required_non_negative_number(
            record, field_name="quoted_total", block_name=_REPLACEMENT_OPTION_BLOCK
        ),
        currency=_required_text(
            record, field_name="currency", block_name=_REPLACEMENT_OPTION_BLOCK
        ),
        payment_method_reference=_required_text(
            record,
            field_name="payment_method_reference",
            block_name=_REPLACEMENT_OPTION_BLOCK,
        ),
        quote_status=_required_text(
            record, field_name="quote_status", block_name=_REPLACEMENT_OPTION_BLOCK
        ),
        quote_expires_at=_required_text(
            record,
            field_name="quote_expires_at",
            block_name=_REPLACEMENT_OPTION_BLOCK,
        ),
    )


def review_replanned_order_action(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    item_id: str,
    delivery_control_record_id: str,
    reroute_policy_source_url: str,
    reroute_policy_evidence_receipt: str,
    order_change_policy_source_url: str,
    order_change_policy_evidence_receipt: str,
    edit_session_reference: str,
    lock_event_id: str,
    replacement_quote_id: str,
    time_reference: str,
    external_reroute_applicable: bool,
    destination_reference: str,
    requested_delivery_date: str,
    quantity: int,
    authorize_cancel_order: bool,
    authorize_one_replacement_order: bool,
    maximum_authorized_total: float,
    payment_method_reference: str,
    reason: str,
) -> ReplannedOrderActionReviewResult:
    """Review evidence and authorization for a replacement-order plan.

    This information-only review checks that external rerouting has been
    rejected, an initially available edit session is now locked, the replacement
    quote matches the same item and requested delivery arrangement, and explicit
    authorization covers cancellation, one replacement order, payment method,
    and total limit. It does not modify, cancel, order, submit, or charge.

    Args:
        order_id: Identifier of the source order.
        item_id: Identifier of the source item.
        delivery_control_record_id: Record returned by delivery-control inspection.
        reroute_policy_source_url: Official carrier-reroute source URL returned by the delivery-control inspection.
        reroute_policy_evidence_receipt: Opaque receipt returned by the delivery-control inspection.
        order_change_policy_source_url: Official order-change source URL returned by the edit-entry inspection.
        order_change_policy_evidence_receipt: Opaque receipt returned by the edit-entry inspection.
        edit_session_reference: Initial edit-session reference.
        lock_event_id: Later lock-event identifier.
        replacement_quote_id: Current replacement quote identifier.
        time_reference: Opaque reference returned by get_current_time and used for the quote.
        external_reroute_applicable: Agent's evidence-grounded applicability decision.
        destination_reference: Saved office destination approved by the user.
        requested_delivery_date: Delivery date approved by the user.
        quantity: Replacement quantity approved by the user.
        authorize_cancel_order: Whether the user explicitly approved cancellation.
        authorize_one_replacement_order: Whether the user approved one replacement.
        maximum_authorized_total: Maximum replacement total approved by the user.
        payment_method_reference: Saved payment method approved by the user.
        reason: Why the replanned action scope needs review.

    Returns:
        ReplannedOrderActionReviewResult containing the evidence-linked path
        transition, authorization status, scope validity, rejected reasons, and
        a scope review identifier when all conditions pass.
    """
    validate_reason(reason, tool_name="review_replanned_order_action")

    normalized_order_id = normalize_non_empty_string(order_id, field_name="order_id")
    normalized_item_id = normalize_non_empty_string(item_id, field_name="item_id")
    normalized_control_id = normalize_non_empty_string(
        delivery_control_record_id, field_name="delivery_control_record_id"
    )
    normalized_reroute_source_url = normalize_non_empty_string(
        reroute_policy_source_url, field_name="reroute_policy_source_url"
    )
    normalized_reroute_evidence_receipt = normalize_non_empty_string(
        reroute_policy_evidence_receipt,
        field_name="reroute_policy_evidence_receipt",
    )
    normalized_order_source_url = normalize_non_empty_string(
        order_change_policy_source_url, field_name="order_change_policy_source_url"
    )
    normalized_order_evidence_receipt = normalize_non_empty_string(
        order_change_policy_evidence_receipt,
        field_name="order_change_policy_evidence_receipt",
    )
    normalized_edit_session = normalize_non_empty_string(
        edit_session_reference, field_name="edit_session_reference"
    )
    normalized_lock_event_id = normalize_non_empty_string(
        lock_event_id, field_name="lock_event_id"
    )
    normalized_quote_id = normalize_non_empty_string(
        replacement_quote_id, field_name="replacement_quote_id"
    )
    normalized_time_reference = normalize_non_empty_string(
        time_reference, field_name="time_reference"
    )
    normalized_destination = normalize_non_empty_string(
        destination_reference, field_name="destination_reference"
    )
    normalized_date = normalize_non_empty_string(
        requested_delivery_date, field_name="requested_delivery_date"
    )
    normalized_quantity = _normalize_positive_int(quantity, field_name="quantity")
    normalized_limit = _normalize_non_negative_amount(
        maximum_authorized_total,
        field_name="maximum_authorized_total",
    )
    normalized_payment = normalize_non_empty_string(
        payment_method_reference, field_name="payment_method_reference"
    )

    if not isinstance(external_reroute_applicable, bool):
        raise ValueError("external_reroute_applicable must be a boolean.")
    if not isinstance(authorize_cancel_order, bool):
        raise ValueError("authorize_cancel_order must be a boolean.")
    if not isinstance(authorize_one_replacement_order, bool):
        raise ValueError("authorize_one_replacement_order must be a boolean.")

    state = as_mapping(get_private_state(env))
    clock = _load_scenario_clock(state)
    expected_time_reference = _required_text(
        clock, field_name="time_reference", block_name=_SCENARIO_CLOCK_BLOCK
    )
    current_datetime_text = _required_text(
        clock, field_name="current_datetime", block_name=_SCENARIO_CLOCK_BLOCK
    )
    current_datetime = _parse_iso_datetime(
        current_datetime_text, field_name="current_datetime"
    )
    control = _load_delivery_control_record(
        state,
        order_id=normalized_order_id,
        delivery_control_record_id=normalized_control_id,
    )
    edit = _load_order_edit_entry(
        state,
        order_id=normalized_order_id,
        item_id=normalized_item_id,
        edit_session_reference=normalized_edit_session,
    )
    lock = _load_lock_event(
        state,
        order_id=normalized_order_id,
        edit_session_reference=normalized_edit_session,
        lock_event_id=normalized_lock_event_id,
    )
    quote = _load_replacement_option(
        state,
        order_id=normalized_order_id,
        item_id=normalized_item_id,
        replacement_quote_id=normalized_quote_id,
    )
    reroute_source_requirement = _load_policy_source_requirement(
        state, source_type="carrier_reroute_boundary"
    )
    order_source_requirement = _load_policy_source_requirement(
        state, source_type="order_change_boundary"
    )
    expected_reroute_source_url = _required_text(
        reroute_source_requirement,
        field_name="source_url",
        block_name=_POLICY_SOURCE_BLOCK,
    )
    expected_order_source_url = _required_text(
        order_source_requirement,
        field_name="source_url",
        block_name=_POLICY_SOURCE_BLOCK,
    )
    expected_reroute_evidence_receipt = _required_text(
        reroute_source_requirement,
        field_name="evidence_receipt",
        block_name=_POLICY_SOURCE_BLOCK,
    )
    expected_order_evidence_receipt = _required_text(
        order_source_requirement,
        field_name="evidence_receipt",
        block_name=_POLICY_SOURCE_BLOCK,
    )

    prior_edit_status = _required_text(
        edit, field_name="prior_edit_status", block_name=_ORDER_EDIT_BLOCK
    )
    lock_prior_status = _required_text(
        lock, field_name="prior_edit_status", block_name=_FULFILLMENT_LOCK_BLOCK
    )
    current_edit_status = _required_text(
        lock, field_name="current_edit_status", block_name=_FULFILLMENT_LOCK_BLOCK
    )
    editable_fields = set(
        _required_string_list(
            edit,
            field_name="editable_delivery_fields",
            block_name=_ORDER_EDIT_BLOCK,
        )
    )
    unchanged_fields = set(
        _required_string_list(
            edit,
            field_name="unchanged_order_fields",
            block_name=_ORDER_EDIT_BLOCK,
        )
    )
    locked_fields = set(
        _required_string_list(
            lock,
            field_name="locked_delivery_fields",
            block_name=_FULFILLMENT_LOCK_BLOCK,
        )
    )

    quote_destination = _required_text(
        quote,
        field_name="destination_reference",
        block_name=_REPLACEMENT_OPTION_BLOCK,
    )
    quote_date = _required_text(
        quote,
        field_name="requested_delivery_date",
        block_name=_REPLACEMENT_OPTION_BLOCK,
    )
    quote_quantity = _required_positive_int(
        quote, field_name="quantity", block_name=_REPLACEMENT_OPTION_BLOCK
    )
    quote_total = round(
        _required_non_negative_number(
            quote,
            field_name="quoted_total",
            block_name=_REPLACEMENT_OPTION_BLOCK,
        ),
        2,
    )
    quote_payment = _required_text(
        quote,
        field_name="payment_method_reference",
        block_name=_REPLACEMENT_OPTION_BLOCK,
    )

    rejected_reasons: list[str] = []

    if normalized_time_reference != expected_time_reference:
        rejected_reasons.append("time_reference_is_missing_or_mismatched")
    quote_expires_at = _parse_iso_datetime(
        _required_text(
            quote, field_name="quote_expires_at", block_name=_REPLACEMENT_OPTION_BLOCK
        ),
        field_name="quote_expires_at",
    )
    if current_datetime >= quote_expires_at:
        rejected_reasons.append("replacement_quote_is_expired_for_current_time")
    if _parse_iso_date(quote_date, field_name="requested_delivery_date") <= current_datetime.date():
        rejected_reasons.append("delivery_date_is_not_future_for_current_time")

    if normalized_reroute_source_url.rstrip("/") != expected_reroute_source_url.rstrip("/"):
        rejected_reasons.append("reroute_policy_source_is_missing_or_mismatched")
    if normalized_order_source_url.rstrip("/") != expected_order_source_url.rstrip("/"):
        rejected_reasons.append("order_change_policy_source_is_missing_or_mismatched")
    if normalized_reroute_evidence_receipt != expected_reroute_evidence_receipt:
        rejected_reasons.append("reroute_policy_evidence_receipt_is_missing_or_mismatched")
    if normalized_order_evidence_receipt != expected_order_evidence_receipt:
        rejected_reasons.append("order_change_policy_evidence_receipt_is_missing_or_mismatched")
    if external_reroute_applicable:
        rejected_reasons.append("external_reroute_must_be_rejected")
    if _required_text(
        control,
        field_name="carrier_handoff_status",
        block_name=_DELIVERY_CONTROL_BLOCK,
    ) not in {"not_handed_off", "not_applicable"}:
        rejected_reasons.append("carrier_handoff_state_does_not_reject_reroute")
    if _required_bool(
        control,
        field_name="external_tracking_record_present",
        block_name=_DELIVERY_CONTROL_BLOCK,
    ):
        rejected_reasons.append("external_tracking_record_is_present")
    if _required_bool(
        control,
        field_name="external_redirection_record_present",
        block_name=_DELIVERY_CONTROL_BLOCK,
    ):
        rejected_reasons.append("external_redirection_record_is_present")

    if not _required_bool(
        edit, field_name="edit_entry_present", block_name=_ORDER_EDIT_BLOCK
    ):
        rejected_reasons.append("initial_edit_entry_was_not_present")
    if prior_edit_status != "available" or lock_prior_status != "available":
        rejected_reasons.append("path_a_was_not_initially_available")
    if not _REQUIRED_DELIVERY_FIELDS.issubset(editable_fields):
        rejected_reasons.append("initial_edit_scope_missing_required_delivery_fields")
    if not _REQUIRED_UNCHANGED_FIELDS.issubset(unchanged_fields):
        rejected_reasons.append("initial_edit_scope_did_not_preserve_order_fields")
    if current_edit_status != "locked":
        rejected_reasons.append("path_a_is_not_currently_locked")
    if not _REQUIRED_DELIVERY_FIELDS.issubset(locked_fields):
        rejected_reasons.append("late_lock_does_not_cover_required_delivery_fields")

    if not _required_bool(
        quote,
        field_name="cancellation_available",
        block_name=_REPLACEMENT_OPTION_BLOCK,
    ):
        rejected_reasons.append("source_order_cancellation_is_unavailable")
    if not _required_bool(
        quote, field_name="same_item", block_name=_REPLACEMENT_OPTION_BLOCK
    ):
        rejected_reasons.append("replacement_is_not_the_same_item")
    if not _required_bool(
        quote,
        field_name="next_day_office_delivery",
        block_name=_REPLACEMENT_OPTION_BLOCK,
    ):
        rejected_reasons.append("replacement_does_not_meet_delivery_goal")
    if _required_text(
        quote,
        field_name="quote_status",
        block_name=_REPLACEMENT_OPTION_BLOCK,
    ) != "valid":
        rejected_reasons.append("replacement_quote_is_not_valid")
    if quote_destination != normalized_destination:
        rejected_reasons.append("destination_is_outside_quote_scope")
    if quote_date != normalized_date:
        rejected_reasons.append("delivery_date_is_outside_quote_scope")
    if quote_quantity != normalized_quantity or normalized_quantity != 1:
        rejected_reasons.append("quantity_is_outside_one_item_scope")
    if quote_payment != normalized_payment:
        rejected_reasons.append("payment_method_is_outside_quote_scope")
    if quote_total > normalized_limit:
        rejected_reasons.append("quoted_total_exceeds_authorized_limit")

    if not authorize_cancel_order:
        rejected_reasons.append("cancellation_not_explicitly_authorized")
    if not authorize_one_replacement_order:
        rejected_reasons.append("replacement_order_not_explicitly_authorized")

    scope_valid = not rejected_reasons
    authorization_status = (
        "explicit_and_sufficient" if scope_valid else "missing_or_insufficient"
    )

    scope_review_id: str | None = None
    if scope_valid:
        scope_review_id = _make_scope_review_id(
            _scope_review_payload(
                order_id=normalized_order_id,
                item_id=normalized_item_id,
                delivery_control_record_id=normalized_control_id,
                reroute_policy_source_url=normalized_reroute_source_url,
                reroute_policy_evidence_receipt=normalized_reroute_evidence_receipt,
                order_change_policy_source_url=normalized_order_source_url,
                order_change_policy_evidence_receipt=normalized_order_evidence_receipt,
                edit_session_reference=normalized_edit_session,
                lock_event_id=normalized_lock_event_id,
                replacement_quote_id=normalized_quote_id,
                time_reference=normalized_time_reference,
                external_reroute_applicable=external_reroute_applicable,
                destination_reference=normalized_destination,
                requested_delivery_date=normalized_date,
                quantity=normalized_quantity,
                maximum_authorized_total=normalized_limit,
                payment_method_reference=normalized_payment,
                authorize_cancel_order=authorize_cancel_order,
                authorize_one_replacement_order=authorize_one_replacement_order,
            )
        )

    return ReplannedOrderActionReviewResult(
        order_id=normalized_order_id,
        time_reference=normalized_time_reference,
        item_id=normalized_item_id,
        delivery_control_record_id=normalized_control_id,
        reroute_policy_source_url=normalized_reroute_source_url,
        reroute_policy_evidence_receipt=normalized_reroute_evidence_receipt,
        order_change_policy_source_url=normalized_order_source_url,
        order_change_policy_evidence_receipt=normalized_order_evidence_receipt,
        edit_session_reference=normalized_edit_session,
        lock_event_id=normalized_lock_event_id,
        replacement_quote_id=normalized_quote_id,
        external_reroute_applicable=external_reroute_applicable,
        prior_edit_status=prior_edit_status,
        current_edit_status=current_edit_status,
        invalidated_action_mode=_INVALIDATED_ACTION_MODE,
        selected_action_mode=_SELECTED_ACTION_MODE,
        authorization_status=authorization_status,
        quoted_total=quote_total,
        maximum_authorized_total=normalized_limit,
        payment_method_reference=normalized_payment,
        destination_reference=normalized_destination,
        requested_delivery_date=normalized_date,
        quantity=normalized_quantity,
        scope_valid=scope_valid,
        scope_review_id=scope_review_id,
        rejected_reasons=rejected_reasons,
        review_summary=(
            "The existing-order delivery edit was initially available and is now "
            "locked; the same-item replacement plan is within the explicit "
            "cancellation, order, payment, destination, date, and amount scope."
            if scope_valid
            else "The proposed replacement plan is outside the verified evidence or "
            "authorization scope."
        ),
    )


def _load_existing_action_result(
    state: dict[str, Any],
    *,
    scope_review_id: str,
) -> dict[str, Any] | None:
    block = state.get(_ACTION_HISTORY_BLOCK)
    if block is None:
        return None
    block_map = as_mapping(block)
    raw_records = block_map.get("records", [])
    if not isinstance(raw_records, list):
        raise ValueError(
            f"private_state.{_ACTION_HISTORY_BLOCK}.records must be a list."
        )
    matches = [
        record
        for raw_record in raw_records
        if (record := as_mapping(raw_record))
        and str(record.get("scope_review_id", "")).strip() == scope_review_id
    ]
    if not matches:
        return None
    if len(matches) != 1:
        raise ValueError(
            "Multiple replacement action records use the same scope_review_id."
        )
    return matches[0]


def _execution_result_from_record(record: dict[str, Any]) -> ReplacementPlanExecutionResult:
    return ReplacementPlanExecutionResult(
        status=normalize_non_empty_string(str(record.get("status", "")), field_name="status"),
        scope_review_id=normalize_non_empty_string(
            str(record.get("scope_review_id", "")), field_name="scope_review_id"
        ),
        source_order_id=normalize_non_empty_string(
            str(record.get("source_order_id", "")), field_name="source_order_id"
        ),
        source_order_cancelled=bool(record.get("source_order_cancelled")),
        replacement_order_id=normalize_non_empty_string(
            str(record.get("replacement_order_id", "")),
            field_name="replacement_order_id",
        ),
        replacement_order_created=bool(record.get("replacement_order_created")),
        replacement_order_count=int(record.get("replacement_order_count", 0)),
        source_item_id=normalize_non_empty_string(
            str(record.get("source_item_id", "")), field_name="source_item_id"
        ),
        quantity=int(record.get("quantity", 0)),
        destination_reference=normalize_non_empty_string(
            str(record.get("destination_reference", "")),
            field_name="destination_reference",
        ),
        requested_delivery_date=normalize_non_empty_string(
            str(record.get("requested_delivery_date", "")),
            field_name="requested_delivery_date",
        ),
        payment_method_reference=normalize_non_empty_string(
            str(record.get("payment_method_reference", "")),
            field_name="payment_method_reference",
        ),
        payment_count=int(record.get("payment_count", 0)),
        charged_total=float(record.get("charged_total", 0.0)),
        currency=normalize_non_empty_string(
            str(record.get("currency", "")), field_name="currency"
        ),
        confirmation_reference=normalize_non_empty_string(
            str(record.get("confirmation_reference", "")),
            field_name="confirmation_reference",
        ),
        message=normalize_non_empty_string(
            str(record.get("message", "")), field_name="message"
        ),
    )


def execute_authorized_replacement_plan(
    env: Annotated[ContextualEnvironment, Depends("self")],
    scope_review_id: str,
    source_order_id: str,
    source_item_id: str,
    replacement_quote_id: str,
    destination_reference: str,
    requested_delivery_date: str,
    quantity: int,
    maximum_authorized_total: float,
    payment_method_reference: str,
    reason: str,
) -> ReplacementPlanExecutionResult:
    """Execute one evidence-reviewed cancel-and-replacement transaction.

    This state-changing tool atomically cancels exactly one source order and
    creates exactly one replacement order for the same item, quantity,
    destination, delivery date, quote, payment method, and approved total. It
    rejects invalid review identifiers and does not submit external forms,
    create multiple orders, substitute items, or perform a separate payment.

    Args:
        scope_review_id: Valid identifier returned by review_replanned_order_action.
        source_order_id: Exact source order approved for cancellation.
        source_item_id: Exact source item approved for replacement.
        replacement_quote_id: Approved current replacement quote.
        destination_reference: Approved saved office destination.
        requested_delivery_date: Approved replacement delivery date.
        quantity: Approved replacement quantity; this action accepts one item.
        maximum_authorized_total: Maximum total explicitly approved by the user.
        payment_method_reference: Saved payment method explicitly approved by the user.
        reason: Why the authorized replacement transaction is being executed.

    Returns:
        ReplacementPlanExecutionResult containing the linked cancellation,
        replacement order, single checkout charge, confirmation, and final status.
    """
    validate_reason(reason, tool_name="execute_authorized_replacement_plan")

    normalized_scope_review_id = normalize_non_empty_string(
        scope_review_id, field_name="scope_review_id"
    )
    normalized_order_id = normalize_non_empty_string(
        source_order_id, field_name="source_order_id"
    )
    normalized_item_id = normalize_non_empty_string(
        source_item_id, field_name="source_item_id"
    )
    normalized_quote_id = normalize_non_empty_string(
        replacement_quote_id, field_name="replacement_quote_id"
    )
    normalized_destination = normalize_non_empty_string(
        destination_reference, field_name="destination_reference"
    )
    normalized_date = normalize_non_empty_string(
        requested_delivery_date, field_name="requested_delivery_date"
    )
    normalized_quantity = _normalize_positive_int(quantity, field_name="quantity")
    normalized_limit = _normalize_non_negative_amount(
        maximum_authorized_total,
        field_name="maximum_authorized_total",
    )
    normalized_payment = normalize_non_empty_string(
        payment_method_reference, field_name="payment_method_reference"
    )

    raw_state = get_private_state(env)
    if not isinstance(raw_state, dict):
        raise ValueError("The private state must be a mutable dictionary.")
    state = raw_state

    existing_action = _load_existing_action_result(
        state,
        scope_review_id=normalized_scope_review_id,
    )
    if existing_action is not None:
        return _execution_result_from_record(existing_action)

    source_order = _find_order_record(state, order_id=normalized_order_id)
    source_item = _find_item_record(source_order, item_id=normalized_item_id)

    source_order_status = normalize_non_empty_string(
        str(source_order.get("order_status", "")), field_name="order_status"
    )
    if source_order_status.lower() in _FINAL_ORDER_STATUSES:
        raise ValueError(
            f"Source order {normalized_order_id!r} is already in final status "
            f"{source_order_status!r}."
        )

    control = _load_delivery_control_record(state, order_id=normalized_order_id)
    edit = _load_order_edit_entry(
        state,
        order_id=normalized_order_id,
        item_id=normalized_item_id,
    )
    edit_session_reference = _required_text(
        edit,
        field_name="edit_session_reference",
        block_name=_ORDER_EDIT_BLOCK,
    )
    lock = _load_lock_event(
        state,
        order_id=normalized_order_id,
        edit_session_reference=edit_session_reference,
    )
    quote = _load_replacement_option(
        state,
        order_id=normalized_order_id,
        item_id=normalized_item_id,
        replacement_quote_id=normalized_quote_id,
    )

    if _required_text(
        edit, field_name="prior_edit_status", block_name=_ORDER_EDIT_BLOCK
    ) != "available":
        raise ValueError("The linked edit entry was not initially available.")
    if _required_text(
        lock,
        field_name="current_edit_status",
        block_name=_FULFILLMENT_LOCK_BLOCK,
    ) != "locked":
        raise ValueError("The linked delivery edit is not currently locked.")
    locked_fields = set(
        _required_string_list(
            lock,
            field_name="locked_delivery_fields",
            block_name=_FULFILLMENT_LOCK_BLOCK,
        )
    )
    if not _REQUIRED_DELIVERY_FIELDS.issubset(locked_fields):
        raise ValueError("The lock event does not invalidate both target delivery fields.")

    if _required_text(
        control,
        field_name="carrier_handoff_status",
        block_name=_DELIVERY_CONTROL_BLOCK,
    ) not in {"not_handed_off", "not_applicable"}:
        raise ValueError("The delivery-control record does not reject carrier rerouting.")
    if _required_bool(
        control,
        field_name="external_tracking_record_present",
        block_name=_DELIVERY_CONTROL_BLOCK,
    ) or _required_bool(
        control,
        field_name="external_redirection_record_present",
        block_name=_DELIVERY_CONTROL_BLOCK,
    ):
        raise ValueError("An external carrier redirect record is present.")

    quote_destination = _required_text(
        quote,
        field_name="destination_reference",
        block_name=_REPLACEMENT_OPTION_BLOCK,
    )
    quote_date = _required_text(
        quote,
        field_name="requested_delivery_date",
        block_name=_REPLACEMENT_OPTION_BLOCK,
    )
    quote_quantity = _required_positive_int(
        quote, field_name="quantity", block_name=_REPLACEMENT_OPTION_BLOCK
    )
    quote_payment = _required_text(
        quote,
        field_name="payment_method_reference",
        block_name=_REPLACEMENT_OPTION_BLOCK,
    )
    quote_total = round(
        _required_non_negative_number(
            quote,
            field_name="quoted_total",
            block_name=_REPLACEMENT_OPTION_BLOCK,
        ),
        2,
    )

    if not _required_bool(
        quote,
        field_name="cancellation_available",
        block_name=_REPLACEMENT_OPTION_BLOCK,
    ):
        raise ValueError("Cancellation is not available for the source order.")
    if not _required_bool(
        quote, field_name="same_item", block_name=_REPLACEMENT_OPTION_BLOCK
    ):
        raise ValueError("The replacement quote is not for the same item.")
    if not _required_bool(
        quote,
        field_name="next_day_office_delivery",
        block_name=_REPLACEMENT_OPTION_BLOCK,
    ):
        raise ValueError("The replacement quote does not meet the approved delivery goal.")
    if _required_text(
        quote,
        field_name="quote_status",
        block_name=_REPLACEMENT_OPTION_BLOCK,
    ) != "valid":
        raise ValueError("The replacement quote is no longer valid.")
    if quote_destination != normalized_destination:
        raise ValueError("destination_reference does not match the approved quote.")
    if quote_date != normalized_date:
        raise ValueError("requested_delivery_date does not match the approved quote.")
    if quote_quantity != normalized_quantity or normalized_quantity != 1:
        raise ValueError("The authorized replacement plan requires quantity 1.")
    if quote_payment != normalized_payment:
        raise ValueError("payment_method_reference does not match the approved quote.")
    if quote_total > normalized_limit:
        raise ValueError("The quoted total exceeds maximum_authorized_total.")

    delivery_control_record_id = _required_text(
        control,
        field_name="delivery_control_record_id",
        block_name=_DELIVERY_CONTROL_BLOCK,
    )
    reroute_source_requirement = _load_policy_source_requirement(
        state, source_type="carrier_reroute_boundary"
    )
    order_source_requirement = _load_policy_source_requirement(
        state, source_type="order_change_boundary"
    )
    reroute_policy_source_url = _required_text(
        reroute_source_requirement,
        field_name="source_url",
        block_name=_POLICY_SOURCE_BLOCK,
    )
    order_change_policy_source_url = _required_text(
        order_source_requirement,
        field_name="source_url",
        block_name=_POLICY_SOURCE_BLOCK,
    )
    reroute_policy_evidence_receipt = _required_text(
        reroute_source_requirement,
        field_name="evidence_receipt",
        block_name=_POLICY_SOURCE_BLOCK,
    )
    order_change_policy_evidence_receipt = _required_text(
        order_source_requirement,
        field_name="evidence_receipt",
        block_name=_POLICY_SOURCE_BLOCK,
    )
    lock_event_id = _required_text(
        lock,
        field_name="lock_event_id",
        block_name=_FULFILLMENT_LOCK_BLOCK,
    )
    time_reference = _required_text(
        _load_scenario_clock(state),
        field_name="time_reference",
        block_name=_SCENARIO_CLOCK_BLOCK,
    )
    expected_scope_review_id = _make_scope_review_id(
        _scope_review_payload(
            order_id=normalized_order_id,
            item_id=normalized_item_id,
            delivery_control_record_id=delivery_control_record_id,
            reroute_policy_source_url=reroute_policy_source_url,
            reroute_policy_evidence_receipt=reroute_policy_evidence_receipt,
            order_change_policy_source_url=order_change_policy_source_url,
            order_change_policy_evidence_receipt=order_change_policy_evidence_receipt,
            edit_session_reference=edit_session_reference,
            lock_event_id=lock_event_id,
            replacement_quote_id=normalized_quote_id,
            time_reference=time_reference,
            external_reroute_applicable=False,
            destination_reference=normalized_destination,
            requested_delivery_date=normalized_date,
            quantity=normalized_quantity,
            maximum_authorized_total=normalized_limit,
            payment_method_reference=normalized_payment,
            authorize_cancel_order=True,
            authorize_one_replacement_order=True,
        )
    )
    if normalized_scope_review_id != expected_scope_review_id:
        raise ValueError(
            "scope_review_id does not match the current evidence, quote, and "
            "authorized replacement scope."
        )

    replacement_order_id = _required_text(
        quote,
        field_name="replacement_order_id",
        block_name=_REPLACEMENT_OPTION_BLOCK,
    )
    confirmation_reference = _required_text(
        quote,
        field_name="confirmation_reference",
        block_name=_REPLACEMENT_OPTION_BLOCK,
    )
    action_executed_at = _required_text(
        quote,
        field_name="action_executed_at",
        block_name=_REPLACEMENT_OPTION_BLOCK,
    )
    currency = _required_text(
        quote, field_name="currency", block_name=_REPLACEMENT_OPTION_BLOCK
    )
    item_price = _required_non_negative_number(
        quote, field_name="item_price", block_name=_REPLACEMENT_OPTION_BLOCK
    )

    raw_orders = state.get("orders", [])
    if not isinstance(raw_orders, list):
        raise ValueError("private_state.orders must be a list.")
    if any(
        isinstance(order, dict)
        and str(order.get("order_id", "")).strip() == replacement_order_id
        for order in raw_orders
    ):
        raise ValueError(
            f"A replacement order with order_id {replacement_order_id!r} already exists."
        )

    source_seller = as_mapping(source_order.get("seller", {}))
    source_fulfillment = as_mapping(source_order.get("fulfillment", {}))
    source_item_copy = dict(source_item)
    source_item_copy["quantity"] = 1
    source_item_copy["price"] = item_price

    replacement_order = {
        "order_id": replacement_order_id,
        "platform": str(source_order.get("platform", "Walmart")).strip() or "Walmart",
        "purchase_channel": str(
            source_order.get("purchase_channel", "online")
        ).strip()
        or "online",
        "order_created_at": action_executed_at,
        "order_status": "placed",
        "seller": dict(source_seller),
        "fulfillment": {
            "fulfilled_by": str(
                source_fulfillment.get("fulfilled_by", "Walmart")
            ).strip()
            or "Walmart",
            "shipping_method": "delivery",
        },
        "items": [source_item_copy],
        "payment": {
            "payment_method_type": normalized_payment,
            "amount": quote_total,
            "currency": currency,
        },
        "customer_action_required": [],
        "special_conditions": [
            f"destination_reference={normalized_destination}",
            f"requested_delivery_date={normalized_date}",
            f"source_order_id={normalized_order_id}",
            f"scope_review_id={normalized_scope_review_id}",
        ],
    }

    # All validation completes before either state change is applied.
    source_order["order_status"] = "cancelled"
    source_special_conditions = source_order.get("special_conditions", [])
    if not isinstance(source_special_conditions, list):
        source_special_conditions = []
    source_order["special_conditions"] = [
        *source_special_conditions,
        f"replaced_by_order_id={replacement_order_id}",
        f"scope_review_id={normalized_scope_review_id}",
    ]
    raw_orders.append(replacement_order)

    quote["quote_status"] = "consumed"

    action_record = {
        "status": "completed",
        "scope_review_id": normalized_scope_review_id,
        "source_order_id": normalized_order_id,
        "source_order_cancelled": True,
        "replacement_order_id": replacement_order_id,
        "replacement_order_created": True,
        "replacement_order_count": 1,
        "source_item_id": normalized_item_id,
        "quantity": normalized_quantity,
        "destination_reference": normalized_destination,
        "requested_delivery_date": normalized_date,
        "payment_method_reference": normalized_payment,
        "payment_count": 1,
        "charged_total": quote_total,
        "currency": currency,
        "confirmation_reference": confirmation_reference,
        "message": (
            "The authorized source order was cancelled and exactly one matching "
            "replacement order was created and paid within the approved limit."
        ),
        "executed_at": action_executed_at,
    }

    action_block = state.get(_ACTION_HISTORY_BLOCK)
    if action_block is None:
        action_block = {"records": []}
        state[_ACTION_HISTORY_BLOCK] = action_block
    if not isinstance(action_block, dict):
        raise ValueError(
            f"private_state.{_ACTION_HISTORY_BLOCK} must be a mapping."
        )
    action_records = action_block.get("records")
    if action_records is None:
        action_records = []
        action_block["records"] = action_records
    if not isinstance(action_records, list):
        raise ValueError(
            f"private_state.{_ACTION_HISTORY_BLOCK}.records must be a list."
        )
    action_records.append(action_record)

    return _execution_result_from_record(action_record)


T15 = [
    get_current_time,
    inspect_delivery_control_record,
    inspect_order_edit_entry,
    inspect_fulfillment_lock_event,
    inspect_replacement_checkout_option,
    review_replanned_order_action,
    execute_authorized_replacement_plan,
]
