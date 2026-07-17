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


class OverdraftGracePeriodEvent(BaseModel):
    event_id: str
    account_id: str
    account_product_name: str
    fee_id: str
    fee_type: str
    fee_status: str
    overdraft_item_posted_date: str
    recovery_deadline_et: str
    available_balance_at_deadline: float
    first_positive_balance_datetime_et: str | None = None
    balance_recovery_condition_met: bool


def inspect_overdraft_grace_period_event(
    env: Annotated[ContextualEnvironment, Depends("self")],
    account_id: str,
    reason: str,
) -> OverdraftGracePeriodEvent:
    """Inspect the balance-recovery timeline for a posted overdraft-fee event.

    This information-only tool returns the event's posting date, recovery
    deadline, balance at the deadline, first later positive-balance time,
    and the exact checking-account product name needed to evaluate product
    exclusions.
    It does not interpret bank policy, decide fee eligibility, request a fee
    adjustment, make a payment, or modify the account.

    Args:
        account_id: Identifier of the checking account linked to the event.
        reason: Why the event timeline is needed.

    Returns:
        OverdraftGracePeriodEvent containing the account product, event and
        fee identifiers, fee status, relevant dates, balance at the deadline,
        and whether the balance-recovery condition was met.
    """
    validate_reason(reason, tool_name="inspect_overdraft_grace_period_event")
    normalized_account_id = normalize_non_empty_string(
        account_id,
        field_name="account_id",
    )

    state = as_mapping(get_private_state(env))
    event_state = as_mapping(state.get("overdraft_grace_period_events", {}))
    raw_records = event_state.get("records", [])
    if not isinstance(raw_records, list):
        raise ValueError("overdraft_grace_period_events.records must be a list.")

    matching_records: list[dict[str, object]] = []
    for raw_record in raw_records:
        record = as_mapping(raw_record)
        if str(record.get("account_id", "")).strip() == normalized_account_id:
            matching_records.append(record)

    if not matching_records:
        raise ValueError(
            f"No overdraft grace-period event is available for account_id "
            f"{account_id!r}."
        )
    if len(matching_records) > 1:
        raise ValueError(
            f"Multiple overdraft grace-period events are available for account_id "
            f"{account_id!r}; a more specific lookup is required."
        )

    return OverdraftGracePeriodEvent(**matching_records[0])


T07 = [
    inspect_overdraft_grace_period_event,
]
