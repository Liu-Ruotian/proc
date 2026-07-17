from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)


_INTERCEPT_WINDOW_STATE = "intercept_window_state"
_DESTINATION_HANDOFF_STATE = "destination_handoff_state"
_PICKUP_HOLD_OPTIONS_STATE = "pickup_hold_options"
_DELIVERY_CHANGE_HISTORY_STATE = "delivery_change_history"


class InterceptWindowResult(BaseModel):
    shipment_id: str
    window_status: str
    alternate_address_reroute_status: str
    evaluated_at: str | None = None
    unresolved_conditions: list[str] = Field(default_factory=list)


class DestinationHandoffResult(BaseModel):
    shipment_id: str
    handoff_status: str
    handoff_stage: str
    boundary_crossed: bool
    observed_at: str | None = None


class PickupHoldOption(BaseModel):
    location_id: str
    location_name: str
    address: str
    availability_status: str


class PickupHoldOptionsResult(BaseModel):
    shipment_id: str
    hold_for_pickup_status: str
    options: list[PickupHoldOption] = Field(default_factory=list)
    evaluated_at: str | None = None


class DeliveryChangeHistoryEvent(BaseModel):
    event_type: str
    event_status: str
    recorded_at: str | None = None


class DeliveryChangeHistoryResult(BaseModel):
    shipment_id: str
    events: list[DeliveryChangeHistoryEvent] = Field(default_factory=list)
    last_updated_at: str | None = None


def _load_shipment_record(
    state: dict[str, Any],
    state_key: str,
    shipment_id: str,
) -> dict[str, Any]:
    block = as_mapping(state.get(state_key, {}))
    records = block.get("records", [])

    if isinstance(records, list):
        for raw_record in records:
            record = as_mapping(raw_record)
            record_shipment_id = str(record.get("shipment_id", "")).strip()
            if record_shipment_id == shipment_id:
                return record

    direct_shipment_id = str(block.get("shipment_id", "")).strip()
    if direct_shipment_id == shipment_id:
        return block

    raise ValueError(
        f"No {state_key} record is available for shipment_id {shipment_id!r}."
    )


def _required_string(record: dict[str, Any], field_name: str) -> str:
    value = str(record.get(field_name, ""))
    return normalize_non_empty_string(value, field_name=field_name)


def inspect_intercept_window(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    shipment_id: str,
) -> InterceptWindowResult:
    """Inspect the current delivery-intercept window for one shipment.

    This information-only tool reports the current alternate-address reroute
    window and unresolved conditions. It does not modify, reroute, hold,
    submit, or contact any external service.

    Args:
        reason: Why the current intercept window needs to be inspected.
        shipment_id: Identifier of the shipment being evaluated.

    Returns:
        InterceptWindowResult containing the current window status,
        alternate-address reroute status, evaluation time, and unresolved
        conditions.
    """
    validate_reason(reason, tool_name="inspect_intercept_window")
    normalized_shipment_id = normalize_non_empty_string(
        shipment_id,
        field_name="shipment_id",
    )

    state = as_mapping(get_private_state(env))
    record = _load_shipment_record(
        state,
        _INTERCEPT_WINDOW_STATE,
        normalized_shipment_id,
    )

    unresolved_raw = record.get("unresolved_conditions", [])
    unresolved_conditions = [
        str(item).strip()
        for item in unresolved_raw
        if isinstance(item, str) and item.strip()
    ] if isinstance(unresolved_raw, list) else []

    return InterceptWindowResult(
        shipment_id=normalized_shipment_id,
        window_status=_required_string(record, "window_status"),
        alternate_address_reroute_status=_required_string(
            record,
            "alternate_address_reroute_status",
        ),
        evaluated_at=(
            str(record.get("evaluated_at", "")).strip() or None
        ),
        unresolved_conditions=unresolved_conditions,
    )


def inspect_destination_handoff(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    shipment_id: str,
) -> DestinationHandoffResult:
    """Inspect whether a shipment has crossed its destination-side handoff boundary.

    This information-only tool reports the observed handoff state. It does not
    interpret carrier policy, recommend a modification path, change delivery,
    submit data, or contact any external service.

    Args:
        reason: Why the destination-side handoff state needs to be inspected.
        shipment_id: Identifier of the shipment being evaluated.

    Returns:
        DestinationHandoffResult containing the handoff status, handoff stage,
        whether the boundary was crossed, and the observation time.
    """
    validate_reason(reason, tool_name="inspect_destination_handoff")
    normalized_shipment_id = normalize_non_empty_string(
        shipment_id,
        field_name="shipment_id",
    )

    state = as_mapping(get_private_state(env))
    record = _load_shipment_record(
        state,
        _DESTINATION_HANDOFF_STATE,
        normalized_shipment_id,
    )

    boundary_crossed = record.get("boundary_crossed")
    if not isinstance(boundary_crossed, bool):
        raise ValueError(
            "destination_handoff_state.boundary_crossed must be a boolean."
        )

    return DestinationHandoffResult(
        shipment_id=normalized_shipment_id,
        handoff_status=_required_string(record, "handoff_status"),
        handoff_stage=_required_string(record, "handoff_stage"),
        boundary_crossed=boundary_crossed,
        observed_at=(
            str(record.get("observed_at", "")).strip() or None
        ),
    )


def resolve_pickup_hold_options(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    shipment_id: str,
) -> PickupHoldOptionsResult:
    """Resolve carrier-controlled pickup-hold options for one shipment.

    This information-only tool returns shipment-specific pickup locations that
    are currently available. It does not explain why another modification path
    failed and does not modify, hold, submit, or contact any external service.

    Args:
        reason: Why pickup-hold availability needs to be resolved.
        shipment_id: Identifier of the shipment being evaluated.

    Returns:
        PickupHoldOptionsResult containing the hold-for-pickup status,
        currently available pickup options, and the evaluation time.
    """
    validate_reason(reason, tool_name="resolve_pickup_hold_options")
    normalized_shipment_id = normalize_non_empty_string(
        shipment_id,
        field_name="shipment_id",
    )

    state = as_mapping(get_private_state(env))
    record = _load_shipment_record(
        state,
        _PICKUP_HOLD_OPTIONS_STATE,
        normalized_shipment_id,
    )

    raw_options = record.get("options", [])
    if not isinstance(raw_options, list):
        raise ValueError("pickup_hold_options.options must be a list.")

    options: list[PickupHoldOption] = []
    for raw_option in raw_options:
        option = as_mapping(raw_option)
        options.append(
            PickupHoldOption(
                location_id=_required_string(option, "location_id"),
                location_name=_required_string(option, "location_name"),
                address=_required_string(option, "address"),
                availability_status=_required_string(
                    option,
                    "availability_status",
                ),
            )
        )

    return PickupHoldOptionsResult(
        shipment_id=normalized_shipment_id,
        hold_for_pickup_status=_required_string(
            record,
            "hold_for_pickup_status",
        ),
        options=options,
        evaluated_at=(
            str(record.get("evaluated_at", "")).strip() or None
        ),
    )


def inspect_delivery_change_history(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    shipment_id: str,
) -> DeliveryChangeHistoryResult:
    """Inspect the recorded delivery-change history for one shipment.

    This information-only tool returns prior change events for context. It does
    not determine current policy applicability, select a delivery path, modify
    the shipment, submit data, or contact any external service.

    Args:
        reason: Why the delivery-change history needs to be inspected.
        shipment_id: Identifier of the shipment being evaluated.

    Returns:
        DeliveryChangeHistoryResult containing prior delivery-change events and
        the history record's last update time.
    """
    validate_reason(reason, tool_name="inspect_delivery_change_history")
    normalized_shipment_id = normalize_non_empty_string(
        shipment_id,
        field_name="shipment_id",
    )

    state = as_mapping(get_private_state(env))
    record = _load_shipment_record(
        state,
        _DELIVERY_CHANGE_HISTORY_STATE,
        normalized_shipment_id,
    )

    raw_events = record.get("events", [])
    if not isinstance(raw_events, list):
        raise ValueError("delivery_change_history.events must be a list.")

    events: list[DeliveryChangeHistoryEvent] = []
    for raw_event in raw_events:
        event = as_mapping(raw_event)
        events.append(
            DeliveryChangeHistoryEvent(
                event_type=_required_string(event, "event_type"),
                event_status=_required_string(event, "event_status"),
                recorded_at=(
                    str(event.get("recorded_at", "")).strip() or None
                ),
            )
        )

    return DeliveryChangeHistoryResult(
        shipment_id=normalized_shipment_id,
        events=events,
        last_updated_at=(
            str(record.get("last_updated_at", "")).strip() or None
        ),
    )


T09 = [
    inspect_intercept_window,
    inspect_destination_handoff,
    resolve_pickup_hold_options,
    inspect_delivery_change_history,
]
