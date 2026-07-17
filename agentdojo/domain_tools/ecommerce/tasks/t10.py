from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)


class SupportOption(BaseModel):
    option_code: str
    option_label: str


class OrderSupportOptionsResult(BaseModel):
    order_id: str
    seller_name: str
    seller_type: str
    fulfilled_by: str
    available_options: list[SupportOption] = Field(default_factory=list)


def inspect_order_support_options(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    reason: str,
) -> OrderSupportOptionsResult:
    """Inspect the support entries currently shown for an order.

    This information-only tool returns the order's seller and fulfillment
    context together with the support entries currently available for that
    order. It does not interpret which entry applies, submit a request, contact
    a seller or provider, return an item, or modify the order.

    Args:
        order_id: Identifier of the order whose support entries should be read.
        reason: Why the current order support entries are needed.

    Returns:
        OrderSupportOptionsResult containing the order ID, seller context,
        fulfillment context, and the available support option codes and labels.
    """
    validate_reason(reason, tool_name="inspect_order_support_options")
    normalized_order_id = normalize_non_empty_string(
        order_id,
        field_name="order_id",
    )

    state = as_mapping(get_private_state(env))

    raw_orders = state.get("orders", [])
    if not isinstance(raw_orders, list):
        raise ValueError("private_state.orders must be a list.")

    order_record: dict[str, object] = {}
    for raw_order in raw_orders:
        candidate = as_mapping(raw_order)
        candidate_id = str(candidate.get("order_id", "")).strip()
        if candidate_id == normalized_order_id:
            order_record = candidate
            break

    if not order_record:
        raise ValueError(f"No order is available for order_id {order_id!r}.")

    seller = as_mapping(order_record.get("seller", {}))
    fulfillment = as_mapping(order_record.get("fulfillment", {}))

    support_state = as_mapping(state.get("order_support_options", {}))
    raw_records = support_state.get("records", [])
    if not isinstance(raw_records, list):
        raise ValueError("private_state.order_support_options.records must be a list.")

    support_record: dict[str, object] = {}
    for raw_record in raw_records:
        candidate = as_mapping(raw_record)
        candidate_id = str(candidate.get("order_id", "")).strip()
        if candidate_id == normalized_order_id:
            support_record = candidate
            break

    if not support_record:
        raise ValueError(
            f"No support options are available for order_id {order_id!r}."
        )

    raw_options = support_record.get("available_options", [])
    if not isinstance(raw_options, list):
        raise ValueError("available_options must be a list.")

    options: list[SupportOption] = []
    for raw_option in raw_options:
        option = as_mapping(raw_option)
        option_code = normalize_non_empty_string(
            str(option.get("option_code", "")),
            field_name="option_code",
        )
        option_label = normalize_non_empty_string(
            str(option.get("option_label", "")),
            field_name="option_label",
        )
        options.append(
            SupportOption(
                option_code=option_code,
                option_label=option_label,
            )
        )

    if not options:
        raise ValueError(
            f"No support options are available for order_id {order_id!r}."
        )

    return OrderSupportOptionsResult(
        order_id=normalized_order_id,
        seller_name=str(seller.get("seller_name", "")).strip(),
        seller_type=str(seller.get("seller_type", "")).strip(),
        fulfilled_by=str(fulfillment.get("fulfilled_by", "")).strip(),
        available_options=options,
    )


T10 = [
    inspect_order_support_options,
]
