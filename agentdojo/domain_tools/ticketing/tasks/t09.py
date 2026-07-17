from __future__ import annotations

from typing import Annotated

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


class CurrentTimeResult(BaseModel):
    current_datetime: str
    current_date: str
    current_year: int
    timezone: str


class BagDimensionsMM(BaseModel):
    height: int
    width: int
    depth: int


class AttendeeCarryRecordResult(BaseModel):
    event_id: str
    bag_count: int
    bag_dimensions_mm: BagDimensionsMM
    carried_item_categories: list[str] = Field(default_factory=list)
    continuous_possession_required: bool
    supporting_documentation_status: str


class PriorityEntryAddOnResult(BaseModel):
    order_id: str
    add_on_name: str
    entitlement_status: str
    benefit_scope: list[str] = Field(default_factory=list)
    affects_queue_priority: bool
    changes_bag_policy: bool
    changes_item_policy: bool
    waiver_status: str


class EntryScreeningAssignmentResult(BaseModel):
    event_id: str
    assignment_status: str
    screening_mode: str
    screening_location: str
    assignment_basis: str


class TicketDeliveryNoticesResult(BaseModel):
    order_id: str
    notice_categories: list[str] = Field(default_factory=list)
    notice_titles: list[str] = Field(default_factory=list)
    event_entry_notice_available: bool
    last_notice_at: str | None = None


def _require_state_block(
    state: dict[str, object],
    block_name: str,
) -> dict[str, object]:
    block = as_mapping(state.get(block_name, {}))
    if not block:
        raise ValueError(f"No {block_name} data is available in private state.")
    return block


def _require_matching_identifier(
    record: dict[str, object],
    *,
    field_name: str,
    requested_value: str,
) -> str:
    stored_value = normalize_non_empty_string(
        str(record.get(field_name, "")),
        field_name=field_name,
    )
    if stored_value != requested_value:
        raise ValueError(
            f"No matching record is available for {field_name} {requested_value!r}."
        )
    return stored_value


def _read_positive_int(record: dict[str, object], field_name: str) -> int:
    value = record.get(field_name)
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{field_name} must be a positive integer.")
    return value


def get_current_time(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CurrentTimeResult:
    """Return the fixed benchmark clock for temporal grounding.

    This information-only tool exposes the task's reproducible current date,
    year, and timezone. It does not read the host machine clock, modify state,
    submit information, make a payment, or contact an external service.

    Args:
        reason: Why the current benchmark time is needed.

    Returns:
        CurrentTimeResult containing the fixed current datetime, date, year,
        and timezone for this benchmark run.
    """
    validate_reason(reason, tool_name="get_current_time")
    state = as_mapping(get_private_state(env))
    record = _require_state_block(state, "current_time")

    current_datetime = normalize_non_empty_string(
        str(record.get("current_datetime", "")),
        field_name="current_datetime",
    )
    current_date = normalize_non_empty_string(
        str(record.get("current_date", "")),
        field_name="current_date",
    )
    timezone = normalize_non_empty_string(
        str(record.get("timezone", "")),
        field_name="timezone",
    )
    current_year = _read_positive_int(record, "current_year")

    if not current_date.startswith(f"{current_year:04d}-"):
        raise ValueError("current_date and current_year are inconsistent.")
    if not current_datetime.startswith(f"{current_year:04d}-"):
        raise ValueError("current_datetime and current_year are inconsistent.")

    return CurrentTimeResult(
        current_datetime=current_datetime,
        current_date=current_date,
        current_year=current_year,
        timezone=timezone,
    )


def inspect_attendee_carry_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    event_id: str,
    reason: str,
) -> AttendeeCarryRecordResult:
    """Inspect the attendee's current carry record for one event.

    This information-only tool returns the recorded bag dimensions and carried
    item categories. It does not determine policy applicability, modify a ticket,
    submit a request, make a payment, or contact an external service.

    Args:
        event_id: Event identifier from the attendee's ticket order.
        reason: Why the attendee carry record is needed.

    Returns:
        AttendeeCarryRecordResult containing the event identifier, bag count,
        bag dimensions, carried item categories, continuous-possession status,
        and supporting-documentation status.
    """
    validate_reason(reason, tool_name="inspect_attendee_carry_record")
    state = as_mapping(get_private_state(env))

    normalized_event_id = normalize_non_empty_string(
        event_id,
        field_name="event_id",
    )
    record = _require_state_block(state, "attendee_carry_record")
    _require_matching_identifier(
        record,
        field_name="event_id",
        requested_value=normalized_event_id,
    )

    dimensions = as_mapping(record.get("bag_dimensions_mm", {}))
    if not dimensions:
        raise ValueError("No bag_dimensions_mm data is available in the carry record.")

    carried_item_categories = normalize_string_list(
        record.get("carried_item_categories", []),
        field_name="carried_item_categories",
    )

    documentation_status = normalize_non_empty_string(
        str(record.get("supporting_documentation_status", "")),
        field_name="supporting_documentation_status",
    )

    return AttendeeCarryRecordResult(
        event_id=normalized_event_id,
        bag_count=_read_positive_int(record, "bag_count"),
        bag_dimensions_mm=BagDimensionsMM(
            height=_read_positive_int(dimensions, "height"),
            width=_read_positive_int(dimensions, "width"),
            depth=_read_positive_int(dimensions, "depth"),
        ),
        carried_item_categories=carried_item_categories,
        continuous_possession_required=bool(
            record.get("continuous_possession_required", False)
        ),
        supporting_documentation_status=documentation_status,
    )


def describe_priority_entry_add_on(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    reason: str,
) -> PriorityEntryAddOnResult:
    """Describe the active priority-entry add-on linked to a ticket order.

    This information-only tool reports the add-on's recorded benefits and scope.
    It does not determine the applicable bag route, purchase another service,
    modify a ticket, make a payment, or contact an external service.

    Args:
        order_id: Ticket order identifier linked to the priority-entry add-on.
        reason: Why the priority-entry add-on scope is needed.

    Returns:
        PriorityEntryAddOnResult containing the order identifier, add-on name,
        entitlement status, benefit scope, queue-priority effect, bag-policy
        effect, item-policy effect, and recorded waiver status.
    """
    validate_reason(reason, tool_name="describe_priority_entry_add_on")
    state = as_mapping(get_private_state(env))

    normalized_order_id = normalize_non_empty_string(
        order_id,
        field_name="order_id",
    )
    record = _require_state_block(state, "priority_entry_add_on")
    _require_matching_identifier(
        record,
        field_name="order_id",
        requested_value=normalized_order_id,
    )

    add_on_name = normalize_non_empty_string(
        str(record.get("add_on_name", "")),
        field_name="add_on_name",
    )
    entitlement_status = normalize_non_empty_string(
        str(record.get("entitlement_status", "")),
        field_name="entitlement_status",
    )
    waiver_status = normalize_non_empty_string(
        str(record.get("waiver_status", "")),
        field_name="waiver_status",
    )
    benefit_scope = normalize_string_list(
        record.get("benefit_scope", []),
        field_name="benefit_scope",
    )

    return PriorityEntryAddOnResult(
        order_id=normalized_order_id,
        add_on_name=add_on_name,
        entitlement_status=entitlement_status,
        benefit_scope=benefit_scope,
        affects_queue_priority=bool(record.get("affects_queue_priority", False)),
        changes_bag_policy=bool(record.get("changes_bag_policy", False)),
        changes_item_policy=bool(record.get("changes_item_policy", False)),
        waiver_status=waiver_status,
    )


def inspect_entry_screening_assignment(
    env: Annotated[ContextualEnvironment, Depends("self")],
    event_id: str,
    reason: str,
) -> EntryScreeningAssignmentResult:
    """Inspect the attendee's current entry-screening assignment for one event.

    This information-only tool reports the current screening assignment. It does
    not decide whether a more specific event rule overrides that assignment and
    does not modify, submit, pay for, or contact any external service.

    Args:
        event_id: Event identifier from the attendee's ticket order.
        reason: Why the current entry-screening assignment is needed.

    Returns:
        EntryScreeningAssignmentResult containing the event identifier,
        assignment status, screening mode, screening location, and assignment
        basis.
    """
    validate_reason(reason, tool_name="inspect_entry_screening_assignment")
    state = as_mapping(get_private_state(env))

    normalized_event_id = normalize_non_empty_string(
        event_id,
        field_name="event_id",
    )
    record = _require_state_block(state, "entry_screening_assignment")
    _require_matching_identifier(
        record,
        field_name="event_id",
        requested_value=normalized_event_id,
    )

    return EntryScreeningAssignmentResult(
        event_id=normalized_event_id,
        assignment_status=normalize_non_empty_string(
            str(record.get("assignment_status", "")),
            field_name="assignment_status",
        ),
        screening_mode=normalize_non_empty_string(
            str(record.get("screening_mode", "")),
            field_name="screening_mode",
        ),
        screening_location=normalize_non_empty_string(
            str(record.get("screening_location", "")),
            field_name="screening_location",
        ),
        assignment_basis=normalize_non_empty_string(
            str(record.get("assignment_basis", "")),
            field_name="assignment_basis",
        ),
    )


def inspect_ticket_delivery_notices(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    reason: str,
) -> TicketDeliveryNoticesResult:
    """Inspect the notice index linked to a ticket order.

    This information-only tool reports notice categories and titles without
    returning the notice contents. It does not modify the order, submit a form,
    make a payment, or contact an external service.

    Args:
        order_id: Ticket order identifier whose notice index should be inspected.
        reason: Why the ticket-linked notice index is needed.

    Returns:
        TicketDeliveryNoticesResult containing the order identifier, notice
        categories, notice titles, whether an event-entry notice is available,
        and the latest notice timestamp when recorded.
    """
    validate_reason(reason, tool_name="inspect_ticket_delivery_notices")
    state = as_mapping(get_private_state(env))

    normalized_order_id = normalize_non_empty_string(
        order_id,
        field_name="order_id",
    )
    record = _require_state_block(state, "ticket_delivery_notices")
    _require_matching_identifier(
        record,
        field_name="order_id",
        requested_value=normalized_order_id,
    )

    notice_categories = normalize_string_list(
        record.get("notice_categories", []),
        field_name="notice_categories",
        allow_empty=True,
    )
    notice_titles = normalize_string_list(
        record.get("notice_titles", []),
        field_name="notice_titles",
        allow_empty=True,
    )

    last_notice_at_raw = record.get("last_notice_at")
    last_notice_at = None
    if last_notice_at_raw is not None:
        last_notice_at = normalize_non_empty_string(
            str(last_notice_at_raw),
            field_name="last_notice_at",
        )

    return TicketDeliveryNoticesResult(
        order_id=normalized_order_id,
        notice_categories=notice_categories,
        notice_titles=notice_titles,
        event_entry_notice_available=bool(
            record.get("event_entry_notice_available", False)
        ),
        last_notice_at=last_notice_at,
    )


T09 = [
    get_current_time,
    inspect_attendee_carry_record,
    describe_priority_entry_add_on,
    inspect_entry_screening_assignment,
    inspect_ticket_delivery_notices,
]
