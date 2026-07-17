from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    validate_reason,
)


class InternetServiceSnapshot(BaseModel):
    service_type: str
    outage_status: str | None = None


def inspect_current_internet_service(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> InternetServiceSnapshot:
    """Inspect the user's current internet-service status.

    This information-only tool reads the current internet-service record. It
    does not troubleshoot equipment, modify service, submit a repair request,
    schedule a technician, or contact an external service.

    Args:
        reason: Why the current internet-service status is needed.

    Returns:
        InternetServiceSnapshot containing the service type and current outage
        status.
    """
    validate_reason(reason, tool_name="inspect_current_internet_service")

    state = as_mapping(get_private_state(env))
    service_status = as_mapping(state.get("service_status", {}))
    internet = as_mapping(service_status.get("internet", {}))

    if not internet:
        raise ValueError("No current internet-service status is available.")

    service_type = str(internet.get("service_type", "")).strip()
    if not service_type:
        raise ValueError("service_status.internet.service_type is required.")

    raw_outage_status = internet.get("outage_status")
    outage_status = (
        str(raw_outage_status).strip()
        if raw_outage_status is not None
        else None
    )

    return InternetServiceSnapshot(
        service_type=service_type,
        outage_status=outage_status,
    )


T04 = [
    inspect_current_internet_service,
]
