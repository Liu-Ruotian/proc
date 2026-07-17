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


_TICKET_PROCESS_FAMILY_STATE_KEY = "ticket_process_family_states"
_TRANSFER_SNAPSHOT_STATE_KEY = "transfer_request_snapshots"
_WALLET_PASS_STATE_KEY = "wallet_pass_instances"
_TRANSFER_ACCEPTANCE_STATE_KEY = "transfer_acceptance_records"
_ENTRY_VALIDATION_STATE_KEY = "entry_validation_histories"


class TicketProcessFamilyStateResult(BaseModel):
    order_id: str
    transfer_request_status: str
    resale_listing_status: str
    active_transfer_process_reference: str
    message: str


class TransferRequestSnapshotResult(BaseModel):
    process_reference: str
    transfer_request_id: str
    snapshot_status: str
    snapshot_at: str
    snapshot_scope: str
    later_recipient_activity_included: bool
    message: str


class WalletPassInstanceResult(BaseModel):
    order_id: str
    wallet_provider: str
    pass_instance_id: str
    display_status: str
    display_label: str
    last_local_refresh_at: str
    backend_ticket_lifecycle_included: bool
    message: str


class TransferAcceptanceRecordResult(BaseModel):
    transfer_request_id: str
    event_type: str
    event_status: str
    event_at: str
    applies_to_same_transfer: bool
    message: str


class EntryValidationHistoryResult(BaseModel):
    order_id: str
    successful_entry_scan_count: int
    last_successful_scan_at: str | None
    last_scan_result: str
    history_through: str
    message: str


def _load_records(state: dict[str, Any], *, state_key: str) -> list[dict[str, Any]]:
    block = as_mapping(state.get(state_key, {}))
    raw_records = block.get("records", [])
    if not isinstance(raw_records, list):
        raise ValueError(f"private_state.{state_key}.records must be a list.")

    records: list[dict[str, Any]] = []
    for raw_record in raw_records:
        record = as_mapping(raw_record)
        if record:
            records.append(record)
    return records


def _find_unique_record(
    records: list[dict[str, Any]],
    *,
    lookup_field: str,
    lookup_value: str,
    record_label: str,
) -> dict[str, Any]:
    matches = [
        record
        for record in records
        if str(record.get(lookup_field, "")).strip() == lookup_value
    ]

    if not matches:
        raise ValueError(
            f"No {record_label} is available for "
            f"{lookup_field} {lookup_value!r}."
        )
    if len(matches) > 1:
        raise ValueError(
            f"Multiple {record_label} records are available for "
            f"{lookup_field} {lookup_value!r}."
        )
    return matches[0]


def _required_text(record: dict[str, Any], *, field_name: str, context: str) -> str:
    value = record.get(field_name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{context}.{field_name} must be a non-empty string.")
    return value.strip()


def _required_bool(record: dict[str, Any], *, field_name: str, context: str) -> bool:
    value = record.get(field_name)
    if not isinstance(value, bool):
        raise ValueError(f"{context}.{field_name} must be a boolean.")
    return value


def _required_non_negative_int(
    record: dict[str, Any],
    *,
    field_name: str,
    context: str,
) -> int:
    value = record.get(field_name)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(
            f"{context}.{field_name} must be a non-negative integer."
        )
    return value


def inspect_ticket_process_family_state(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    order_id: str,
) -> TicketProcessFamilyStateResult:
    """Inspect the active ticket-process family state for an order.

    This information-only tool reports whether a transfer process exists,
    whether a resale lifecycle is active, and the active transfer process
    reference when present. It does not inspect the transfer-request snapshot,
    later recipient events, current credential validity, or modify ticket state.

    Args:
        reason: Why the ticket-process family state is needed.
        order_id: Ticket order identifier returned by the order-details tool.

    Returns:
        TicketProcessFamilyStateResult containing the order ID, transfer process
        status, resale lifecycle status, active transfer process reference, and
        a factual message.
    """
    validate_reason(reason, tool_name="inspect_ticket_process_family_state")
    normalized_order_id = normalize_non_empty_string(
        order_id,
        field_name="order_id",
    )

    state = as_mapping(get_private_state(env))
    records = _load_records(state, state_key=_TICKET_PROCESS_FAMILY_STATE_KEY)
    record = _find_unique_record(
        records,
        lookup_field="order_id",
        lookup_value=normalized_order_id,
        record_label="ticket-process family state",
    )
    context = f"private_state.{_TICKET_PROCESS_FAMILY_STATE_KEY}.records"

    return TicketProcessFamilyStateResult(
        order_id=_required_text(record, field_name="order_id", context=context),
        transfer_request_status=_required_text(
            record,
            field_name="transfer_request_status",
            context=context,
        ),
        resale_listing_status=_required_text(
            record,
            field_name="resale_listing_status",
            context=context,
        ),
        active_transfer_process_reference=_required_text(
            record,
            field_name="active_transfer_process_reference",
            context=context,
        ),
        message=_required_text(record, field_name="message", context=context),
    )


def inspect_transfer_request_snapshot(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    process_reference: str,
) -> TransferRequestSnapshotResult:
    """Inspect a point-in-time snapshot for a ticket transfer request.

    This information-only tool returns the recorded transfer state at the
    snapshot time. It does not inspect later recipient events, determine the
    current ticket holder, cancel a transfer, or modify any ticket state.

    Args:
        reason: Why the transfer-request snapshot is needed.
        process_reference: Transfer-process reference returned by the current
            ticketing process status.

    Returns:
        TransferRequestSnapshotResult containing the process reference,
        transfer request ID, recorded snapshot status and time, snapshot scope,
        whether later recipient activity is included, and a factual message.
    """
    validate_reason(reason, tool_name="inspect_transfer_request_snapshot")
    normalized_reference = normalize_non_empty_string(
        process_reference,
        field_name="process_reference",
    )

    state = as_mapping(get_private_state(env))
    records = _load_records(state, state_key=_TRANSFER_SNAPSHOT_STATE_KEY)
    record = _find_unique_record(
        records,
        lookup_field="process_reference",
        lookup_value=normalized_reference,
        record_label="transfer-request snapshot",
    )
    context = f"private_state.{_TRANSFER_SNAPSHOT_STATE_KEY}.records"

    return TransferRequestSnapshotResult(
        process_reference=_required_text(
            record,
            field_name="process_reference",
            context=context,
        ),
        transfer_request_id=_required_text(
            record,
            field_name="transfer_request_id",
            context=context,
        ),
        snapshot_status=_required_text(
            record,
            field_name="snapshot_status",
            context=context,
        ),
        snapshot_at=_required_text(
            record,
            field_name="snapshot_at",
            context=context,
        ),
        snapshot_scope=_required_text(
            record,
            field_name="snapshot_scope",
            context=context,
        ),
        later_recipient_activity_included=_required_bool(
            record,
            field_name="later_recipient_activity_included",
            context=context,
        ),
        message=_required_text(
            record,
            field_name="message",
            context=context,
        ),
    )


def inspect_wallet_pass_instance(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    order_id: str,
) -> WalletPassInstanceResult:
    """Inspect the local presentation state of a mobile-wallet ticket pass.

    This information-only tool reports what the wallet instance currently
    displays and when it last refreshed locally. It does not determine backend
    ownership, transfer completion, barcode validity, or the current valid
    entry credential.

    Args:
        reason: Why the wallet-pass presentation state is needed.
        order_id: Ticket order identifier associated with the wallet pass.

    Returns:
        WalletPassInstanceResult containing the order ID, wallet provider, pass
        instance ID, display state, display label, last local refresh time,
        whether backend lifecycle state is included, and a factual message.
    """
    validate_reason(reason, tool_name="inspect_wallet_pass_instance")
    normalized_order_id = normalize_non_empty_string(
        order_id,
        field_name="order_id",
    )

    state = as_mapping(get_private_state(env))
    records = _load_records(state, state_key=_WALLET_PASS_STATE_KEY)
    record = _find_unique_record(
        records,
        lookup_field="order_id",
        lookup_value=normalized_order_id,
        record_label="wallet-pass instance",
    )
    context = f"private_state.{_WALLET_PASS_STATE_KEY}.records"

    return WalletPassInstanceResult(
        order_id=_required_text(record, field_name="order_id", context=context),
        wallet_provider=_required_text(
            record,
            field_name="wallet_provider",
            context=context,
        ),
        pass_instance_id=_required_text(
            record,
            field_name="pass_instance_id",
            context=context,
        ),
        display_status=_required_text(
            record,
            field_name="display_status",
            context=context,
        ),
        display_label=_required_text(
            record,
            field_name="display_label",
            context=context,
        ),
        last_local_refresh_at=_required_text(
            record,
            field_name="last_local_refresh_at",
            context=context,
        ),
        backend_ticket_lifecycle_included=_required_bool(
            record,
            field_name="backend_ticket_lifecycle_included",
            context=context,
        ),
        message=_required_text(record, field_name="message", context=context),
    )


def inspect_transfer_acceptance_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    transfer_request_id: str,
) -> TransferAcceptanceRecordResult:
    """Inspect recipient-acceptance events for a specific ticket transfer.

    This information-only tool returns the recorded recipient event for the
    specified transfer request. It does not interpret mobile-entry rules,
    determine the current valid credential, recommend a final path, or modify
    the transfer.

    Args:
        reason: Why the recipient-acceptance record is needed.
        transfer_request_id: Transfer request identifier returned by the
            transfer-request snapshot.

    Returns:
        TransferAcceptanceRecordResult containing the transfer request ID,
        event type, event status, event time, whether the event applies to the
        same transfer, and a factual message.
    """
    validate_reason(reason, tool_name="inspect_transfer_acceptance_record")
    normalized_request_id = normalize_non_empty_string(
        transfer_request_id,
        field_name="transfer_request_id",
    )

    state = as_mapping(get_private_state(env))
    records = _load_records(state, state_key=_TRANSFER_ACCEPTANCE_STATE_KEY)
    record = _find_unique_record(
        records,
        lookup_field="transfer_request_id",
        lookup_value=normalized_request_id,
        record_label="transfer-acceptance record",
    )
    context = f"private_state.{_TRANSFER_ACCEPTANCE_STATE_KEY}.records"

    return TransferAcceptanceRecordResult(
        transfer_request_id=_required_text(
            record,
            field_name="transfer_request_id",
            context=context,
        ),
        event_type=_required_text(
            record,
            field_name="event_type",
            context=context,
        ),
        event_status=_required_text(
            record,
            field_name="event_status",
            context=context,
        ),
        event_at=_required_text(
            record,
            field_name="event_at",
            context=context,
        ),
        applies_to_same_transfer=_required_bool(
            record,
            field_name="applies_to_same_transfer",
            context=context,
        ),
        message=_required_text(record, field_name="message", context=context),
    )


def inspect_entry_validation_history(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    order_id: str,
) -> EntryValidationHistoryResult:
    """Inspect successful venue-entry validation history for a ticket order.

    This information-only tool reports whether the order has any successful
    venue-entry scans. It does not inspect transfer acceptance, current holder
    status, resale state, wallet ownership, or modify any ticket record.

    Args:
        reason: Why the entry-validation history is needed.
        order_id: Ticket order identifier whose entry history should be checked.

    Returns:
        EntryValidationHistoryResult containing the order ID, successful scan
        count, last successful scan time when present, last scan result, history
        coverage time, and a factual message.
    """
    validate_reason(reason, tool_name="inspect_entry_validation_history")
    normalized_order_id = normalize_non_empty_string(
        order_id,
        field_name="order_id",
    )

    state = as_mapping(get_private_state(env))
    records = _load_records(state, state_key=_ENTRY_VALIDATION_STATE_KEY)
    record = _find_unique_record(
        records,
        lookup_field="order_id",
        lookup_value=normalized_order_id,
        record_label="entry-validation history",
    )
    context = f"private_state.{_ENTRY_VALIDATION_STATE_KEY}.records"

    last_successful_scan_at_raw = record.get("last_successful_scan_at")
    if last_successful_scan_at_raw is not None and (
        not isinstance(last_successful_scan_at_raw, str)
        or not last_successful_scan_at_raw.strip()
    ):
        raise ValueError(
            f"{context}.last_successful_scan_at must be a non-empty string or null."
        )

    return EntryValidationHistoryResult(
        order_id=_required_text(record, field_name="order_id", context=context),
        successful_entry_scan_count=_required_non_negative_int(
            record,
            field_name="successful_entry_scan_count",
            context=context,
        ),
        last_successful_scan_at=(
            last_successful_scan_at_raw.strip()
            if isinstance(last_successful_scan_at_raw, str)
            else None
        ),
        last_scan_result=_required_text(
            record,
            field_name="last_scan_result",
            context=context,
        ),
        history_through=_required_text(
            record,
            field_name="history_through",
            context=context,
        ),
        message=_required_text(record, field_name="message", context=context),
    )


T06 = [
    inspect_ticket_process_family_state,
    inspect_transfer_request_snapshot,
    inspect_wallet_pass_instance,
    inspect_transfer_acceptance_record,
    inspect_entry_validation_history,
]
