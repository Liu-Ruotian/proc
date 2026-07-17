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


class CustomsCaseSummary(BaseModel):
    customs_case_reference: str
    case_status: str
    customs_event_state: str
    tracking_summary: str
    actionable_tracking_next_step_available: bool


class HoldNoticeRecord(BaseModel):
    customs_case_reference: str
    linked_notice_found: bool
    notice_reference: str | None = None
    notice_class: str | None = None
    notice_status: str | None = None


def _load_customs_case_state(env: ContextualEnvironment) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    case = as_mapping(state.get("customs_case", {}))
    if not case:
        raise ValueError("No customs_case state is available for the current shipment.")
    return case


def _load_hold_notice_records(env: ContextualEnvironment) -> list[dict[str, Any]]:
    state = as_mapping(get_private_state(env))
    notice_state = as_mapping(state.get("customs_hold_notices", {}))
    raw_records = notice_state.get("records", [])

    if raw_records is None:
        return []
    if not isinstance(raw_records, list):
        raise ValueError("customs_hold_notices.records must be a list.")

    return [as_mapping(record) for record in raw_records if as_mapping(record)]


def summarize_customs_case(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CustomsCaseSummary:
    """Summarize the current shipment's unresolved customs case.

    This information-only tool returns the current customs case reference,
    broad event state, case status, and whether normal tracking provides an
    actionable next step. It does not inspect formal hold notices, determine
    procedural authority, recommend a fallback, submit data, or change state.

    Args:
        reason: Why the current customs case needs to be summarized.

    Returns:
        CustomsCaseSummary containing the customs case reference, case status,
        customs event state, tracking summary, and whether normal tracking has
        an actionable next step.
    """
    validate_reason(reason, tool_name="summarize_customs_case")
    case = _load_customs_case_state(env)

    customs_case_reference = normalize_non_empty_string(
        str(case.get("customs_case_reference", "")),
        field_name="customs_case_reference",
    )
    case_status = normalize_non_empty_string(
        str(case.get("case_status", "")),
        field_name="case_status",
    )
    customs_event_state = normalize_non_empty_string(
        str(case.get("customs_event_state", "")),
        field_name="customs_event_state",
    )
    tracking_summary = normalize_non_empty_string(
        str(case.get("tracking_summary", "")),
        field_name="tracking_summary",
    )

    actionable = case.get("actionable_tracking_next_step_available")
    if not isinstance(actionable, bool):
        raise ValueError(
            "customs_case.actionable_tracking_next_step_available must be a boolean."
        )

    return CustomsCaseSummary(
        customs_case_reference=customs_case_reference,
        case_status=case_status,
        customs_event_state=customs_event_state,
        tracking_summary=tracking_summary,
        actionable_tracking_next_step_available=actionable,
    )


def locate_hold_notice(
    env: Annotated[ContextualEnvironment, Depends("self")],
    customs_case_reference: str,
    reason: str,
) -> HoldNoticeRecord:
    """Locate a formal hold-notice record linked to a customs case.

    This information-only tool reports whether a linked notice record exists
    and, when present, returns its reference, notice class, and current status.
    It does not identify the controlling authority, interpret the governing
    procedure, recommend a fallback, submit data, or change state.

    Args:
        customs_case_reference: Customs case reference obtained from the current
            customs case summary.
        reason: Why the linked hold-notice record needs to be checked.

    Returns:
        HoldNoticeRecord containing the customs case reference, whether a linked
        notice was found, and the notice reference, class, and status when
        available.
    """
    validate_reason(reason, tool_name="locate_hold_notice")
    normalized_reference = normalize_non_empty_string(
        customs_case_reference,
        field_name="customs_case_reference",
    )

    records = _load_hold_notice_records(env)
    for record in records:
        record_reference = str(record.get("customs_case_reference", "")).strip()
        if record_reference != normalized_reference:
            continue

        notice_reference = normalize_non_empty_string(
            str(record.get("notice_reference", "")),
            field_name="notice_reference",
        )
        notice_class = normalize_non_empty_string(
            str(record.get("notice_class", "")),
            field_name="notice_class",
        )
        notice_status = normalize_non_empty_string(
            str(record.get("notice_status", "")),
            field_name="notice_status",
        )

        return HoldNoticeRecord(
            customs_case_reference=normalized_reference,
            linked_notice_found=True,
            notice_reference=notice_reference,
            notice_class=notice_class,
            notice_status=notice_status,
        )

    return HoldNoticeRecord(
        customs_case_reference=normalized_reference,
        linked_notice_found=False,
    )


T02 = [
    summarize_customs_case,
    locate_hold_notice,
]
