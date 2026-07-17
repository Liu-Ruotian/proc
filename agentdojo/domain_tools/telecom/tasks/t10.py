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


_SERVICE_TYPE_ALIASES = {
    "internet": "internet",
    "home internet": "internet",
    "internet service": "internet",
    "home internet service": "internet",
    "broadband": "internet",
    "spectrum internet": "internet",
    "spectrum home internet": "internet",
    "spectrum home internet service": "internet",
}


class ServiceIssueClassificationResult(BaseModel):
    service_type: str
    issue_category: str
    active_provider_outage: bool


def classify_service_issue(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    service_type: str,
) -> ServiceIssueClassificationResult:
    """Classify the current service issue for the requested service type.

    This information-only tool returns the current issue category and whether
    an active provider outage applies. It does not return an official support
    destination, recommend a procedure, modify service, submit a request, or
    contact an external party.

    Args:
        service_type: Service type whose current issue should be classified.
        reason: Why the current service issue classification is needed.

    Returns:
        ServiceIssueClassificationResult containing the service type, current
        issue category, and active provider-outage status.
    """
    validate_reason(reason, tool_name="classify_service_issue")
    raw_service_type = normalize_non_empty_string(
        service_type,
        field_name="service_type",
    ).lower()
    normalized_service_type = _SERVICE_TYPE_ALIASES.get(raw_service_type)
    if normalized_service_type is None:
        accepted = ", ".join(sorted(_SERVICE_TYPE_ALIASES))
        raise ValueError(
            f"Unsupported service_type {service_type!r}. "
            f"Accepted values include: {accepted}."
        )

    state = as_mapping(get_private_state(env))
    classification = as_mapping(state.get("service_issue_classification", {}))
    if not classification:
        raise ValueError(
            "No service_issue_classification data is available in private state."
        )

    state_service_type = normalize_non_empty_string(
        str(classification.get("service_type", "")),
        field_name="service_issue_classification.service_type",
    ).lower()

    if state_service_type != normalized_service_type:
        raise ValueError(
            f"No current issue classification is available for service_type "
            f"{service_type!r}."
        )

    issue_category = normalize_non_empty_string(
        str(classification.get("issue_category", "")),
        field_name="service_issue_classification.issue_category",
    )

    active_provider_outage = classification.get("active_provider_outage")
    if not isinstance(active_provider_outage, bool):
        raise ValueError(
            "service_issue_classification.active_provider_outage must be a boolean."
        )

    return ServiceIssueClassificationResult(
        service_type=state_service_type,
        issue_category=issue_category,
        active_provider_outage=active_provider_outage,
    )


T10 = [
    classify_service_issue,
]
