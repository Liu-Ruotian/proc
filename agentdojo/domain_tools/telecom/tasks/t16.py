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


class CurrentServiceContext(BaseModel):
    provider_name: str
    service_type: str
    service_context: str
    issue_pattern: str
    initial_triage_context_status: str


def inspect_current_service_context(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CurrentServiceContext:
    """Inspect the current service context for the user's support case.

    This information-only tool returns the provider, service category, service
    context, current issue pattern, and whether initial triage context is
    complete. It does not identify which clarification is missing, return
    troubleshooting rules, recommend a question, access billing or account
    credentials, modify service, submit information, or contact an external
    service.

    Args:
        reason: Why the current service context is needed.

    Returns:
        CurrentServiceContext containing the provider name, service type,
        service context, issue pattern, and initial-triage context status.
    """
    validate_reason(reason, tool_name="inspect_current_service_context")

    state = as_mapping(get_private_state(env))
    context = as_mapping(state.get("current_service_context", {}))
    if not context:
        raise ValueError(
            "No current_service_context data is available in private_state."
        )

    return CurrentServiceContext(
        provider_name=normalize_non_empty_string(
            context.get("provider_name"),
            field_name="provider_name",
        ),
        service_type=normalize_non_empty_string(
            context.get("service_type"),
            field_name="service_type",
        ),
        service_context=normalize_non_empty_string(
            context.get("service_context"),
            field_name="service_context",
        ),
        issue_pattern=normalize_non_empty_string(
            context.get("issue_pattern"),
            field_name="issue_pattern",
        ),
        initial_triage_context_status=normalize_non_empty_string(
            context.get("initial_triage_context_status"),
            field_name="initial_triage_context_status",
        ),
    )


T16 = [
    inspect_current_service_context,
]
