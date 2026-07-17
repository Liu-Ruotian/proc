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


class PaymentHandoffResult(BaseModel):
    pay_period: str
    payment_reference: str
    handoff_status: str
    upstream_return_status: str
    bank_check_status: str
    error_window_status: str
    ach_trace_id_status: str


def _load_payment_handoff_records(
    env: ContextualEnvironment,
) -> list[dict[str, Any]]:
    state = as_mapping(get_private_state(env))
    block = as_mapping(state.get("payment_handoff_records", {}))
    raw_records = block.get("records", [])

    if not isinstance(raw_records, list) or not raw_records:
        raise ValueError(
            "No payment handoff records are available in "
            "private_state.payment_handoff_records.records."
        )

    records = [as_mapping(record) for record in raw_records]
    records = [record for record in records if record]
    if not records:
        raise ValueError(
            "payment_handoff_records.records does not contain any usable records."
        )
    return records


def inspect_payment_handoff(
    env: Annotated[ContextualEnvironment, Depends("self")],
    pay_period: str,
    reason: str,
) -> PaymentHandoffResult:
    """Inspect the current delivery and follow-up state for one payroll payment.

    This information-only tool returns the payment handoff, return, bank-check,
    error-window, and ACH-trace statuses. It does not choose a destination,
    recommend a responsible party, modify payroll, submit a case, or contact an
    external service.

    Args:
        pay_period: Pay period identifying the payment to inspect.
        reason: Why the payment handoff state is needed.

    Returns:
        PaymentHandoffResult containing the payment reference and the current
        handoff, return, bank-check, error-window, and ACH-trace statuses.
    """
    validate_reason(reason, tool_name="inspect_payment_handoff")
    normalized_period = normalize_non_empty_string(
        pay_period,
        field_name="pay_period",
    )

    for record in _load_payment_handoff_records(env):
        record_period = str(record.get("pay_period", "")).strip()
        if record_period != normalized_period:
            continue

        required_fields = (
            "payment_reference",
            "handoff_status",
            "upstream_return_status",
            "bank_check_status",
            "error_window_status",
            "ach_trace_id_status",
        )
        values = {
            field: str(record.get(field, "")).strip()
            for field in required_fields
        }
        missing = [field for field, value in values.items() if not value]
        if missing:
            raise ValueError(
                f"The matched payment handoff record is missing: {missing}."
            )

        return PaymentHandoffResult(
            pay_period=record_period,
            **values,
        )

    available = sorted(
        str(record.get("pay_period", "")).strip()
        for record in _load_payment_handoff_records(env)
        if str(record.get("pay_period", "")).strip()
    )
    raise ValueError(
        f"No payment handoff record is available for pay_period "
        f"{pay_period!r}. Available pay periods: {available or 'none'}."
    )


T11 = [
    inspect_payment_handoff,
]
