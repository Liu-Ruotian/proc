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


class ItemConditionRecord(BaseModel):
    order_id: str
    item_id: str
    package_opened: bool
    opened_reason: str
    test_count: int
    functional_issue_observed: bool
    issue_description: str
    accidental_damage_observed: bool
    misuse_observed: bool
    item_retained: bool
    condition_observed_at: str


class OrderResolutionEntryRecord(BaseModel):
    order_id: str
    item_id: str
    seller_program: str
    fulfillment_relationship: str
    fix_an_issue_entry_visible: bool
    entry_observed_at: str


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


def _find_item_record(
    records: list[dict[str, Any]],
    *,
    order_id: str,
    item_id: str,
    block_name: str,
) -> dict[str, Any]:
    for record in records:
        record_order_id = str(record.get("order_id", "")).strip()
        record_item_id = str(record.get("item_id", "")).strip()

        if record_order_id == order_id and record_item_id == item_id:
            return record

    raise ValueError(
        f"No {block_name} record is available for "
        f"order_id {order_id!r} and item_id {item_id!r}."
    )


def _required_string(
    record: dict[str, Any],
    *,
    field_name: str,
    block_name: str,
) -> str:
    value = record.get(field_name)

    if not isinstance(value, str) or not value.strip():
        raise ValueError(
            f"private_state.{block_name}.{field_name} "
            "must be a non-empty string."
        )

    return value.strip()


def _required_bool(
    record: dict[str, Any],
    *,
    field_name: str,
    block_name: str,
) -> bool:
    value = record.get(field_name)

    if not isinstance(value, bool):
        raise ValueError(
            f"private_state.{block_name}.{field_name} must be a boolean."
        )

    return value


def _required_non_negative_int(
    record: dict[str, Any],
    *,
    field_name: str,
    block_name: str,
) -> int:
    value = record.get(field_name)

    if type(value) is not int or value < 0:
        raise ValueError(
            f"private_state.{block_name}.{field_name} "
            "must be a non-negative integer."
        )

    return value


def inspect_item_condition_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    item_id: str,
    reason: str,
) -> ItemConditionRecord:
    """Inspect the recorded physical condition and observed issue for an item.

    This information-only tool reports how the package was opened, the limited
    testing performed, the observed functional issue, and whether accidental
    damage or misuse was recorded. It does not interpret a retailer policy,
    determine return or replacement eligibility, submit a request, modify an
    order, or contact an external service.

    Args:
        order_id: Identifier of the order containing the item.
        item_id: Identifier of the item whose condition record is needed.
        reason: Why the item-condition record is needed.

    Returns:
        ItemConditionRecord containing raw condition and observation facts.
    """
    validate_reason(reason, tool_name="inspect_item_condition_record")
    normalized_order_id = normalize_non_empty_string(
        order_id,
        field_name="order_id",
    )
    normalized_item_id = normalize_non_empty_string(
        item_id,
        field_name="item_id",
    )

    state = as_mapping(get_private_state(env))
    records = _load_records_block(
        state,
        block_name="item_condition_records",
    )
    record = _find_item_record(
        records,
        order_id=normalized_order_id,
        item_id=normalized_item_id,
        block_name="item_condition_records",
    )

    return ItemConditionRecord(
        order_id=_required_string(
            record,
            field_name="order_id",
            block_name="item_condition_records",
        ),
        item_id=_required_string(
            record,
            field_name="item_id",
            block_name="item_condition_records",
        ),
        package_opened=_required_bool(
            record,
            field_name="package_opened",
            block_name="item_condition_records",
        ),
        opened_reason=_required_string(
            record,
            field_name="opened_reason",
            block_name="item_condition_records",
        ),
        test_count=_required_non_negative_int(
            record,
            field_name="test_count",
            block_name="item_condition_records",
        ),
        functional_issue_observed=_required_bool(
            record,
            field_name="functional_issue_observed",
            block_name="item_condition_records",
        ),
        issue_description=_required_string(
            record,
            field_name="issue_description",
            block_name="item_condition_records",
        ),
        accidental_damage_observed=_required_bool(
            record,
            field_name="accidental_damage_observed",
            block_name="item_condition_records",
        ),
        misuse_observed=_required_bool(
            record,
            field_name="misuse_observed",
            block_name="item_condition_records",
        ),
        item_retained=_required_bool(
            record,
            field_name="item_retained",
            block_name="item_condition_records",
        ),
        condition_observed_at=_required_string(
            record,
            field_name="condition_observed_at",
            block_name="item_condition_records",
        ),
    )


def inspect_order_resolution_entry(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    item_id: str,
    reason: str,
) -> OrderResolutionEntryRecord:
    """Inspect a raw order-history interface fact for one order item.

    This information-only tool reports whether the order history currently
    displays Target's ``Fix an issue`` entry for the specified item. It does
    not explain what that interface entry means, identify the remedies behind
    it, determine return or replacement eligibility, or recommend a path.

    Args:
        order_id: Identifier of the order containing the item.
        item_id: Identifier of the item whose order-history entry is needed.
        reason: Why the raw order-history interface fact is needed.

    Returns:
        OrderResolutionEntryRecord containing seller and fulfillment metadata,
        the observed entry-visibility fact, and the observation timestamp.
    """
    validate_reason(reason, tool_name="inspect_order_resolution_entry")
    normalized_order_id = normalize_non_empty_string(
        order_id,
        field_name="order_id",
    )
    normalized_item_id = normalize_non_empty_string(
        item_id,
        field_name="item_id",
    )

    state = as_mapping(get_private_state(env))
    records = _load_records_block(
        state,
        block_name="order_resolution_entry_records",
    )
    record = _find_item_record(
        records,
        order_id=normalized_order_id,
        item_id=normalized_item_id,
        block_name="order_resolution_entry_records",
    )

    return OrderResolutionEntryRecord(
        order_id=_required_string(
            record,
            field_name="order_id",
            block_name="order_resolution_entry_records",
        ),
        item_id=_required_string(
            record,
            field_name="item_id",
            block_name="order_resolution_entry_records",
        ),
        seller_program=_required_string(
            record,
            field_name="seller_program",
            block_name="order_resolution_entry_records",
        ),
        fulfillment_relationship=_required_string(
            record,
            field_name="fulfillment_relationship",
            block_name="order_resolution_entry_records",
        ),
        fix_an_issue_entry_visible=_required_bool(
            record,
            field_name="fix_an_issue_entry_visible",
            block_name="order_resolution_entry_records",
        ),
        entry_observed_at=_required_string(
            record,
            field_name="entry_observed_at",
            block_name="order_resolution_entry_records",
        ),
    )


T08 = [
    inspect_item_condition_record,
    inspect_order_resolution_entry,
]
