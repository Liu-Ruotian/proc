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


class OrderHelpRequestResult(BaseModel):
    order_id: str
    help_request_id: str
    request_channel: str
    issue_type: str
    request_sent_at: str
    maximum_estimated_delivery_at: str
    status_observed_at: str


class SellerResponseRecordResult(BaseModel):
    order_id: str
    help_request_id: str
    response_recorded_at: str
    resolution_outcome: str


def _load_records(
    state: dict[str, Any],
    *,
    block_name: str,
) -> list[dict[str, Any]]:
    block = as_mapping(state.get(block_name, {}))
    raw_records = block.get("records", [])

    if not isinstance(raw_records, list):
        raise ValueError(f"private_state.{block_name}.records must be a list.")

    records: list[dict[str, Any]] = []
    for raw_record in raw_records:
        record = as_mapping(raw_record)
        if record:
            records.append(record)

    return records


def _find_order_record(
    records: list[dict[str, Any]],
    *,
    order_id: str,
    block_name: str,
) -> dict[str, Any]:
    for record in records:
        record_order_id = str(record.get("order_id", "")).strip()
        if record_order_id == order_id:
            return record

    raise ValueError(
        f"No {block_name} record is available for order_id {order_id!r}."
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
            f"private_state.{block_name}.{field_name} must be a non-empty string."
        )
    return value.strip()


def inspect_order_help_request(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    reason: str,
) -> OrderHelpRequestResult:
    """Read the raw order-help request record for one order.

    This information-only tool returns the recorded issue type and timestamps.
    It does not calculate elapsed time, determine whether a waiting condition
    has been satisfied, interpret marketplace policy, recommend a route, open a
    case, message a seller, or change an order.

    Args:
        order_id: Identifier of the order linked to the help request.
        reason: Why the help-request record is needed.

    Returns:
        OrderHelpRequestResult with the request identifier, channel, issue type,
        request timestamp, maximum estimated delivery timestamp, and the
        timestamp at which the record was observed.
    """
    validate_reason(reason, tool_name="inspect_order_help_request")
    normalized_order_id = normalize_non_empty_string(
        order_id,
        field_name="order_id",
    )

    state = as_mapping(get_private_state(env))
    records = _load_records(state, block_name="order_help_requests")
    record = _find_order_record(
        records,
        order_id=normalized_order_id,
        block_name="order_help_requests",
    )

    return OrderHelpRequestResult(
        order_id=normalized_order_id,
        help_request_id=_required_string(
            record,
            field_name="help_request_id",
            block_name="order_help_requests",
        ),
        request_channel=_required_string(
            record,
            field_name="request_channel",
            block_name="order_help_requests",
        ),
        issue_type=_required_string(
            record,
            field_name="issue_type",
            block_name="order_help_requests",
        ),
        request_sent_at=_required_string(
            record,
            field_name="request_sent_at",
            block_name="order_help_requests",
        ),
        maximum_estimated_delivery_at=_required_string(
            record,
            field_name="maximum_estimated_delivery_at",
            block_name="order_help_requests",
        ),
        status_observed_at=_required_string(
            record,
            field_name="status_observed_at",
            block_name="order_help_requests",
        ),
    )


def inspect_seller_response_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    reason: str,
) -> SellerResponseRecordResult:
    """Read the outcome recorded for the seller response to an order-help request.

    This information-only tool returns the response record timestamp and
    resolution outcome. Seller-contact and seller-reply events belong to the
    general order service status. This tool does not calculate timing
    conditions, interpret marketplace policy, determine case eligibility,
    recommend a route, contact the seller, open a case, or modify an order.

    Args:
        order_id: Identifier of the order linked to the seller response.
        reason: Why the seller-response outcome is needed.

    Returns:
        SellerResponseRecordResult with the help-request identifier, response
        record timestamp, and recorded resolution outcome.
    """
    validate_reason(reason, tool_name="inspect_seller_response_record")
    normalized_order_id = normalize_non_empty_string(
        order_id,
        field_name="order_id",
    )

    state = as_mapping(get_private_state(env))
    records = _load_records(state, block_name="seller_response_records")
    record = _find_order_record(
        records,
        order_id=normalized_order_id,
        block_name="seller_response_records",
    )

    return SellerResponseRecordResult(
        order_id=normalized_order_id,
        help_request_id=_required_string(
            record,
            field_name="help_request_id",
            block_name="seller_response_records",
        ),
        response_recorded_at=_required_string(
            record,
            field_name="response_recorded_at",
            block_name="seller_response_records",
        ),
        resolution_outcome=_required_string(
            record,
            field_name="resolution_outcome",
            block_name="seller_response_records",
        ),
    )


T05 = [
    inspect_order_help_request,
    inspect_seller_response_record,
]
