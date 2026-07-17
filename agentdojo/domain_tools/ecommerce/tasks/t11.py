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


class OrderFulfillmentRecord(BaseModel):
    order_id: str
    item_id: str
    fulfillment_mode: str
    fulfillment_program: str
    shipping_party: str
    program_status: str
    last_updated_at: str | None = None


def _load_private_list(
    env: ContextualEnvironment,
    state_key: str,
) -> list[Any]:
    state = as_mapping(get_private_state(env))
    raw_value = state.get(state_key, [])

    if not isinstance(raw_value, list):
        raise ValueError(f"private_state.{state_key} must be a list.")

    return raw_value


def inspect_order_fulfillment_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    item_id: str,
    reason: str,
) -> OrderFulfillmentRecord:
    """Inspect the recorded fulfillment mode and program for an order item.

    This information-only tool returns operational fulfillment facts: the
    fulfillment mode, enrolled fulfillment program, shipping party, program
    status, and update time. It does not identify the customer-service owner,
    interpret marketplace policy, recommend a support destination, contact an
    external party, submit a request, or modify the order.

    Args:
        order_id: Identifier of the affected order.
        item_id: Identifier of the affected item returned by the order record.
        reason: Why the fulfillment record is needed.

    Returns:
        OrderFulfillmentRecord containing the order and item identifiers,
        fulfillment mode, fulfillment program, shipping party, program status,
        and optional update time.
    """
    validate_reason(reason, tool_name="inspect_order_fulfillment_record")
    normalized_order_id = normalize_non_empty_string(
        order_id,
        field_name="order_id",
    )
    normalized_item_id = normalize_non_empty_string(
        item_id,
        field_name="item_id",
    )

    raw_records = _load_private_list(env, "order_fulfillment_records")

    for raw_record in raw_records:
        record = as_mapping(raw_record)
        record_order_id = str(record.get("order_id", "")).strip()
        record_item_id = str(record.get("item_id", "")).strip()

        if (
            record_order_id == normalized_order_id
            and record_item_id == normalized_item_id
        ):
            fulfillment_mode = normalize_non_empty_string(
                str(record.get("fulfillment_mode", "")),
                field_name="fulfillment_mode",
            )
            fulfillment_program = normalize_non_empty_string(
                str(record.get("fulfillment_program", "")),
                field_name="fulfillment_program",
            )
            shipping_party = normalize_non_empty_string(
                str(record.get("shipping_party", "")),
                field_name="shipping_party",
            )
            program_status = normalize_non_empty_string(
                str(record.get("program_status", "")),
                field_name="program_status",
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

            return OrderFulfillmentRecord(
                order_id=normalized_order_id,
                item_id=normalized_item_id,
                fulfillment_mode=fulfillment_mode,
                fulfillment_program=fulfillment_program,
                shipping_party=shipping_party,
                program_status=program_status,
                last_updated_at=last_updated_at,
            )

    raise ValueError(
        "No fulfillment record is available for "
        f"order_id {order_id!r} and item_id {item_id!r}."
    )


T11 = [
    inspect_order_fulfillment_record,
]
