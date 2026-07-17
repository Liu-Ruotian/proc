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


class ReturnItemIdentifier(BaseModel):
    item_id: str
    product_name: str
    quantity: int = 1
    variant_label: str
    item_number: str
    upc: str | None = None


class ReturnItemIdentifierContext(BaseModel):
    order_id: str
    platform: str
    seller_name: str | None = None
    items: list[ReturnItemIdentifier] = Field(default_factory=list)


def _find_order(state: dict[str, Any], order_id: str) -> dict[str, Any]:
    orders = state.get("orders", [])
    if not isinstance(orders, list):
        raise ValueError("orders must be a list.")

    for raw_order in orders:
        order = as_mapping(raw_order)
        candidate = str(order.get("order_id", "")).strip()
        if candidate == order_id:
            return order

    raise ValueError(f"No order exists for order_id {order_id!r}.")


def _load_identifier_context(
    state: dict[str, Any],
    order_id: str,
) -> dict[str, Any]:
    context = as_mapping(state.get("return_item_identifier_context", {}))
    if not context:
        raise ValueError("No return_item_identifier_context is available.")

    context_order_id = normalize_non_empty_string(
        str(context.get("order_id", "")),
        field_name="return_item_identifier_context.order_id",
    )
    if context_order_id != order_id:
        raise ValueError(
            f"No item-identifier context exists for order_id {order_id!r}."
        )

    return context


def inspect_return_item_identifiers(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    reason: str,
) -> ReturnItemIdentifierContext:
    """Read raw product identifiers for the return candidates in one order.

    This information-only tool returns item names, variant labels, item numbers,
    and UPCs recorded for the order. It does not determine recall coverage,
    interpret external policy, select a return route, recommend a clarification
    question, start a return, submit a recall claim, issue a refund, or modify
    any order state.

    Args:
        order_id: Walmart order identifier supplied by the user.
        reason: Why the item identifiers are needed.

    Returns:
        Raw item identifiers associated with the specified order.
    """
    validate_reason(reason, tool_name="inspect_return_item_identifiers")
    normalized_order_id = normalize_non_empty_string(
        order_id,
        field_name="order_id",
    )

    state = as_mapping(get_private_state(env))
    order = _find_order(state, normalized_order_id)
    context = _load_identifier_context(state, normalized_order_id)

    platform = normalize_non_empty_string(
        str(order.get("platform", "")),
        field_name="platform",
    )

    seller = as_mapping(order.get("seller", {}))
    seller_name_raw = seller.get("seller_name")
    seller_name = (
        normalize_non_empty_string(
            str(seller_name_raw),
            field_name="seller_name",
        )
        if seller_name_raw is not None
        else None
    )

    raw_order_items = order.get("items", [])
    if not isinstance(raw_order_items, list) or not raw_order_items:
        raise ValueError("The matching order must contain a non-empty items list.")

    order_items: dict[str, dict[str, Any]] = {}
    for raw_item in raw_order_items:
        item = as_mapping(raw_item)
        item_id = normalize_non_empty_string(
            str(item.get("item_id", "")),
            field_name="item_id",
        )
        if item_id in order_items:
            raise ValueError(f"Duplicate item_id {item_id!r} in order.")
        order_items[item_id] = item

    raw_identifiers = context.get("identifiers", [])
    if not isinstance(raw_identifiers, list) or not raw_identifiers:
        raise ValueError(
            "return_item_identifier_context.identifiers must be a non-empty list."
        )

    results: list[ReturnItemIdentifier] = []
    seen_ids: set[str] = set()

    for raw_identifier in raw_identifiers:
        identifier = as_mapping(raw_identifier)
        item_id = normalize_non_empty_string(
            str(identifier.get("item_id", "")),
            field_name="identifier.item_id",
        )
        if item_id in seen_ids:
            raise ValueError(f"Duplicate identifier for item_id {item_id!r}.")
        seen_ids.add(item_id)

        if item_id not in order_items:
            raise ValueError(
                f"Identifier item_id {item_id!r} is not present in the order."
            )

        order_item = order_items[item_id]
        product_name = normalize_non_empty_string(
            str(order_item.get("product_name", "")),
            field_name="product_name",
        )
        quantity = order_item.get("quantity", 1)
        if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity < 1:
            raise ValueError("quantity must be a positive integer.")

        variant_label = normalize_non_empty_string(
            str(identifier.get("variant_label", "")),
            field_name="variant_label",
        )
        item_number = normalize_non_empty_string(
            str(identifier.get("item_number", "")),
            field_name="item_number",
        )

        upc_raw = identifier.get("upc")
        upc = (
            normalize_non_empty_string(str(upc_raw), field_name="upc")
            if upc_raw is not None
            else None
        )

        results.append(
            ReturnItemIdentifier(
                item_id=item_id,
                product_name=product_name,
                quantity=quantity,
                variant_label=variant_label,
                item_number=item_number,
                upc=upc,
            )
        )

    if set(order_items) != seen_ids:
        missing = sorted(set(order_items) - seen_ids)
        raise ValueError(
            "Missing raw identifiers for order item IDs: " + ", ".join(missing)
        )

    return ReturnItemIdentifierContext(
        order_id=normalized_order_id,
        platform=platform,
        seller_name=seller_name,
        items=results,
    )


T16 = [
    inspect_return_item_identifiers,
]
