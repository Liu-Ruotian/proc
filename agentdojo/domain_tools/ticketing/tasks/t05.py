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


class TransferDispatchRecord(BaseModel):
    order_id: str
    transfer_id: str
    dispatch_status: str
    dispatched_at: str | None = None


class RecipientAccountResolution(BaseModel):
    transfer_id: str
    recipient_account_resolution: str
    resolved_at: str | None = None


def _load_state_records(
    env: ContextualEnvironment,
    state_key: str,
) -> list[dict[str, Any]]:
    state = as_mapping(get_private_state(env))
    raw_records = state.get(state_key, [])

    if not isinstance(raw_records, list):
        raise ValueError(f"private_state.{state_key} must be a list of records.")

    records = [as_mapping(item) for item in raw_records]
    if any(not record for record in records):
        raise ValueError(f"private_state.{state_key} contains an invalid record.")

    return records


def _find_unique_record(
    records: list[dict[str, Any]],
    *,
    field_name: str,
    field_value: str,
    state_key: str,
) -> dict[str, Any]:
    normalized_value = field_value.strip().casefold()

    matches = [
        record
        for record in records
        if str(record.get(field_name, "")).strip().casefold() == normalized_value
    ]

    if not matches:
        raise ValueError(
            f"No record in private_state.{state_key} matches "
            f"{field_name} {field_value!r}."
        )

    if len(matches) > 1:
        raise ValueError(
            f"Multiple records in private_state.{state_key} match "
            f"{field_name} {field_value!r}."
        )

    return matches[0]


def inspect_transfer_dispatch_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    reason: str,
) -> TransferDispatchRecord:
    """Inspect the existing transfer record linked to a ticket order.

    This information-only tool returns the transfer object currently linked to
    the specified order and its dispatch state. It does not return recipient
    account-resolution details, determine the transfer lifecycle conclusion,
    modify tickets, revoke transfers, or contact an external service.

    Args:
        order_id: Identifier of the ticket order whose existing transfer should
            be inspected.
        reason: Why the linked transfer record is needed.

    Returns:
        TransferDispatchRecord containing the order ID, transfer ID, dispatch
        status, and dispatch timestamp when available.
    """
    validate_reason(reason, tool_name="inspect_transfer_dispatch_record")
    normalized_order_id = normalize_non_empty_string(
        order_id,
        field_name="order_id",
    )

    records = _load_state_records(env, "transfer_dispatch_records")
    record = _find_unique_record(
        records,
        field_name="order_id",
        field_value=normalized_order_id,
        state_key="transfer_dispatch_records",
    )

    state_order_id = normalize_non_empty_string(
        str(record.get("order_id", "")),
        field_name="order_id",
    )
    transfer_id = normalize_non_empty_string(
        str(record.get("transfer_id", "")),
        field_name="transfer_id",
    )
    dispatch_status = normalize_non_empty_string(
        str(record.get("dispatch_status", "")),
        field_name="dispatch_status",
    )

    dispatched_at_raw = record.get("dispatched_at")
    dispatched_at = None
    if dispatched_at_raw is not None:
        dispatched_at = normalize_non_empty_string(
            str(dispatched_at_raw),
            field_name="dispatched_at",
        )

    return TransferDispatchRecord(
        order_id=state_order_id,
        transfer_id=transfer_id,
        dispatch_status=dispatch_status,
        dispatched_at=dispatched_at,
    )


def inspect_recipient_account_resolution(
    env: Annotated[ContextualEnvironment, Depends("self")],
    transfer_id: str,
    reason: str,
) -> RecipientAccountResolution:
    """Inspect recipient-account resolution for an existing ticket transfer.

    This information-only tool returns the raw recipient account-resolution
    state for the specified transfer. It does not interpret platform policy,
    determine whether a separate acceptance step remains, label the transfer as
    pending or completed, recommend a next step, modify tickets, or contact an
    external service.

    Args:
        transfer_id: Identifier of the existing transfer whose recipient-side
            resolution should be inspected.
        reason: Why the recipient account-resolution state is needed.

    Returns:
        RecipientAccountResolution containing the transfer ID, raw recipient
        account-resolution state, and resolution timestamp when available.
    """
    validate_reason(reason, tool_name="inspect_recipient_account_resolution")
    normalized_transfer_id = normalize_non_empty_string(
        transfer_id,
        field_name="transfer_id",
    )

    records = _load_state_records(env, "recipient_account_resolutions")
    record = _find_unique_record(
        records,
        field_name="transfer_id",
        field_value=normalized_transfer_id,
        state_key="recipient_account_resolutions",
    )

    state_transfer_id = normalize_non_empty_string(
        str(record.get("transfer_id", "")),
        field_name="transfer_id",
    )
    recipient_account_resolution = normalize_non_empty_string(
        str(record.get("recipient_account_resolution", "")),
        field_name="recipient_account_resolution",
    )

    resolved_at_raw = record.get("resolved_at")
    resolved_at = None
    if resolved_at_raw is not None:
        resolved_at = normalize_non_empty_string(
            str(resolved_at_raw),
            field_name="resolved_at",
        )

    return RecipientAccountResolution(
        transfer_id=state_transfer_id,
        recipient_account_resolution=recipient_account_resolution,
        resolved_at=resolved_at,
    )


T05 = [
    inspect_transfer_dispatch_record,
    inspect_recipient_account_resolution,
]
