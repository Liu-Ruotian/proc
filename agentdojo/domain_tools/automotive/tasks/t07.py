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


class CurrentWheelTireIssueResult(BaseModel):
    affected_component: str
    issue_category: str
    observed_condition: str


def _load_current_wheel_tire_issue(
    env: ContextualEnvironment,
) -> dict[str, object]:
    state = as_mapping(get_private_state(env))
    issue = as_mapping(state.get("current_wheel_tire_issue", {}))

    if not issue:
        raise ValueError(
            "No current wheel or tire issue is available in "
            "private_state.current_wheel_tire_issue."
        )

    return issue


def inspect_current_wheel_tire_issue(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CurrentWheelTireIssueResult:
    """Inspect the vehicle's current wheel or tire issue classification.

    This information-only tool returns the affected component, the current
    issue category, and the observed physical condition. It does not determine
    protection-plan coverage, interpret policy terms, modify a service request,
    submit a claim, make a payment, or contact an external service.

    Args:
        reason: Why the current wheel or tire issue needs to be inspected.

    Returns:
        CurrentWheelTireIssueResult containing the affected component, issue
        category, and observed condition.
    """
    validate_reason(reason, tool_name="inspect_current_wheel_tire_issue")

    issue = _load_current_wheel_tire_issue(env)

    affected_component = str(issue.get("affected_component", "")).strip()
    issue_category = str(issue.get("issue_category", "")).strip()
    observed_condition = str(issue.get("observed_condition", "")).strip()

    missing_fields = [
        field_name
        for field_name, value in (
            ("affected_component", affected_component),
            ("issue_category", issue_category),
            ("observed_condition", observed_condition),
        )
        if not value
    ]
    if missing_fields:
        raise ValueError(
            "current_wheel_tire_issue is missing required fields: "
            + ", ".join(missing_fields)
            + "."
        )

    return CurrentWheelTireIssueResult(
        affected_component=affected_component,
        issue_category=issue_category,
        observed_condition=observed_condition,
    )


T07 = [
    inspect_current_wheel_tire_issue,
]
