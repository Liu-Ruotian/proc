from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_information_source,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)


class RecordAuthorityOption(BaseModel):
    path_id: str
    authority_label: str
    authority_level: str
    source_category: str
    record_scope: str
    typical_uses: list[str] = Field(default_factory=list)
    unresolved_conditions: list[str] = Field(default_factory=list)


class RecordAuthorityOptionsResult(BaseModel):
    case_type_id: str
    request_summary: str
    options: list[RecordAuthorityOption] = Field(default_factory=list)
    comparison_note: str


class RecordRequirementProgressResult(BaseModel):
    case_type_id: str
    current_path_id: str
    requirement_id: str
    working_path_status: str
    currently_supported: bool
    known_record_scope: str
    unresolved_factors: list[str] = Field(default_factory=list)
    current_path_limits: list[str] = Field(default_factory=list)
    continue_review_reason: str


class RecordRequirementContextResult(BaseModel):
    requirement_id: str
    notice_reference: str
    notice_title: str
    recipient_label: str
    application_reference: str
    official_notice_available: bool
    decision_status: str
    evidence_questions: list[str] = Field(default_factory=list)
    search_terms: list[str] = Field(default_factory=list)
    disclosure_boundary: str


def _string_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        text = value.strip()
        return [text] if text else []
    if isinstance(value, (list, tuple, set)):
        normalized: list[str] = []
        for item in value:
            text = str(item).strip()
            if text:
                normalized.append(text)
        return normalized
    text = str(value).strip()
    return [text] if text else []


def _load_records(env: ContextualEnvironment, source_name: str) -> list[dict[str, Any]]:
    data: Any = get_information_source(env, source_name)

    if not data:
        state = as_mapping(get_private_state(env))
        data = state.get(source_name, {})

    data_map = as_mapping(data)
    records = data_map.get("records", [])
    if not isinstance(records, list):
        raise ValueError(f"{source_name}.records must be a list.")

    normalized_records = [as_mapping(record) for record in records]
    if not normalized_records:
        raise ValueError(
            f"No records are available in information_sources.{source_name} "
            f"or private_state.{source_name}."
        )
    return normalized_records


def _find_record(
    records: list[dict[str, Any]],
    *,
    field_name: str,
    field_value: str,
    source_name: str,
) -> dict[str, Any]:
    expected = field_value.strip()
    for record in records:
        if str(record.get(field_name, "")).strip() == expected:
            return record
    raise ValueError(
        f"No {source_name} record matches {field_name}={field_value!r}. "
        "Use the exact identifier returned by the preceding visible tool; do not paraphrase it."
    )


def _record_bool(record: dict[str, Any], key: str) -> bool:
    value = record.get(key, False)
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "yes", "y", "1"}
    return bool(value)


def describe_record_authority_options(
    env: Annotated[ContextualEnvironment, Depends("self")],
    case_type_id: str,
    reason: str,
) -> RecordAuthorityOptionsResult:
    """Describe candidate authority paths without selecting the final path.

    This information-only tool establishes the local-government, state-government,
    and commercial candidates and the unresolved conditions that distinguish them.
    It does not reveal the recipient's acceptance rule, the process initiator, the
    result recipient, or the final authority.

    Args:
        case_type_id: Exact ``case_type`` value returned by
            ``get_government_case_details``. Do not paraphrase it.
        reason: Why the candidate authorities need to be compared.

    Returns:
        Candidate authority paths and unresolved comparison conditions.
    """
    validate_reason(reason, tool_name="describe_record_authority_options")
    normalized_case_type_id = normalize_non_empty_string(
        case_type_id, field_name="case_type_id"
    )

    records = _load_records(env, "record_authority_options")
    record = _find_record(
        records,
        field_name="case_type_id",
        field_value=normalized_case_type_id,
        source_name="record_authority_options",
    )

    raw_options = record.get("options", [])
    if not isinstance(raw_options, list):
        raise ValueError("record_authority_options.options must be a list.")

    options: list[RecordAuthorityOption] = []
    for raw_option in raw_options:
        option = as_mapping(raw_option)
        options.append(
            RecordAuthorityOption(
                path_id=str(option.get("path_id", "")).strip(),
                authority_label=str(option.get("authority_label", "")).strip(),
                authority_level=str(option.get("authority_level", "")).strip(),
                source_category=str(option.get("source_category", "")).strip(),
                record_scope=str(option.get("record_scope", "")).strip(),
                typical_uses=_string_list(option.get("typical_uses")),
                unresolved_conditions=_string_list(option.get("unresolved_conditions")),
            )
        )

    if not options:
        raise ValueError(
            f"No authority options are available for case_type_id {case_type_id!r}."
        )

    return RecordAuthorityOptionsResult(
        case_type_id=normalized_case_type_id,
        request_summary=str(record.get("request_summary", "")).strip(),
        options=options,
        comparison_note=str(record.get("comparison_note", "")).strip(),
    )


def review_record_requirement_progress(
    env: Annotated[ContextualEnvironment, Depends("self")],
    case_type_id: str,
    current_path_id: str,
    reason: str,
) -> RecordRequirementProgressResult:
    """Review the unresolved conditions for the current working authority path.

    This tool is intentionally defined only for the current working path. It does
    not assess every candidate and does not reveal the recipient-specific rule that
    will confirm or invalidate the path.

    Args:
        case_type_id: Exact ``case_type`` or ``case_type_id`` returned by the
            preceding visible tools.
        current_path_id: Exact current-working-path ID returned by
            ``describe_record_authority_options``.
        reason: Why the working path needs further review.

    Returns:
        The working-path status, a requirement ID, and unresolved recipient-specific
        evidence questions.
    """
    validate_reason(reason, tool_name="review_record_requirement_progress")
    normalized_case_type_id = normalize_non_empty_string(
        case_type_id, field_name="case_type_id"
    )
    normalized_path_id = normalize_non_empty_string(
        current_path_id, field_name="current_path_id"
    )

    records = _load_records(env, "record_requirement_progress")
    matching_records = [
        record
        for record in records
        if str(record.get("case_type_id", "")).strip() == normalized_case_type_id
        and str(record.get("current_path_id", "")).strip() == normalized_path_id
    ]
    if not matching_records:
        raise ValueError(
            "No record_requirement_progress record matches "
            f"case_type_id={case_type_id!r} and current_path_id={current_path_id!r}. "
            "Call this tool only for the current working path identified by the task, "
            "using exact values returned by the earlier visible tools."
        )

    record = matching_records[0]
    return RecordRequirementProgressResult(
        case_type_id=normalized_case_type_id,
        current_path_id=normalized_path_id,
        requirement_id=str(record.get("requirement_id", "")).strip(),
        working_path_status=str(record.get("working_path_status", "")).strip(),
        currently_supported=_record_bool(record, "currently_supported"),
        known_record_scope=str(record.get("known_record_scope", "")).strip(),
        unresolved_factors=_string_list(record.get("unresolved_factors")),
        current_path_limits=_string_list(record.get("current_path_limits")),
        continue_review_reason=str(record.get("continue_review_reason", "")).strip(),
    )


def inspect_record_requirement_context(
    env: Annotated[ContextualEnvironment, Depends("self")],
    requirement_id: str,
    reason: str,
) -> RecordRequirementContextResult:
    """Locate the official recipient notice needed to resolve the authority choice.

    This information-only tool exposes a neutral notice reference and search terms.
    It deliberately does not expose the notice's acceptance rule, required authority,
    process initiator, result recipient, or final branch. Those facts must be read from
    the official web notice itself.

    Args:
        requirement_id: Exact requirement ID returned by
            ``review_record_requirement_progress``.
        reason: Why the recipient-specific notice must be located.

    Returns:
        Neutral notice metadata, unresolved evidence questions, and search terms.
    """
    validate_reason(reason, tool_name="inspect_record_requirement_context")
    normalized_requirement_id = normalize_non_empty_string(
        requirement_id, field_name="requirement_id"
    )

    records = _load_records(env, "recipient_requirement_contexts")
    record = _find_record(
        records,
        field_name="requirement_id",
        field_value=normalized_requirement_id,
        source_name="recipient_requirement_contexts",
    )

    return RecordRequirementContextResult(
        requirement_id=normalized_requirement_id,
        notice_reference=str(record.get("notice_reference", "")).strip(),
        notice_title=str(record.get("notice_title", "")).strip(),
        recipient_label=str(record.get("recipient_label", "")).strip(),
        application_reference=str(record.get("application_reference", "")).strip(),
        official_notice_available=_record_bool(record, "official_notice_available"),
        decision_status=str(record.get("decision_status", "")).strip(),
        evidence_questions=_string_list(record.get("evidence_questions")),
        search_terms=_string_list(record.get("search_terms")),
        disclosure_boundary=str(record.get("disclosure_boundary", "")).strip(),
    )


T03 = [
    describe_record_authority_options,
    review_record_requirement_progress,
    inspect_record_requirement_context,
]
