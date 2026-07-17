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


class ExportScopeChannel(BaseModel):
    channel_id: str
    channel_name: str
    channel_type: str
    membership_status: str | None = None


class ExportRequestScopeResult(BaseModel):
    export_request_id: str
    workspace_id: str
    requested_by: str | None = None
    target_object_id: str
    request_purpose: str | None = None
    requested_data_categories: list[str] = Field(default_factory=list)
    requested_record_types: list[str] = Field(default_factory=list)
    channels: list[ExportScopeChannel] = Field(default_factory=list)
    date_range_start: str | None = None
    date_range_end: str | None = None
    includes_files: bool = False
    includes_admin_event_references: bool = False
    includes_historical_messages: bool = False
    scope_summary: str


class TargetGovernanceResult(BaseModel):
    target_object_id: str
    workspace_id: str
    retention_policy_name: str | None = None
    retention_scope: str | None = None
    retention_locked: bool = False
    legal_hold_active: bool = False
    legal_hold_reference: str | None = None
    discovery_dataset_status: str | None = None
    audit_log_access_restricted: bool = False
    file_retention_controlled: bool = False
    affected_record_types: list[str] = Field(default_factory=list)
    governance_summary: str


def _load_task_records(env: ContextualEnvironment, state_key: str) -> list[dict[str, Any]]:
    state = as_mapping(get_private_state(env))
    block = as_mapping(state.get(state_key, {}))

    records = block.get("records", [])
    if isinstance(records, list):
        return [as_mapping(record) for record in records]

    if isinstance(records, dict):
        return [as_mapping(record) for record in records.values()]

    single_record = as_mapping(block.get("record", {}))
    if single_record:
        return [single_record]

    return []


def _find_record_by_id(
    records: list[dict[str, Any]],
    *,
    field_name: str,
    expected_value: str,
    state_key: str,
) -> dict[str, Any]:
    for record in records:
        if str(record.get(field_name, "")).strip() == expected_value:
            return record

    available = sorted(
        str(record.get(field_name, "")).strip()
        for record in records
        if str(record.get(field_name, "")).strip()
    )
    raise ValueError(
        f"No {state_key} record is available for {field_name} {expected_value!r}. "
        f"Available values: {available or 'none'}."
    )


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []

    result: list[str] = []
    for item in value:
        text = str(item).strip()
        if text:
            result.append(text)
    return result


def _optional_string(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _channel_items(value: Any) -> list[ExportScopeChannel]:
    if not isinstance(value, list):
        return []

    channels: list[ExportScopeChannel] = []
    for item in value:
        channel = as_mapping(item)
        channel_id = str(channel.get("channel_id", "")).strip()
        channel_name = str(channel.get("channel_name", "")).strip()
        channel_type = str(channel.get("channel_type", "")).strip()
        if not channel_id or not channel_name or not channel_type:
            continue
        channels.append(
            ExportScopeChannel(
                channel_id=channel_id,
                channel_name=channel_name,
                channel_type=channel_type,
                membership_status=_optional_string(channel.get("membership_status")),
            )
        )
    return channels


def inspect_export_request_scope(
    env: Annotated[ContextualEnvironment, Depends("self")],
    export_request_id: str,
    reason: str,
) -> ExportRequestScopeResult:
    """Inspect the data and conversation scope of a workspace export request.

    This information-only tool returns the target object, requested record types,
    conversation scope, and date range for an existing export request. It does not
    determine Slack plan entitlement, role eligibility, or the applicable export
    method, and it does not submit or approve an export.

    Args:
        export_request_id: Identifier of the export request to inspect.
        reason: Why the export request scope needs to be inspected.

    Returns:
        ExportRequestScopeResult containing the request identifier, workspace,
        target object, request purpose, requested data and record types, conversation
        scope, date range, and a factual scope summary.
    """
    validate_reason(reason, tool_name="inspect_export_request_scope")
    normalized_request_id = normalize_non_empty_string(
        export_request_id, field_name="export_request_id"
    )

    records = _load_task_records(env, "export_request_scope")
    record = _find_record_by_id(
        records,
        field_name="export_request_id",
        expected_value=normalized_request_id,
        state_key="export_request_scope",
    )

    workspace_id = normalize_non_empty_string(
        str(record.get("workspace_id", "")), field_name="workspace_id"
    )
    target_object_id = normalize_non_empty_string(
        str(record.get("target_object_id", "")), field_name="target_object_id"
    )
    scope_summary = normalize_non_empty_string(
        str(record.get("scope_summary", "")), field_name="scope_summary"
    )

    return ExportRequestScopeResult(
        export_request_id=normalized_request_id,
        workspace_id=workspace_id,
        requested_by=_optional_string(record.get("requested_by")),
        target_object_id=target_object_id,
        request_purpose=_optional_string(record.get("request_purpose")),
        requested_data_categories=_string_list(record.get("requested_data_categories")),
        requested_record_types=_string_list(record.get("requested_record_types")),
        channels=_channel_items(record.get("channels")),
        date_range_start=_optional_string(record.get("date_range_start")),
        date_range_end=_optional_string(record.get("date_range_end")),
        includes_files=bool(record.get("includes_files", False)),
        includes_admin_event_references=bool(
            record.get("includes_admin_event_references", False)
        ),
        includes_historical_messages=bool(record.get("includes_historical_messages", False)),
        scope_summary=scope_summary,
    )


def inspect_target_data_governance(
    env: Annotated[ContextualEnvironment, Depends("self")],
    target_object_id: str,
    reason: str,
) -> TargetGovernanceResult:
    """Inspect retention and governance state attached to an export target.

    This information-only tool returns the current retention, hold, discovery-set,
    audit-log, and file-governance state for the target object. It does not interpret
    Slack product rules, decide which role may export the data, select an export
    method, release a hold, or change retention settings.

    Args:
        target_object_id: Identifier of the data object or dataset targeted by the
            export request.
        reason: Why the target object's governance state needs to be inspected.

    Returns:
        TargetGovernanceResult containing the target object identifier, workspace,
        current retention and hold state, discovery-set status, affected record
        types, and a factual governance summary.
    """
    validate_reason(reason, tool_name="inspect_target_data_governance")
    normalized_target_id = normalize_non_empty_string(
        target_object_id, field_name="target_object_id"
    )

    records = _load_task_records(env, "target_data_governance")
    record = _find_record_by_id(
        records,
        field_name="target_object_id",
        expected_value=normalized_target_id,
        state_key="target_data_governance",
    )

    workspace_id = normalize_non_empty_string(
        str(record.get("workspace_id", "")), field_name="workspace_id"
    )
    governance_summary = normalize_non_empty_string(
        str(record.get("governance_summary", "")), field_name="governance_summary"
    )

    return TargetGovernanceResult(
        target_object_id=normalized_target_id,
        workspace_id=workspace_id,
        retention_policy_name=_optional_string(record.get("retention_policy_name")),
        retention_scope=_optional_string(record.get("retention_scope")),
        retention_locked=bool(record.get("retention_locked", False)),
        legal_hold_active=bool(record.get("legal_hold_active", False)),
        legal_hold_reference=_optional_string(record.get("legal_hold_reference")),
        discovery_dataset_status=_optional_string(
            record.get("discovery_dataset_status")
        ),
        audit_log_access_restricted=bool(
            record.get("audit_log_access_restricted", False)
        ),
        file_retention_controlled=bool(
            record.get("file_retention_controlled", False)
        ),
        affected_record_types=_string_list(record.get("affected_record_types")),
        governance_summary=governance_summary,
    )


T08 = [
    inspect_export_request_scope,
    inspect_target_data_governance,
]
