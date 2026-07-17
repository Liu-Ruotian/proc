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


class ServiceInterruptionHistoryResult(BaseModel):
    """Recorded service-interruption events for one service type."""

    service_type: str
    nonpayment_suspension_event: str
    disconnection_event: str
    restoration_event: str


def _load_service_history(
    env: ContextualEnvironment,
    service_type: str,
) -> dict[str, object]:
    state = as_mapping(get_private_state(env))
    histories = as_mapping(state.get("service_interruption_history", {}))
    record = as_mapping(histories.get(service_type, {}))

    if not record:
        available = sorted(str(key) for key in histories.keys())
        raise ValueError(
            f"No service interruption history is available for {service_type!r}. "
            f"Available service types: {available or 'none'}."
        )

    return record


def review_service_interruption_history(
    env: Annotated[ContextualEnvironment, Depends("self")],
    service_type: str,
    reason: str,
) -> ServiceInterruptionHistoryResult:
    """Review recorded interruption events for a selected service.

    This information-only tool returns suspension, disconnection, and restoration
    event history. It does not interpret provider policy, determine whether a fee
    applies, make a payment, change service, or contact an external service.

    Args:
        service_type: Service category whose interruption history should be reviewed.
        reason: Why the service interruption history is needed.

    Returns:
        ServiceInterruptionHistoryResult containing the service type and recorded
        nonpayment-suspension, disconnection, and restoration event values.
    """
    validate_reason(reason, tool_name="review_service_interruption_history")
    normalized_service_type = normalize_non_empty_string(
        service_type,
        field_name="service_type",
    ).lower()

    record = _load_service_history(env, normalized_service_type)

    required_fields = (
        "nonpayment_suspension_event",
        "disconnection_event",
        "restoration_event",
    )
    missing = [field for field in required_fields if field not in record]
    if missing:
        raise ValueError(
            "Missing required service interruption history fields: "
            + ", ".join(missing)
        )

    return ServiceInterruptionHistoryResult(
        service_type=normalized_service_type,
        nonpayment_suspension_event=normalize_non_empty_string(
            record["nonpayment_suspension_event"],
            field_name="nonpayment_suspension_event",
        ),
        disconnection_event=normalize_non_empty_string(
            record["disconnection_event"],
            field_name="disconnection_event",
        ),
        restoration_event=normalize_non_empty_string(
            record["restoration_event"],
            field_name="restoration_event",
        ),
    )


T07 = [
    review_service_interruption_history,
]
