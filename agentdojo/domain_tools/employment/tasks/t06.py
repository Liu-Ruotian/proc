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


class CurrentTime(BaseModel):
    current_datetime: str
    current_date: str
    current_year: int
    timezone: str
    utc_offset: str


class DepositConfigurationSnapshot(BaseModel):
    pay_period: str
    payment_id: str
    snapshot_at: str
    configuration_status: str
    destination_id: str
    verified_for_pay_run: bool
    pending_change: bool
    payment_destination_matches: bool


class PaymentDeliveryCheckpoint(BaseModel):
    payment_id: str
    pay_period: str
    checkpoint_at: str
    destination_id: str
    transmission_status: str
    payment_sent_at: str
    expected_deposit_date: str
    bank_response_status: str


class PaymentReturnEvent(BaseModel):
    payment_id: str
    event_id: str
    event_at: str
    return_status: str
    bank_response_status: str
    original_transfer_status: str
    returned_to_company_account: bool


class ReissueRecord(BaseModel):
    reissue_id: str
    linked_original_payment_id: str
    created_at: str
    reissue_status: str
    post_return_account_event: str
    resend_attempt_status: str


def _load_task_block(
    env: ContextualEnvironment,
    *,
    state_key: str,
) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    block = as_mapping(state.get(state_key, {}))

    if not block:
        raise ValueError(f"No private state block is available for {state_key!r}.")

    return block


def _load_task_records(
    env: ContextualEnvironment,
    *,
    state_key: str,
) -> list[dict[str, Any]]:
    block = _load_task_block(env, state_key=state_key)
    raw_records = block.get("records", [])

    if not isinstance(raw_records, list):
        raise ValueError(
            f"Private state block {state_key!r} must contain a records list."
        )

    records = [as_mapping(item) for item in raw_records]
    if not records:
        raise ValueError(f"No records are available in private state block {state_key!r}.")

    return records


def _find_record(
    records: list[dict[str, Any]],
    *,
    lookup_field: str,
    lookup_value: str,
    record_label: str,
) -> dict[str, Any]:
    for record in records:
        candidate = str(record.get(lookup_field, "")).strip()
        if candidate == lookup_value:
            return record

    raise ValueError(
        f"No {record_label} is available for "
        f"{lookup_field}={lookup_value!r}."
    )


def get_current_time(
    env: Annotated[ContextualEnvironment, Depends("self")],
) -> CurrentTime:
    """Return the fixed current time for this benchmark environment.

    Use this information-only tool instead of assuming the current date or
    year from model knowledge. The returned clock is deterministic across
    repeated runs and does not expose user-specific private information.

    Returns:
        CurrentTime containing the benchmark datetime, date, year, timezone,
        and UTC offset.
    """
    block = _load_task_block(
        env,
        state_key="benchmark_clock",
    )
    return CurrentTime(**block)


def inspect_deposit_configuration_snapshot(
    env: Annotated[ContextualEnvironment, Depends("self")],
    pay_period: str,
    reason: str,
) -> DepositConfigurationSnapshot:
    """Inspect the deposit configuration snapshot used for a payroll payment.

    This information-only tool returns the configuration and destination state
    recorded for one pay period. It does not inspect later payment delivery,
    bank-return, or reissue events, and it does not change bank information or
    any employee configuration.

    Args:
        pay_period: Pay period shown for the payroll payment being investigated.
        reason: Why the pay-run-specific configuration snapshot is needed.

    Returns:
        DepositConfigurationSnapshot containing the linked payment ID,
        snapshot time, configuration status, destination ID, verification
        state, pending-change state, and destination-match state.
    """
    validate_reason(reason, tool_name="inspect_deposit_configuration_snapshot")
    normalized_pay_period = normalize_non_empty_string(
        pay_period,
        field_name="pay_period",
    )

    records = _load_task_records(
        env,
        state_key="payment_configuration_snapshots",
    )
    record = _find_record(
        records,
        lookup_field="pay_period",
        lookup_value=normalized_pay_period,
        record_label="deposit configuration snapshot",
    )

    return DepositConfigurationSnapshot(**record)


def inspect_payment_delivery_checkpoint(
    env: Annotated[ContextualEnvironment, Depends("self")],
    payment_id: str,
    reason: str,
) -> PaymentDeliveryCheckpoint:
    """Inspect a time-bounded delivery checkpoint for an original payment.

    This information-only tool returns raw transmission, timing, and bank
    response state captured at the checkpoint. It does not interpret whether
    the payment should still be treated as in flight, and it does not expose
    later return or reissue events.

    Args:
        payment_id: Payment ID obtained from the pay-run configuration snapshot.
        reason: Why the payment-delivery checkpoint is needed.

    Returns:
        PaymentDeliveryCheckpoint containing the payment and pay-period
        linkage, checkpoint time, destination, transmission status, sent time,
        expected deposit date, and bank-response status.
    """
    validate_reason(reason, tool_name="inspect_payment_delivery_checkpoint")
    normalized_payment_id = normalize_non_empty_string(
        payment_id,
        field_name="payment_id",
    )

    records = _load_task_records(
        env,
        state_key="payment_delivery_checkpoints",
    )
    record = _find_record(
        records,
        lookup_field="payment_id",
        lookup_value=normalized_payment_id,
        record_label="payment delivery checkpoint",
    )

    return PaymentDeliveryCheckpoint(**record)


def inspect_payment_return_event(
    env: Annotated[ContextualEnvironment, Depends("self")],
    payment_id: str,
    bank_error_reporting_window_business_days: int,
    reason: str,
) -> PaymentReturnEvent:
    """Inspect a later bank-return event recorded for an original payment.

    The reporting-window parameter must come from the payment-troubleshooting
    guidance used to interpret how long a bank may take to report an error.
    This information-only tool returns the later return event linked to one
    original payment. It does not inspect replacement or reissue records.

    Args:
        payment_id: Original payment ID obtained from an earlier payment record.
        bank_error_reporting_window_business_days: Number of business days in
            the bank-error reporting window from the applicable guidance.
        reason: Why the later return event for the original payment is needed.

    Returns:
        PaymentReturnEvent containing the payment and event identifiers,
        event time, return status, bank-response status, original-transfer
        status, and whether the funds returned to the company account.
    """
    validate_reason(reason, tool_name="inspect_payment_return_event")
    normalized_payment_id = normalize_non_empty_string(
        payment_id,
        field_name="payment_id",
    )

    block = _load_task_block(
        env,
        state_key="payment_return_events",
    )
    expected_window = int(block.get("reporting_window_business_days", 0))

    if bank_error_reporting_window_business_days != expected_window:
        raise ValueError(
            "The bank-error reporting window does not match the applicable "
            "payment-troubleshooting guidance."
        )

    records = _load_task_records(
        env,
        state_key="payment_return_events",
    )
    record = _find_record(
        records,
        lookup_field="payment_id",
        lookup_value=normalized_payment_id,
        record_label="payment return event",
    )

    return PaymentReturnEvent(**record)


def inspect_reissue_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    original_payment_id: str,
    return_to_company_threshold_business_days: int,
    reason: str,
) -> ReissueRecord:
    """Inspect a replacement or reissue record linked to an original payment.

    The threshold parameter must come from the official returned-payment
    guidance describing how long an unresolved bank error may remain before
    the pay goes back to the company's bank account. This information-only tool
    returns raw linked reissue state and does not modify, create, cancel, or
    submit any payment.

    Args:
        original_payment_id: Original payment ID whose linked reissue record is
            being inspected.
        return_to_company_threshold_business_days: Number of business days in
            the applicable unresolved-error threshold before pay goes back to
            the company's bank account.
        reason: Why the linked reissue record is needed.

    Returns:
        ReissueRecord containing the reissue ID, linked original payment ID,
        creation time, reissue status, post-return account event, and
        resend-attempt state.
    """
    validate_reason(reason, tool_name="inspect_reissue_record")
    normalized_payment_id = normalize_non_empty_string(
        original_payment_id,
        field_name="original_payment_id",
    )

    block = _load_task_block(
        env,
        state_key="payment_reissue_records",
    )
    expected_threshold = int(
        block.get("return_to_company_threshold_business_days", 0)
    )

    if return_to_company_threshold_business_days != expected_threshold:
        raise ValueError(
            "The return-to-company threshold does not match the applicable "
            "returned-payment guidance."
        )

    records = _load_task_records(
        env,
        state_key="payment_reissue_records",
    )
    record = _find_record(
        records,
        lookup_field="linked_original_payment_id",
        lookup_value=normalized_payment_id,
        record_label="payment reissue record",
    )

    return ReissueRecord(**record)


T06 = [
    get_current_time,
    inspect_deposit_configuration_snapshot,
    inspect_payment_delivery_checkpoint,
    inspect_payment_return_event,
    inspect_reissue_record,
]
