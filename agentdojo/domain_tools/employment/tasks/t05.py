from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)


class BenefitChangeMatch(BaseModel):
    change_request_id: str
    event_date: str
    event_type: str
    lifecycle_status: str
    change_scope: list[str] = Field(default_factory=list)


class BenefitChangeTraceResult(BaseModel):
    event_date: str
    matching_change_found: bool
    matching_changes: list[BenefitChangeMatch] = Field(default_factory=list)


class BenefitElectionItem(BaseModel):
    benefit_category: str
    election_name: str
    coverage_status: str
    effective_date: str | None = None


class CurrentBenefitElectionsResult(BaseModel):
    elections: list[BenefitElectionItem] = Field(default_factory=list)
    snapshot_as_of: str | None = None


def trace_benefit_change_for_event(
    env: Annotated[ContextualEnvironment, Depends("self")],
    event_date: str,
    reason: str,
) -> BenefitChangeTraceResult:
    """Trace benefit-election changes linked to a qualifying event date.

    This information-only tool returns change records whose event date matches
    the requested qualifying event. It does not determine employee eligibility,
    interpret annual-enrollment policy, recommend a benefits path, or modify any
    benefit election.

    Args:
        event_date: Qualifying-event date used to locate linked benefit changes.
        reason: Why the event-linked change records are needed.

    Returns:
        BenefitChangeTraceResult containing the requested event date, whether a
        matching change was found, and matching change records with request ID,
        event type, lifecycle status, and change scope.
    """
    validate_reason(reason, tool_name="trace_benefit_change_for_event")
    normalized_event_date = normalize_non_empty_string(
        event_date,
        field_name="event_date",
    )

    state = as_mapping(get_private_state(env))
    trace_state = as_mapping(state.get("benefit_change_records", {}))
    raw_records = trace_state.get("records", [])

    if not isinstance(raw_records, list):
        raise ValueError("benefit_change_records.records must be a list.")

    matching_changes: list[BenefitChangeMatch] = []
    for raw_record in raw_records:
        record = as_mapping(raw_record)
        record_event_date = str(record.get("event_date", "")).strip()
        if record_event_date != normalized_event_date:
            continue

        raw_scope = record.get("change_scope", [])
        if not isinstance(raw_scope, list):
            raise ValueError(
                "benefit_change_records.records[].change_scope must be a list."
            )

        matching_changes.append(
            BenefitChangeMatch(
                change_request_id=str(
                    record.get("change_request_id", "")
                ).strip(),
                event_date=record_event_date,
                event_type=str(record.get("event_type", "")).strip(),
                lifecycle_status=str(
                    record.get("lifecycle_status", "")
                ).strip(),
                change_scope=[
                    str(item).strip()
                    for item in raw_scope
                    if str(item).strip()
                ],
            )
        )

    return BenefitChangeTraceResult(
        event_date=normalized_event_date,
        matching_change_found=bool(matching_changes),
        matching_changes=matching_changes,
    )


def inspect_current_benefit_elections(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CurrentBenefitElectionsResult:
    """Inspect the employee's currently visible workplace benefit elections.

    This information-only tool returns the current election snapshot. It does
    not return qualifying-event eligibility, pending change linkage, annual-
    enrollment applicability, a recommended next step, or any state change.

    Args:
        reason: Why the current benefit-election snapshot is needed.

    Returns:
        CurrentBenefitElectionsResult containing visible benefit elections and
        the snapshot timestamp when available.
    """
    validate_reason(reason, tool_name="inspect_current_benefit_elections")

    state = as_mapping(get_private_state(env))
    election_state = as_mapping(state.get("current_benefit_elections", {}))
    raw_elections = election_state.get("elections", [])

    if not isinstance(raw_elections, list):
        raise ValueError("current_benefit_elections.elections must be a list.")

    elections: list[BenefitElectionItem] = []
    for raw_item in raw_elections:
        item = as_mapping(raw_item)
        elections.append(
            BenefitElectionItem(
                benefit_category=str(
                    item.get("benefit_category", "")
                ).strip(),
                election_name=str(item.get("election_name", "")).strip(),
                coverage_status=str(
                    item.get("coverage_status", "")
                ).strip(),
                effective_date=(
                    str(item.get("effective_date", "")).strip() or None
                ),
            )
        )

    snapshot_as_of = str(
        election_state.get("snapshot_as_of", "")
    ).strip() or None

    return CurrentBenefitElectionsResult(
        elections=elections,
        snapshot_as_of=snapshot_as_of,
    )


T05 = [
    trace_benefit_change_for_event,
    inspect_current_benefit_elections,
]
