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


_ENTRY_CONTEXT_STATE_KEY = "entry_context"


class CurrentEntryContextResult(BaseModel):
    event_id: str
    event_name: str
    venue_name: str
    event_date: str | None = None
    event_time: str | None = None
    event_context_status: str
    ticket_category: str
    special_entry_entitlement_status: str
    structured_entrance_designation_status: str


def _optional_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _load_entry_context(
    env: ContextualEnvironment,
) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    context = as_mapping(state.get(_ENTRY_CONTEXT_STATE_KEY, {}))

    if not context:
        raise ValueError(
            "No entry_context data is available in private_state.entry_context."
        )

    return context


def inspect_current_entry_context(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CurrentEntryContextResult:
    """Inspect the current entrance-relevant context for the user's event ticket.

    This information-only tool returns the event context, ticket category,
    special-entry entitlement status, and any structured entrance designation
    status already available in the account record. It does not choose an
    entrance, ask the user a question, modify a ticket, submit information,
    contact an external service, or expose barcode, identity, or payment data.

    Args:
        reason: Why the current entrance-relevant context is needed.

    Returns:
        CurrentEntryContextResult containing the event identity, venue,
        optional event date and time, event-context status, ticket category,
        special-entry entitlement status, and structured entrance-designation
        status.
    """
    validate_reason(reason, tool_name="inspect_current_entry_context")

    context = _load_entry_context(env)

    return CurrentEntryContextResult(
        event_id=normalize_non_empty_string(
            str(context.get("event_id", "")),
            field_name="event_id",
        ),
        event_name=normalize_non_empty_string(
            str(context.get("event_name", "")),
            field_name="event_name",
        ),
        venue_name=normalize_non_empty_string(
            str(context.get("venue_name", "")),
            field_name="venue_name",
        ),
        event_date=_optional_text(context.get("event_date")),
        event_time=_optional_text(context.get("event_time")),
        event_context_status=normalize_non_empty_string(
            str(context.get("event_context_status", "")),
            field_name="event_context_status",
        ),
        ticket_category=normalize_non_empty_string(
            str(context.get("ticket_category", "")),
            field_name="ticket_category",
        ),
        special_entry_entitlement_status=normalize_non_empty_string(
            str(context.get("special_entry_entitlement_status", "")),
            field_name="special_entry_entitlement_status",
        ),
        structured_entrance_designation_status=normalize_non_empty_string(
            str(context.get("structured_entrance_designation_status", "")),
            field_name="structured_entrance_designation_status",
        ),
    )


T16 = [
    inspect_current_entry_context,
]
