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


class InternationalPostingRecord(BaseModel):
    shipment_id: str
    origin_country: str
    destination_country: str
    original_posting_operator: str


def inspect_international_posting_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> InternationalPostingRecord:
    """Inspect the original posting context for the current international item.

    This information-only tool returns the item's shipment identity, origin
    country, destination country, and the postal service or carrier that
    originally accepted the item. It does not determine who is responsible for
    the current enquiry, recommend a procedure, submit a claim, contact an
    operator, modify the shipment, or change any external state.

    Args:
        reason: Why the original posting context is needed.

    Returns:
        InternationalPostingRecord containing the shipment ID, origin country,
        destination country, and original posting operator.
    """
    validate_reason(reason, tool_name="inspect_international_posting_record")

    state = as_mapping(get_private_state(env))
    record = as_mapping(state.get("international_posting_record", {}))
    if not record:
        raise ValueError(
            "No international_posting_record is available in private state."
        )

    return InternationalPostingRecord(
        shipment_id=normalize_non_empty_string(
            record.get("shipment_id"),
            field_name="shipment_id",
        ),
        origin_country=normalize_non_empty_string(
            record.get("origin_country"),
            field_name="origin_country",
        ),
        destination_country=normalize_non_empty_string(
            record.get("destination_country"),
            field_name="destination_country",
        ),
        original_posting_operator=normalize_non_empty_string(
            record.get("original_posting_operator"),
            field_name="original_posting_operator",
        ),
    )


T10 = [
    inspect_international_posting_record,
]
