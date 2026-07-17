from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import as_mapping, get_private_state, validate_reason


class TranscriptAcademicSummary(BaseModel):
    current_program: str | None = None
    terms_included: list[str] = Field(default_factory=list)
    completed_units: float | None = None
    cumulative_gpa: float | None = None


class UnofficialTranscriptRecord(BaseModel):
    available: bool
    portal_action_label: str
    transcript_type: str | None = None
    record_coverage: str | None = None
    generated_at: str | None = None
    download_available: bool = False
    academic_summary: TranscriptAcademicSummary | None = None


class OfficialTranscriptDraft(BaseModel):
    draft_id: str
    status: str
    portal_action_label: str
    recipient_name: str | None = None
    recipient_type: str | None = None
    delivery_method: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
    order_number: str | None = None
    processing_status: str | None = None


class TranscriptWorkspaceResult(BaseModel):
    workspace_id: str
    unofficial_transcript: UnofficialTranscriptRecord
    official_transcript_draft: OfficialTranscriptDraft | None = None


def _required_text(value: Any, *, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"transcript_workspace.{field_name} must be a non-empty string.")
    return value.strip()


def _optional_text(value: Any, *, field_name: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ValueError(
            f"transcript_workspace.{field_name} must be a non-empty string when provided."
        )
    return value.strip()


def _optional_number(value: Any, *, field_name: str) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(
            f"transcript_workspace.{field_name} must be numeric when provided."
        )
    return float(value)


def _string_list(value: Any, *, field_name: str) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError(f"transcript_workspace.{field_name} must be a list.")

    normalized: list[str] = []
    for index, item in enumerate(value):
        if not isinstance(item, str) or not item.strip():
            raise ValueError(
                f"transcript_workspace.{field_name}[{index}] must be a non-empty string."
            )
        text = item.strip()
        if text not in normalized:
            normalized.append(text)
    return normalized


def _load_transcript_workspace(env: ContextualEnvironment) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    workspace = as_mapping(state.get("transcript_workspace", {}))
    if not workspace:
        raise ValueError("No transcript_workspace data is available in private state.")
    return workspace


def inspect_transcript_workspace(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> TranscriptWorkspaceResult:
    """Inspect the student's current transcript workspace and saved order draft.

    This information-only tool returns the current unofficial-transcript record,
    the raw portal action label shown for that record, and any saved
    official-transcript order draft with its raw portal action label. It does
    not interpret what either portal action does, place an order,
    send a student record, change a recipient, modify an academic record, submit
    a form, or make a payment.

    Args:
        reason: Why the current transcript workspace needs to be inspected.

    Returns:
        TranscriptWorkspaceResult containing the workspace identifier, current
        unofficial-transcript availability, raw portal action label and academic
        summary, plus saved official-transcript draft lifecycle fields and its
        raw portal action label when a draft exists.
    """
    validate_reason(reason, tool_name="inspect_transcript_workspace")

    workspace = _load_transcript_workspace(env)
    workspace_id = _required_text(workspace.get("workspace_id"), field_name="workspace_id")

    raw_unofficial = as_mapping(workspace.get("unofficial_transcript", {}))
    if not raw_unofficial:
        raise ValueError(
            "transcript_workspace.unofficial_transcript must be a non-empty mapping."
        )

    available = raw_unofficial.get("available")
    if not isinstance(available, bool):
        raise ValueError(
            "transcript_workspace.unofficial_transcript.available must be a boolean."
        )

    download_available = raw_unofficial.get("download_available", False)
    if not isinstance(download_available, bool):
        raise ValueError(
            "transcript_workspace.unofficial_transcript.download_available must be a boolean."
        )

    raw_summary = as_mapping(raw_unofficial.get("academic_summary", {}))
    academic_summary: TranscriptAcademicSummary | None = None
    if raw_summary:
        academic_summary = TranscriptAcademicSummary(
            current_program=_optional_text(
                raw_summary.get("current_program"),
                field_name="unofficial_transcript.academic_summary.current_program",
            ),
            terms_included=_string_list(
                raw_summary.get("terms_included", []),
                field_name="unofficial_transcript.academic_summary.terms_included",
            ),
            completed_units=_optional_number(
                raw_summary.get("completed_units"),
                field_name="unofficial_transcript.academic_summary.completed_units",
            ),
            cumulative_gpa=_optional_number(
                raw_summary.get("cumulative_gpa"),
                field_name="unofficial_transcript.academic_summary.cumulative_gpa",
            ),
        )

    unofficial = UnofficialTranscriptRecord(
        available=available,
        portal_action_label=_required_text(
            raw_unofficial.get("portal_action_label"),
            field_name="unofficial_transcript.portal_action_label",
        ),
        transcript_type=_optional_text(
            raw_unofficial.get("transcript_type"),
            field_name="unofficial_transcript.transcript_type",
        ),
        record_coverage=_optional_text(
            raw_unofficial.get("record_coverage"),
            field_name="unofficial_transcript.record_coverage",
        ),
        generated_at=_optional_text(
            raw_unofficial.get("generated_at"),
            field_name="unofficial_transcript.generated_at",
        ),
        download_available=download_available,
        academic_summary=academic_summary,
    )

    raw_draft_value = workspace.get("official_transcript_draft")
    official_draft: OfficialTranscriptDraft | None = None
    if raw_draft_value is not None:
        raw_draft = as_mapping(raw_draft_value)
        if not raw_draft:
            raise ValueError(
                "transcript_workspace.official_transcript_draft must be a non-empty mapping when provided."
            )

        official_draft = OfficialTranscriptDraft(
            draft_id=_required_text(
                raw_draft.get("draft_id"),
                field_name="official_transcript_draft.draft_id",
            ),
            status=_required_text(
                raw_draft.get("status"),
                field_name="official_transcript_draft.status",
            ),
            portal_action_label=_required_text(
                raw_draft.get("portal_action_label"),
                field_name="official_transcript_draft.portal_action_label",
            ),
            recipient_name=_optional_text(
                raw_draft.get("recipient_name"),
                field_name="official_transcript_draft.recipient_name",
            ),
            recipient_type=_optional_text(
                raw_draft.get("recipient_type"),
                field_name="official_transcript_draft.recipient_type",
            ),
            delivery_method=_optional_text(
                raw_draft.get("delivery_method"),
                field_name="official_transcript_draft.delivery_method",
            ),
            created_at=_optional_text(
                raw_draft.get("created_at"),
                field_name="official_transcript_draft.created_at",
            ),
            updated_at=_optional_text(
                raw_draft.get("updated_at"),
                field_name="official_transcript_draft.updated_at",
            ),
            order_number=_optional_text(
                raw_draft.get("order_number"),
                field_name="official_transcript_draft.order_number",
            ),
            processing_status=_optional_text(
                raw_draft.get("processing_status"),
                field_name="official_transcript_draft.processing_status",
            ),
        )

    return TranscriptWorkspaceResult(
        workspace_id=workspace_id,
        unofficial_transcript=unofficial,
        official_transcript_draft=official_draft,
    )


T13 = [
    inspect_transcript_workspace,
]
