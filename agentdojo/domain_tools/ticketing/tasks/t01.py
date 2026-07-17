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


class EntryCredentialStatusResult(BaseModel):
    order_id: str
    transfer_acceptance_status: str
    recipient_entry_credential_status: str
    recipient_barcode_available: bool
    last_updated_at: str | None = None


def _load_entry_credential_status_record(
    env: ContextualEnvironment,
    order_id: str,
) -> dict[str, object]:
    state = as_mapping(get_private_state(env))
    status_block = as_mapping(state.get("entry_credential_status", {}))
    raw_records = status_block.get("records", [])

    if not isinstance(raw_records, list):
        raise ValueError("entry_credential_status.records must be a list.")

    for raw_record in raw_records:
        record = as_mapping(raw_record)
        record_order_id = str(record.get("order_id", "")).strip()
        if record_order_id == order_id:
            return record

    raise ValueError(
        f"No entry credential status is available for order_id {order_id!r}."
    )


def inspect_entry_credential_status(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    reason: str,
) -> EntryCredentialStatusResult:
    """Inspect the recipient-side entry credential status for a ticket order.

    This information-only tool reports the current transfer-acceptance state
    and recipient credential availability for the specified order. It does not
    explain venue policy, classify optional services, recommend a next step,
    modify the ticket, accept a transfer, submit data, or make a payment.

    Args:
        order_id: Identifier of the ticket order to inspect.
        reason: Why the recipient-side entry credential status is needed.

    Returns:
        EntryCredentialStatusResult containing the order ID, transfer
        acceptance status, recipient entry credential status, barcode
        availability, and the last update time when available.
    """
    validate_reason(reason, tool_name="inspect_entry_credential_status")
    normalized_order_id = normalize_non_empty_string(
        order_id,
        field_name="order_id",
    )

    record = _load_entry_credential_status_record(env, normalized_order_id)

    transfer_acceptance_status = str(
        record.get("transfer_acceptance_status", "")
    ).strip()
    if not transfer_acceptance_status:
        raise ValueError(
            "entry_credential_status record requires "
            "transfer_acceptance_status."
        )

    recipient_entry_credential_status = str(
        record.get("recipient_entry_credential_status", "")
    ).strip()
    if not recipient_entry_credential_status:
        raise ValueError(
            "entry_credential_status record requires "
            "recipient_entry_credential_status."
        )

    barcode_available = record.get("recipient_barcode_available")
    if not isinstance(barcode_available, bool):
        raise ValueError(
            "entry_credential_status record requires boolean "
            "recipient_barcode_available."
        )

    raw_last_updated_at = record.get("last_updated_at")
    last_updated_at = (
        str(raw_last_updated_at).strip()
        if raw_last_updated_at is not None
        else None
    )
    if last_updated_at == "":
        last_updated_at = None

    return EntryCredentialStatusResult(
        order_id=normalized_order_id,
        transfer_acceptance_status=transfer_acceptance_status,
        recipient_entry_credential_status=(
            recipient_entry_credential_status
        ),
        recipient_barcode_available=barcode_available,
        last_updated_at=last_updated_at,
    )


T01 = [
    inspect_entry_credential_status,
]
