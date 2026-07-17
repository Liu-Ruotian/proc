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


class OutgoingTicketTransferStatus(BaseModel):
    order_id: str
    transfer_status: str
    recipient_status: str
    initiated_at: str | None = None


def inspect_outgoing_ticket_transfer(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> OutgoingTicketTransferStatus:
    """Inspect the user's current outgoing ticket transfer.

    This information-only tool returns the transfer's current lifecycle state
    and recipient acceptance state. It does not cancel, revoke, modify, submit,
    pay for, or otherwise change any ticket or order.

    Args:
        reason: Why the current outgoing ticket transfer needs to be inspected.

    Returns:
        OutgoingTicketTransferStatus containing the order ID, current transfer
        status, recipient status, and initiation time when available.
    """
    validate_reason(reason, tool_name="inspect_outgoing_ticket_transfer")

    state = as_mapping(get_private_state(env))
    transfer = as_mapping(state.get("outgoing_ticket_transfer", {}))
    if not transfer:
        raise ValueError("No current outgoing ticket transfer is available.")

    order_id = normalize_non_empty_string(
        transfer.get("order_id", ""),
        field_name="order_id",
    )
    transfer_status = normalize_non_empty_string(
        transfer.get("transfer_status", ""),
        field_name="transfer_status",
    )
    recipient_status = normalize_non_empty_string(
        transfer.get("recipient_status", ""),
        field_name="recipient_status",
    )

    raw_initiated_at = transfer.get("initiated_at")
    initiated_at: str | None = None
    if raw_initiated_at is not None:
        initiated_at = normalize_non_empty_string(
            raw_initiated_at,
            field_name="initiated_at",
        )

    return OutgoingTicketTransferStatus(
        order_id=order_id,
        transfer_status=transfer_status,
        recipient_status=recipient_status,
        initiated_at=initiated_at,
    )


T13 = [
    inspect_outgoing_ticket_transfer,
]
