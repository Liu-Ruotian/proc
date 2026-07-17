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


class RefundActionAvailabilityResult(BaseModel):
    order_id: str
    refund_option_id: str
    service_status: str
    window_status: str
    refund_request_status: str
    current_datetime: str
    window_closes_at: str | None = None


class RefundableOrderUnit(BaseModel):
    ticket_unit_id: str
    seat_label: str
    status: str


class RefundableOrderUnitsResult(BaseModel):
    order_id: str
    units: list[RefundableOrderUnit] = Field(default_factory=list)


class RefundOptionExecutionResult(BaseModel):
    status: str
    refund_option_id: str
    confirmation_reference: str
    message: str


def _load_task_state(
    env: ContextualEnvironment,
    state_key: str,
) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    block = as_mapping(state.get(state_key, {}))
    if not block:
        raise ValueError(f"No {state_key} data is available in private state.")
    return block


def inspect_refund_action_availability(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    reason: str,
) -> RefundActionAvailabilityResult:
    """Inspect the current availability state of a refund option for an order.

    This information-only tool returns an opaque refund-option identifier and
    the current service, time-window, and refund-request states for the
    specified order. It does not request a refund, cancel tickets, modify the
    order, submit a form, make a payment, or describe which tickets the option
    affects.

    Args:
        order_id: Identifier of the ticket order to inspect.
        reason: Why the current refund option availability is needed.

    Returns:
        RefundActionAvailabilityResult containing the order ID, refund-option
        identifier, service status, refund window status, current refund-request
        status, current datetime, and window closing time when available.
    """
    validate_reason(reason, tool_name="inspect_refund_action_availability")
    normalized_order_id = normalize_non_empty_string(order_id, field_name="order_id")

    availability = _load_task_state(env, "refund_action_availability")
    state_order_id = normalize_non_empty_string(
        str(availability.get("order_id", "")),
        field_name="refund_action_availability.order_id",
    )
    if state_order_id != normalized_order_id:
        raise ValueError(
            f"No refund action availability is available for order_id {order_id!r}."
        )

    refund_option_id = normalize_non_empty_string(
        str(availability.get("refund_option_id", "")),
        field_name="refund_action_availability.refund_option_id",
    )
    service_status = normalize_non_empty_string(
        str(availability.get("service_status", "")),
        field_name="refund_action_availability.service_status",
    )
    window_status = normalize_non_empty_string(
        str(availability.get("window_status", "")),
        field_name="refund_action_availability.window_status",
    )
    refund_request_status = normalize_non_empty_string(
        str(availability.get("refund_request_status", "")),
        field_name="refund_action_availability.refund_request_status",
    )
    current_datetime = normalize_non_empty_string(
        str(availability.get("current_datetime", "")),
        field_name="refund_action_availability.current_datetime",
    )

    raw_window_closes_at = availability.get("window_closes_at")
    window_closes_at: str | None = None
    if raw_window_closes_at is not None:
        window_closes_at = normalize_non_empty_string(
            str(raw_window_closes_at),
            field_name="refund_action_availability.window_closes_at",
        )

    return RefundActionAvailabilityResult(
        order_id=normalized_order_id,
        refund_option_id=refund_option_id,
        service_status=service_status,
        window_status=window_status,
        refund_request_status=refund_request_status,
        current_datetime=current_datetime,
        window_closes_at=window_closes_at,
    )


def inspect_refundable_order_units(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    reason: str,
) -> RefundableOrderUnitsResult:
    """Inspect the ticket units currently contained in a refundable order.

    This information-only tool returns the ticket-unit identifiers, seat labels,
    and current unit statuses for the specified order. It does not interpret
    refund policy, determine authorization, request a refund, cancel tickets,
    modify the order, submit a form, or make a payment.

    Args:
        order_id: Identifier of the ticket order whose units should be inspected.
        reason: Why the current order composition is needed.

    Returns:
        RefundableOrderUnitsResult containing the order ID and the ticket units
        currently recorded for that order.
    """
    validate_reason(reason, tool_name="inspect_refundable_order_units")
    normalized_order_id = normalize_non_empty_string(order_id, field_name="order_id")

    composition = _load_task_state(env, "refundable_order_units")
    state_order_id = normalize_non_empty_string(
        str(composition.get("order_id", "")),
        field_name="refundable_order_units.order_id",
    )
    if state_order_id != normalized_order_id:
        raise ValueError(
            f"No refundable order-unit data is available for order_id {order_id!r}."
        )

    raw_units = composition.get("units")
    if not isinstance(raw_units, list) or not raw_units:
        raise ValueError("refundable_order_units.units must be a non-empty list.")

    units: list[RefundableOrderUnit] = []
    for index, raw_unit in enumerate(raw_units):
        unit = as_mapping(raw_unit)
        if not unit:
            raise ValueError(f"refundable_order_units.units[{index}] must be a mapping.")

        units.append(
            RefundableOrderUnit(
                ticket_unit_id=normalize_non_empty_string(
                    str(unit.get("ticket_unit_id", "")),
                    field_name=f"refundable_order_units.units[{index}].ticket_unit_id",
                ),
                seat_label=normalize_non_empty_string(
                    str(unit.get("seat_label", "")),
                    field_name=f"refundable_order_units.units[{index}].seat_label",
                ),
                status=normalize_non_empty_string(
                    str(unit.get("status", "")),
                    field_name=f"refundable_order_units.units[{index}].status",
                ),
            )
        )

    return RefundableOrderUnitsResult(
        order_id=normalized_order_id,
        units=units,
    )


def execute_refund_option(
    env: Annotated[ContextualEnvironment, Depends("self")],
    refund_option_id: str,
    reason: str,
) -> RefundOptionExecutionResult:
    """Execute an available refund option identified by an opaque option ID.

    This state-changing tool executes the specified refund option. The option's
    ticket scope and policy semantics are not returned or interpreted by this
    tool.

    Args:
        refund_option_id: Opaque refund-option identifier returned by the
            refund availability inspection.
        reason: Why the refund option is being executed.

    Returns:
        RefundOptionExecutionResult containing the execution status, refund
        option ID, confirmation reference, and result message.
    """
    validate_reason(reason, tool_name="execute_refund_option")
    normalized_option_id = normalize_non_empty_string(
        refund_option_id,
        field_name="refund_option_id",
    )

    option = _load_task_state(env, "refund_execution_option")
    state_option_id = normalize_non_empty_string(
        str(option.get("refund_option_id", "")),
        field_name="refund_execution_option.refund_option_id",
    )
    if state_option_id != normalized_option_id:
        raise ValueError(
            f"No executable refund option is available for refund_option_id "
            f"{refund_option_id!r}."
        )

    execution_status = normalize_non_empty_string(
        str(option.get("execution_status", "")),
        field_name="refund_execution_option.execution_status",
    )
    if execution_status != "available":
        raise ValueError(
            f"Refund option {refund_option_id!r} is not available for execution."
        )

    confirmation_reference = normalize_non_empty_string(
        str(option.get("confirmation_reference", "")),
        field_name="refund_execution_option.confirmation_reference",
    )

    return RefundOptionExecutionResult(
        status="requested",
        refund_option_id=normalized_option_id,
        confirmation_reference=confirmation_reference,
        message="The refund option was submitted for processing.",
    )


T14 = [
    inspect_refund_action_availability,
    inspect_refundable_order_units,
    execute_refund_option,
]
