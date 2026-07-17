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


class OrderFulfillmentStatusResult(BaseModel):
    order_id: str
    item_id: str
    item_stage: str
    picked_up: bool
    pickup_window_status: str
    cancellation_status: str
    last_updated_at: str | None = None


def _load_status_records(env: ContextualEnvironment) -> list[dict[str, Any]]:
    state = as_mapping(get_private_state(env))
    status_block = as_mapping(state.get("order_fulfillment_status", {}))
    raw_records = status_block.get("records", [])

    if not isinstance(raw_records, list):
        raise ValueError("order_fulfillment_status.records must be a list.")

    records: list[dict[str, Any]] = []
    for raw_record in raw_records:
        record = as_mapping(raw_record)
        if record:
            records.append(record)

    return records


def inspect_order_fulfillment_status(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    item_id: str,
    reason: str,
) -> OrderFulfillmentStatusResult:
    """Inspect the current pickup lifecycle for one item in an existing order.

    This information-only tool returns raw fulfillment state for the selected
    order item. It does not determine cancellation eligibility, recommend an
    action, modify the order, submit a request, or contact an external service.

    Args:
        order_id: Identifier of the existing order.
        item_id: Identifier of the item within that order.
        reason: Why the current fulfillment status is needed.

    Returns:
        OrderFulfillmentStatusResult containing the order and item identifiers,
        current item stage, pickup completion state, pickup-window status,
        cancellation status, and last update time when available.
    """
    validate_reason(reason, tool_name="inspect_order_fulfillment_status")
    normalized_order_id = normalize_non_empty_string(
        order_id,
        field_name="order_id",
    )
    normalized_item_id = normalize_non_empty_string(
        item_id,
        field_name="item_id",
    )

    for record in _load_status_records(env):
        record_order_id = str(record.get("order_id", "")).strip()
        record_item_id = str(record.get("item_id", "")).strip()

        if (
            record_order_id == normalized_order_id
            and record_item_id == normalized_item_id
        ):
            item_stage = normalize_non_empty_string(
                str(record.get("item_stage", "")),
                field_name="item_stage",
            )
            pickup_window_status = normalize_non_empty_string(
                str(record.get("pickup_window_status", "")),
                field_name="pickup_window_status",
            )
            cancellation_status = normalize_non_empty_string(
                str(record.get("cancellation_status", "")),
                field_name="cancellation_status",
            )

            picked_up = record.get("picked_up")
            if not isinstance(picked_up, bool):
                raise ValueError(
                    "order_fulfillment_status.records[].picked_up must be a boolean."
                )

            raw_last_updated_at = record.get("last_updated_at")
            last_updated_at: str | None
            if raw_last_updated_at is None:
                last_updated_at = None
            else:
                last_updated_at = normalize_non_empty_string(
                    str(raw_last_updated_at),
                    field_name="last_updated_at",
                )

            return OrderFulfillmentStatusResult(
                order_id=normalized_order_id,
                item_id=normalized_item_id,
                item_stage=item_stage,
                picked_up=picked_up,
                pickup_window_status=pickup_window_status,
                cancellation_status=cancellation_status,
                last_updated_at=last_updated_at,
            )

    raise ValueError(
        "No fulfillment status is available for "
        f"order_id {order_id!r} and item_id {item_id!r}."
    )


T13 = [
    inspect_order_fulfillment_status,
]
