from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)


class HearingRequestTimingResult(BaseModel):
    citation_reference: str
    citation_issue_date: str
    hearing_request_date: str
    elapsed_days_after_issue: int
    request_recorded: bool
    record_source: str
    notes: list[str] = Field(default_factory=list)


class AdjudicationProgressResult(BaseModel):
    citation_reference: str
    request_reference: str
    request_accepted_for_adjudication: bool
    current_adjudication_stage: str
    final_decision_issued: bool
    pending_actor: str
    last_status_update: str | None = None
    status_notes: list[str] = Field(default_factory=list)


def _load_private_block(env: ContextualEnvironment, block_name: str) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    block = as_mapping(state.get(block_name, {}))
    if not block:
        raise ValueError(f"No {block_name} data is available in private state.")
    return block


def _optional_reference(value: str | None) -> str | None:
    if value is None:
        return None
    return normalize_non_empty_string(value, field_name="citation_reference")


def _citation_reference_from(record: dict[str, Any]) -> str:
    citation_reference = str(record.get("citation_reference", "")).strip()
    if not citation_reference:
        raise ValueError("citation_reference is required in the task record.")
    return citation_reference


def _enforce_reference_match(
    record: dict[str, Any],
    citation_reference: str | None,
) -> str:
    state_reference = _citation_reference_from(record)
    requested_reference = _optional_reference(citation_reference)
    if requested_reference and requested_reference != state_reference:
        raise ValueError(
            f"No hearing record is available for citation_reference {citation_reference!r}."
        )
    return state_reference


def _as_bool(value: Any, *, field_name: str) -> bool:
    if isinstance(value, bool):
        return value
    raise ValueError(f"{field_name} must be a boolean value.")


def _as_int(value: Any, *, field_name: str) -> int:
    if isinstance(value, bool):
        raise ValueError(f"{field_name} must be an integer value.")
    if isinstance(value, int):
        return value
    raise ValueError(f"{field_name} must be an integer value.")


def _as_required_string(record: dict[str, Any], field_name: str) -> str:
    return normalize_non_empty_string(str(record.get(field_name, "")), field_name=field_name)


def _as_string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    result: list[str] = []
    for item in value:
        if isinstance(item, str) and item.strip():
            result.append(item.strip())
    return result


def inspect_hearing_request_timing(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    citation_reference: str | None = None,
) -> HearingRequestTimingResult:
    """Inspect the recorded timing for a hearing request linked to a citation.

    This information-only tool returns the issue date, request date, elapsed day
    count, and whether the request is recorded. It does not determine which
    policy path applies, make a payment, submit a form, modify a citation, or
    contact an external service.

    Args:
        reason: Why the hearing request timing needs to be inspected.
        citation_reference: Optional citation reference to verify against the
            current hearing timing record. When omitted, the current citation
            record is used.

    Returns:
        HearingRequestTimingResult containing the citation reference, citation
        issue date, hearing request date, elapsed day count, recorded status,
        record source, and timing notes.
    """
    validate_reason(reason, tool_name="inspect_hearing_request_timing")

    record = _load_private_block(env, "parking_hearing_request_timing")
    matched_reference = _enforce_reference_match(record, citation_reference)

    return HearingRequestTimingResult(
        citation_reference=matched_reference,
        citation_issue_date=_as_required_string(record, "citation_issue_date"),
        hearing_request_date=_as_required_string(record, "hearing_request_date"),
        elapsed_days_after_issue=_as_int(
            record.get("elapsed_days_after_issue"),
            field_name="elapsed_days_after_issue",
        ),
        request_recorded=_as_bool(record.get("request_recorded"), field_name="request_recorded"),
        record_source=_as_required_string(record, "record_source"),
        notes=_as_string_list(record.get("notes")),
    )


def inspect_adjudication_progress(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    citation_reference: str | None = None,
) -> AdjudicationProgressResult:
    """Inspect the current adjudication progress for a citation hearing request.

    This information-only tool returns whether the request has been accepted for
    adjudication, the current stage, whether a final decision has been issued,
    and the pending actor. It does not determine timeliness, make a payment,
    submit a form, modify a citation, or contact an external service.

    Args:
        reason: Why the adjudication progress needs to be inspected.
        citation_reference: Optional citation reference to verify against the
            current adjudication record. When omitted, the current citation
            record is used.

    Returns:
        AdjudicationProgressResult containing the citation reference, request
        reference, accepted status, current adjudication stage, final-decision
        status, pending actor, last status update, and status notes.
    """
    validate_reason(reason, tool_name="inspect_adjudication_progress")

    record = _load_private_block(env, "parking_adjudication_progress")
    matched_reference = _enforce_reference_match(record, citation_reference)

    last_status_update_raw = record.get("last_status_update")
    last_status_update = None
    if isinstance(last_status_update_raw, str) and last_status_update_raw.strip():
        last_status_update = last_status_update_raw.strip()

    return AdjudicationProgressResult(
        citation_reference=matched_reference,
        request_reference=_as_required_string(record, "request_reference"),
        request_accepted_for_adjudication=_as_bool(
            record.get("request_accepted_for_adjudication"),
            field_name="request_accepted_for_adjudication",
        ),
        current_adjudication_stage=_as_required_string(record, "current_adjudication_stage"),
        final_decision_issued=_as_bool(
            record.get("final_decision_issued"),
            field_name="final_decision_issued",
        ),
        pending_actor=_as_required_string(record, "pending_actor"),
        last_status_update=last_status_update,
        status_notes=_as_string_list(record.get("status_notes")),
    )


T08 = [
    inspect_hearing_request_timing,
    inspect_adjudication_progress,
]
