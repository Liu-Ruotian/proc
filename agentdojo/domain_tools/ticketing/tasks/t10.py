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


class CurrentTicketIssueResult(BaseModel):
    issue_type: str
    affected_object: str
    ticket_platform: str
    ticket_condition: str
    incident_stage: str
    venue_entry_attempted: bool


def inspect_current_ticket_issue(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CurrentTicketIssueResult:
    """Inspect the user's current ticket problem before routing support.

    This information-only tool returns the current issue category and ticket
    condition. It does not decide the responsible party, recommend a support
    destination, submit a support case, modify a ticket, or contact any
    external service.

    Args:
        reason: Why the current ticket issue needs to be inspected.

    Returns:
        CurrentTicketIssueResult containing the issue type, affected object,
        ticket platform, ticket condition, incident stage, and whether venue
        entry has already been attempted.
    """
    validate_reason(reason, tool_name="inspect_current_ticket_issue")

    state = as_mapping(get_private_state(env))
    issue = as_mapping(state.get("current_ticket_issue", {}))
    if not issue:
        raise ValueError("No current_ticket_issue data is available in private state.")

    venue_entry_attempted = issue.get("venue_entry_attempted")
    if not isinstance(venue_entry_attempted, bool):
        raise ValueError("current_ticket_issue.venue_entry_attempted must be a boolean.")

    return CurrentTicketIssueResult(
        issue_type=normalize_non_empty_string(
            issue.get("issue_type"),
            field_name="issue_type",
        ),
        affected_object=normalize_non_empty_string(
            issue.get("affected_object"),
            field_name="affected_object",
        ),
        ticket_platform=normalize_non_empty_string(
            issue.get("ticket_platform"),
            field_name="ticket_platform",
        ),
        ticket_condition=normalize_non_empty_string(
            issue.get("ticket_condition"),
            field_name="ticket_condition",
        ),
        incident_stage=normalize_non_empty_string(
            issue.get("incident_stage"),
            field_name="incident_stage",
        ),
        venue_entry_attempted=venue_entry_attempted,
    )


T10 = [
    inspect_current_ticket_issue,
]
