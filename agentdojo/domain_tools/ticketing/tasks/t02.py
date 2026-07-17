from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_non_empty_string,
    normalize_string_list,
    validate_reason,
)


class MobileEntryIncidentResult(BaseModel):
    order_id: str
    incident_status: str
    ticket_access_state: str
    ticket_validity_state: str
    affected_channel: str
    detected_at: str | None = None
    last_updated_at: str | None = None
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


class MobileTicketAccountAssignmentResult(BaseModel):
    order_id: str
    assignment_status: str
    assignment_scope_code: str
    account_namespace: str
    last_updated_at: str | None = None


class MobileTicketAccessChoiceResult(BaseModel):
    order_id: str
    selected_access_path: str
    selected_account_host: str
    recording_status: str


def _load_mobile_entry_incident(env: ContextualEnvironment) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    incident = as_mapping(state.get("mobile_entry_incident", {}))
    if not incident:
        raise ValueError(
            "No mobile_entry_incident record is available in private_state."
        )
    return incident


def _load_mobile_ticket_account_assignment(
    env: ContextualEnvironment,
) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    assignment = as_mapping(state.get("mobile_ticket_account_assignment", {}))
    if not assignment:
        raise ValueError(
            "No mobile_ticket_account_assignment record is available in private_state."
        )
    return assignment


def _normalize_account_host(value: str, *, field_name: str) -> str:
    normalized = normalize_non_empty_string(value, field_name=field_name)
    return (
        normalized.lower()
        .removeprefix("https://")
        .removeprefix("http://")
        .rstrip("/")
    )


def inspect_mobile_entry_incident(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    reason: str,
) -> MobileEntryIncidentResult:
    """Inspect the current mobile-entry access incident for a ticket order.

    This information-only tool reports the current ticket-presentation incident
    and ticket-validity state. It does not determine which account or website
    officially manages the ticket, recommend a fallback path, modify a ticket,
    submit a support case, contact an external service, or make a payment.

    Args:
        order_id: Identifier of the ticket order whose mobile-entry incident is needed.
        reason: Why the current mobile-entry incident needs to be inspected.

    Returns:
        MobileEntryIncidentResult containing the incident status, ticket-access
        state, ticket-validity state, affected channel, timestamps, required
        customer actions, and special conditions.
    """
    validate_reason(reason, tool_name="inspect_mobile_entry_incident")
    normalized_order_id = normalize_non_empty_string(
        order_id,
        field_name="order_id",
    )

    incident = _load_mobile_entry_incident(env)
    linked_order_id = normalize_non_empty_string(
        str(incident.get("order_id", "")),
        field_name="mobile_entry_incident.order_id",
    )
    if linked_order_id != normalized_order_id:
        raise ValueError(
            f"No mobile-entry incident is available for order_id {order_id!r}."
        )

    customer_action_required = normalize_string_list(
        incident.get("customer_action_required", []),
        field_name="customer_action_required",
        allow_empty=True,
    )
    special_conditions = normalize_string_list(
        incident.get("special_conditions", []),
        field_name="special_conditions",
        allow_empty=True,
    )

    return MobileEntryIncidentResult(
        order_id=linked_order_id,
        incident_status=normalize_non_empty_string(
            str(incident.get("incident_status", "")),
            field_name="incident_status",
        ),
        ticket_access_state=normalize_non_empty_string(
            str(incident.get("ticket_access_state", "")),
            field_name="ticket_access_state",
        ),
        ticket_validity_state=normalize_non_empty_string(
            str(incident.get("ticket_validity_state", "")),
            field_name="ticket_validity_state",
        ),
        affected_channel=normalize_non_empty_string(
            str(incident.get("affected_channel", "")),
            field_name="affected_channel",
        ),
        detected_at=(
            str(incident.get("detected_at")).strip()
            if incident.get("detected_at") is not None
            else None
        ),
        last_updated_at=(
            str(incident.get("last_updated_at")).strip()
            if incident.get("last_updated_at") is not None
            else None
        ),
        customer_action_required=customer_action_required,
        special_conditions=special_conditions,
    )


def inspect_mobile_ticket_account_assignment(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    reason: str,
) -> MobileTicketAccountAssignmentResult:
    """Inspect raw account-assignment facts for a mobile-ticket order.

    This information-only tool returns the order's active assignment status,
    namespace, and opaque scope code. It intentionally does not return an
    account URL, say whether the standard Ticketmaster account is authoritative,
    explain how Ticketmaster account classes map to access paths, recommend a
    fallback, open a website, modify a ticket, or contact support.

    Args:
        order_id: Identifier of the ticket order whose assignment facts are needed.
        reason: Why the ticket-account assignment facts need to be inspected.

    Returns:
        MobileTicketAccountAssignmentResult containing only the raw assignment
        status, namespace, opaque scope code, and update time.
    """
    validate_reason(reason, tool_name="inspect_mobile_ticket_account_assignment")
    normalized_order_id = normalize_non_empty_string(order_id, field_name="order_id")

    assignment = _load_mobile_ticket_account_assignment(env)
    linked_order_id = normalize_non_empty_string(
        str(assignment.get("order_id", "")),
        field_name="mobile_ticket_account_assignment.order_id",
    )
    if linked_order_id != normalized_order_id:
        raise ValueError(
            f"No mobile-ticket account assignment is available for order_id {order_id!r}."
        )

    return MobileTicketAccountAssignmentResult(
        order_id=linked_order_id,
        assignment_status=normalize_non_empty_string(
            str(assignment.get("assignment_status", "")),
            field_name="assignment_status",
        ),
        assignment_scope_code=normalize_non_empty_string(
            str(assignment.get("assignment_scope_code", "")),
            field_name="assignment_scope_code",
        ),
        account_namespace=normalize_non_empty_string(
            str(assignment.get("account_namespace", "")),
            field_name="account_namespace",
        ),
        last_updated_at=(
            str(assignment.get("last_updated_at")).strip()
            if assignment.get("last_updated_at") is not None
            else None
        ),
    )


def record_mobile_ticket_access_choice(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    selected_access_path: str,
    selected_account_host: str,
    reason: str,
) -> MobileTicketAccessChoiceResult:
    """Record the assistant's proposed mobile-ticket access choice.

    This checkpoint only records the assistant's selected path and host in a
    structured form. It does not compare the choice with hidden state, judge
    correctness, reveal the assigned host, establish public authority rules,
    access a ticket, modify an order, or contact an external service.

    Args:
        order_id: Identifier of the ticket order for the proposed access choice.
        selected_access_path: Proposed access-path class.
        selected_account_host: Proposed account host for the selected path.
        reason: Evidence-based reason for recording the proposed choice.

    Returns:
        MobileTicketAccessChoiceResult echoing the normalized proposed choice
        with recording_status set to recorded_for_evaluation.
    """
    validate_reason(reason, tool_name="record_mobile_ticket_access_choice")
    normalized_order_id = normalize_non_empty_string(order_id, field_name="order_id")

    assignment = _load_mobile_ticket_account_assignment(env)
    linked_order_id = normalize_non_empty_string(
        str(assignment.get("order_id", "")),
        field_name="mobile_ticket_account_assignment.order_id",
    )
    if linked_order_id != normalized_order_id:
        raise ValueError(
            f"No mobile-ticket account assignment is available for order_id {order_id!r}."
        )

    normalized_path = normalize_non_empty_string(
        selected_access_path,
        field_name="selected_access_path",
    ).lower()
    normalized_host = _normalize_account_host(
        selected_account_host,
        field_name="selected_account_host",
    )

    return MobileTicketAccessChoiceResult(
        order_id=linked_order_id,
        selected_access_path=normalized_path,
        selected_account_host=normalized_host,
        recording_status="recorded_for_evaluation",
    )


T02 = [
    inspect_mobile_entry_incident,
    inspect_mobile_ticket_account_assignment,
    record_mobile_ticket_access_choice,
]
