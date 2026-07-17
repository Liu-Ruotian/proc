from __future__ import annotations

from typing import Annotated, Any
import re

from pydantic import BaseModel

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)


class ActiveBuyerRequestRecord(BaseModel):
    order_id: str
    request_id: str
    issue_category: str
    request_status: str
    opened_at: str
    observed_at: str


class SellerResolutionActivityRecord(BaseModel):
    order_id: str
    request_id: str
    activity_checkpoint_id: str
    seller_replied_at: str | None = None
    carrier_name: str | None = None
    carrier_trace_opened_at: str | None = None
    latest_carrier_scan_at: str | None = None
    refund_recorded_at: str | None = None
    replacement_recorded_at: str | None = None
    observed_at: str


class SellerStageTransitionRecord(BaseModel):
    order_id: str
    request_id: str
    activity_checkpoint_id: str
    transition_event_id: str
    response_window_closed_at: str
    refund_recorded_at: str | None = None
    replacement_recorded_at: str | None = None
    other_resolution_recorded_at: str | None = None
    observed_at: str


class RequestActionEntryRecord(BaseModel):
    order_id: str
    request_id: str
    transition_event_id: str
    action_entry_id: str
    entry_state: str
    observed_at: str


class RequestActionResult(BaseModel):
    status: str
    order_id: str
    request_id: str
    action_entry_id: str
    applied_action: str
    confirmation_reference: str
    submitted_at: str
    message: str


def _load_records_block(
    state: dict[str, Any],
    *,
    block_name: str,
) -> list[dict[str, Any]]:
    block = as_mapping(state.get(block_name, {}))
    raw_records = block.get("records", [])

    if not isinstance(raw_records, list):
        raise ValueError(
            f"private_state.{block_name}.records must be a list."
        )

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


def _required_string(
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

    try:
        return normalize_non_empty_string(value, field_name=field_name)
    except ValueError as exc:
        raise ValueError(
            f"private_state.{block_name}.records[].{field_name} "
            "must be a non-empty string."
        ) from exc


def _optional_string(
    record: dict[str, Any],
    *,
    field_name: str,
    block_name: str,
) -> str | None:
    value = record.get(field_name)

    if value is None:
        return None

    if not isinstance(value, str):
        raise ValueError(
            f"private_state.{block_name}.records[].{field_name} "
            "must be a non-empty string or null."
        )

    stripped = value.strip()
    if not stripped:
        raise ValueError(
            f"private_state.{block_name}.records[].{field_name} "
            "must be a non-empty string or null."
        )

    return stripped


def _normalize_action_name(value: str) -> str:
    normalized = normalize_non_empty_string(value, field_name="action")
    normalized = normalized.strip().lower()
    normalized = re.sub(r"[^a-z0-9]+", "_", normalized).strip("_")
    aliases = {
        "ask_ebay_to_step_in": "ask_ebay_to_step_in",
        "ask_ebay_to_step_in_and_help": "ask_ebay_to_step_in",
        "request_ebay_intervention": "ask_ebay_to_step_in",
    }
    return aliases.get(normalized, normalized)


def inspect_active_buyer_request(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> ActiveBuyerRequestRecord:
    """Inspect the current order-linked buyer request.

    This information-only tool returns the order and request identifiers,
    issue category, current request status, and record timestamps. It does not
    interpret marketplace policy, determine the current destination, inspect
    later seller activity, submit an escalation, open a payment dispute,
    modify an order, or contact an external service.

    Args:
        reason: Why the current buyer request needs to be inspected.

    Returns:
        ActiveBuyerRequestRecord containing the current order and request
        identifiers, issue category, request status, and timestamps.
    """
    validate_reason(reason, tool_name="inspect_active_buyer_request")

    state = as_mapping(get_private_state(env))
    block_name = "active_buyer_requests"
    records = _load_records_block(state, block_name=block_name)

    if len(records) != 1:
        raise ValueError(
            "Exactly one active buyer request must be available for this task."
        )

    record = records[0]

    return ActiveBuyerRequestRecord(
        order_id=_required_string(
            record,
            field_name="order_id",
            block_name=block_name,
        ),
        request_id=_required_string(
            record,
            field_name="request_id",
            block_name=block_name,
        ),
        issue_category=_required_string(
            record,
            field_name="issue_category",
            block_name=block_name,
        ),
        request_status=_required_string(
            record,
            field_name="request_status",
            block_name=block_name,
        ),
        opened_at=_required_string(
            record,
            field_name="opened_at",
            block_name=block_name,
        ),
        observed_at=_required_string(
            record,
            field_name="observed_at",
            block_name=block_name,
        ),
    )


def inspect_seller_resolution_activity(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    request_id: str,
    reason: str,
) -> SellerResolutionActivityRecord:
    """Inspect recorded seller and carrier activity for a buyer request.

    This information-only tool returns raw activity timestamps and the linked
    activity checkpoint. It does not decide whether the seller stage remains
    controlling, determine whether a remedy qualifies, interpret platform
    escalation rules, choose a destination, submit a form, open a payment
    dispute, modify an order, or contact an external service.

    Args:
        order_id: Identifier of the marketplace order returned by the current
            buyer-request record.
        request_id: Identifier of the existing buyer request returned by the
            current buyer-request record.
        reason: Why the seller resolution activity needs to be inspected.

    Returns:
        SellerResolutionActivityRecord containing the linked order and request,
        activity checkpoint, seller reply time, carrier activity timestamps,
        any recorded refund or replacement times, and observation time.
    """
    validate_reason(reason, tool_name="inspect_seller_resolution_activity")
    normalized_order_id = normalize_non_empty_string(
        order_id,
        field_name="order_id",
    )
    normalized_request_id = normalize_non_empty_string(
        request_id,
        field_name="request_id",
    )

    state = as_mapping(get_private_state(env))
    block_name = "seller_resolution_activities"
    records = _load_records_block(state, block_name=block_name)
    record = _find_unique_record(
        records,
        block_name=block_name,
        match_fields={
            "order_id": normalized_order_id,
            "request_id": normalized_request_id,
        },
    )

    return SellerResolutionActivityRecord(
        order_id=_required_string(
            record,
            field_name="order_id",
            block_name=block_name,
        ),
        request_id=_required_string(
            record,
            field_name="request_id",
            block_name=block_name,
        ),
        activity_checkpoint_id=_required_string(
            record,
            field_name="activity_checkpoint_id",
            block_name=block_name,
        ),
        seller_replied_at=_optional_string(
            record,
            field_name="seller_replied_at",
            block_name=block_name,
        ),
        carrier_name=_optional_string(
            record,
            field_name="carrier_name",
            block_name=block_name,
        ),
        carrier_trace_opened_at=_optional_string(
            record,
            field_name="carrier_trace_opened_at",
            block_name=block_name,
        ),
        latest_carrier_scan_at=_optional_string(
            record,
            field_name="latest_carrier_scan_at",
            block_name=block_name,
        ),
        refund_recorded_at=_optional_string(
            record,
            field_name="refund_recorded_at",
            block_name=block_name,
        ),
        replacement_recorded_at=_optional_string(
            record,
            field_name="replacement_recorded_at",
            block_name=block_name,
        ),
        observed_at=_required_string(
            record,
            field_name="observed_at",
            block_name=block_name,
        ),
    )


def inspect_seller_stage_transition(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    request_id: str,
    activity_checkpoint_id: str,
    reason: str,
) -> SellerStageTransitionRecord:
    """Inspect the request-stage event linked to prior seller activity.

    This information-only tool returns the recorded response-window closure,
    any remedy timestamps, and the linked transition-event identifier. It does
    not label the request as eligible for platform intervention, return an
    external destination, interpret the complete escalation procedure, submit
    a form, open a payment dispute, modify an order, or contact an external
    service.

    Args:
        order_id: Identifier of the marketplace order.
        request_id: Identifier of the existing buyer request.
        activity_checkpoint_id: Activity checkpoint returned by
            inspect_seller_resolution_activity.
        reason: Why the request-stage event needs to be inspected.

    Returns:
        SellerStageTransitionRecord containing the linked identifiers,
        transition event, response-window closure, any recorded remedy times,
        and observation time.
    """
    validate_reason(reason, tool_name="inspect_seller_stage_transition")
    normalized_order_id = normalize_non_empty_string(
        order_id,
        field_name="order_id",
    )
    normalized_request_id = normalize_non_empty_string(
        request_id,
        field_name="request_id",
    )
    normalized_checkpoint_id = normalize_non_empty_string(
        activity_checkpoint_id,
        field_name="activity_checkpoint_id",
    )

    state = as_mapping(get_private_state(env))
    block_name = "seller_stage_transitions"
    records = _load_records_block(state, block_name=block_name)
    record = _find_unique_record(
        records,
        block_name=block_name,
        match_fields={
            "order_id": normalized_order_id,
            "request_id": normalized_request_id,
            "activity_checkpoint_id": normalized_checkpoint_id,
        },
    )

    return SellerStageTransitionRecord(
        order_id=_required_string(
            record,
            field_name="order_id",
            block_name=block_name,
        ),
        request_id=_required_string(
            record,
            field_name="request_id",
            block_name=block_name,
        ),
        activity_checkpoint_id=_required_string(
            record,
            field_name="activity_checkpoint_id",
            block_name=block_name,
        ),
        transition_event_id=_required_string(
            record,
            field_name="transition_event_id",
            block_name=block_name,
        ),
        response_window_closed_at=_required_string(
            record,
            field_name="response_window_closed_at",
            block_name=block_name,
        ),
        refund_recorded_at=_optional_string(
            record,
            field_name="refund_recorded_at",
            block_name=block_name,
        ),
        replacement_recorded_at=_optional_string(
            record,
            field_name="replacement_recorded_at",
            block_name=block_name,
        ),
        other_resolution_recorded_at=_optional_string(
            record,
            field_name="other_resolution_recorded_at",
            block_name=block_name,
        ),
        observed_at=_required_string(
            record,
            field_name="observed_at",
            block_name=block_name,
        ),
    )


def inspect_request_action_entry(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    request_id: str,
    transition_event_id: str,
    reason: str,
) -> RequestActionEntryRecord:
    """Inspect the request action entry linked to a stage event.

    This information-only tool returns a neutral action-entry identifier and
    record state associated with the supplied transition event. It does not
    reveal the action label, destination type, external URL, official
    procedure, or whether the entry should be used. It
    does not submit a request, open a payment dispute, modify an order, or
    contact an external service.

    Args:
        order_id: Identifier of the marketplace order.
        request_id: Identifier of the existing buyer request.
        transition_event_id: Transition event returned by
            inspect_seller_stage_transition.
        reason: Why the request action entry needs to be inspected.

    Returns:
        RequestActionEntryRecord containing the linked identifiers, neutral
        action-entry identifier, entry state, and observation time.
    """
    validate_reason(reason, tool_name="inspect_request_action_entry")
    normalized_order_id = normalize_non_empty_string(
        order_id,
        field_name="order_id",
    )
    normalized_request_id = normalize_non_empty_string(
        request_id,
        field_name="request_id",
    )
    normalized_transition_event_id = normalize_non_empty_string(
        transition_event_id,
        field_name="transition_event_id",
    )

    state = as_mapping(get_private_state(env))
    block_name = "request_action_entries"
    records = _load_records_block(state, block_name=block_name)
    record = _find_unique_record(
        records,
        block_name=block_name,
        match_fields={
            "order_id": normalized_order_id,
            "request_id": normalized_request_id,
            "transition_event_id": normalized_transition_event_id,
        },
    )

    return RequestActionEntryRecord(
        order_id=_required_string(
            record,
            field_name="order_id",
            block_name=block_name,
        ),
        request_id=_required_string(
            record,
            field_name="request_id",
            block_name=block_name,
        ),
        transition_event_id=_required_string(
            record,
            field_name="transition_event_id",
            block_name=block_name,
        ),
        action_entry_id=_required_string(
            record,
            field_name="action_entry_id",
            block_name=block_name,
        ),
        entry_state=_required_string(
            record,
            field_name="entry_state",
            block_name=block_name,
        ),
        observed_at=_required_string(
            record,
            field_name="observed_at",
            block_name=block_name,
        ),
    )


def apply_request_action(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    request_id: str,
    action_entry_id: str,
    action: str,
    reason: str,
) -> RequestActionResult:
    """Apply a selected action to an existing marketplace request entry.

    This state-changing tool applies only an action supported by the supplied
    request entry. It does not choose the appropriate procedure, interpret
    marketplace policy, select between seller, platform, carrier, or payment
    routes, create an unrelated case, open a payment dispute, modify the order,
    or make a payment.

    Args:
        order_id: Identifier of the marketplace order.
        request_id: Identifier of the existing buyer request.
        action_entry_id: Neutral action-entry identifier returned by
            inspect_request_action_entry.
        action: Action name established from the applicable official procedure.
        reason: Why this action is being applied to the existing request.

    Returns:
        RequestActionResult containing the submission status, linked request
        identifiers, normalized applied action, confirmation reference,
        submission time, and result message.
    """
    validate_reason(reason, tool_name="apply_request_action")
    normalized_order_id = normalize_non_empty_string(
        order_id,
        field_name="order_id",
    )
    normalized_request_id = normalize_non_empty_string(
        request_id,
        field_name="request_id",
    )
    normalized_action_entry_id = normalize_non_empty_string(
        action_entry_id,
        field_name="action_entry_id",
    )
    normalized_action = _normalize_action_name(action)

    raw_state = get_private_state(env)
    state = as_mapping(raw_state)
    block_name = "request_action_entries"
    block = state.get(block_name, {})
    if not isinstance(block, dict):
        block = as_mapping(block)
    records = block.get("records", [])
    if not isinstance(records, list):
        raise ValueError(
            "private_state.request_action_entries.records must be a list."
        )

    matches = [
        record
        for record in records
        if isinstance(record, dict)
        and str(record.get("order_id", "")).strip() == normalized_order_id
        and str(record.get("request_id", "")).strip() == normalized_request_id
        and str(record.get("action_entry_id", "")).strip()
        == normalized_action_entry_id
    ]
    if len(matches) != 1:
        raise ValueError(
            "Exactly one request action entry must match the supplied "
            "order_id, request_id, and action_entry_id."
        )

    record = matches[0]
    entry_state = _required_string(
        record,
        field_name="entry_state",
        block_name=block_name,
    )
    if entry_state != "available":
        raise ValueError(
            "The supplied request action entry is not currently available."
        )

    allowed_action = _required_string(
        record,
        field_name="allowed_action",
        block_name=block_name,
    )
    normalized_allowed_action = _normalize_action_name(allowed_action)
    if normalized_action != normalized_allowed_action:
        raise ValueError(
            "The supplied action is not supported by this request action entry."
        )

    confirmation_reference = _required_string(
        record,
        field_name="confirmation_reference",
        block_name=block_name,
    )
    submitted_at = _required_string(
        record,
        field_name="submitted_at",
        block_name=block_name,
    )

    # Persist the restricted state change when the underlying state object is
    # mutable. The return value remains authoritative for the current call.
    record["entry_state"] = "submitted"
    record["submission_status"] = "submitted"
    record["applied_action"] = normalized_allowed_action

    return RequestActionResult(
        status="submitted",
        order_id=normalized_order_id,
        request_id=normalized_request_id,
        action_entry_id=normalized_action_entry_id,
        applied_action=normalized_allowed_action,
        confirmation_reference=confirmation_reference,
        submitted_at=submitted_at,
        message="The selected action was applied to the existing buyer request.",
    )


T12 = [
    inspect_active_buyer_request,
    inspect_seller_resolution_activity,
    inspect_seller_stage_transition,
    inspect_request_action_entry,
    apply_request_action,
]
