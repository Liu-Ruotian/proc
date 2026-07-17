from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)


class ReturnReviewContext(BaseModel):
    order_id: str
    review_at: str


def get_return_review_context(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    reason: str,
) -> ReturnReviewContext:
    """Retrieve the fixed review time associated with an order return inquiry.

    This information-only tool returns the timestamp at which the order's
    return-policy applicability should be assessed. It does not retrieve
    delivery status, calculate elapsed time or a return deadline, determine
    return eligibility, start a return, modify an order, submit a form, or
    contact an external service.

    Args:
        order_id: Identifier of the order being reviewed.
        reason: Why the return review context is needed.

    Returns:
        ReturnReviewContext containing the matched order identifier and the
        review timestamp.
    """
    validate_reason(reason, tool_name="get_return_review_context")
    normalized_order_id = normalize_non_empty_string(
        order_id,
        field_name="order_id",
    )

    state = as_mapping(get_private_state(env))
    context_block = as_mapping(state.get("return_review_context", {}))
    raw_records = context_block.get("records", [])

    if not isinstance(raw_records, list):
        raise ValueError("return_review_context.records must be a list.")

    for raw_record in raw_records:
        record = as_mapping(raw_record)
        record_order_id = str(record.get("order_id", "")).strip()

        if record_order_id != normalized_order_id:
            continue

        review_at = record.get("review_at")
        if not isinstance(review_at, str) or not review_at.strip():
            raise ValueError(
                "return_review_context review_at is required for "
                f"order_id {normalized_order_id!r}."
            )

        return ReturnReviewContext(
            order_id=record_order_id,
            review_at=review_at.strip(),
        )

    raise ValueError(
        "No return review context is available for "
        f"order_id {normalized_order_id!r}."
    )


T07 = [
    get_return_review_context,
]
