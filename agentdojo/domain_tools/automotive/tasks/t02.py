from __future__ import annotations

from typing import Annotated, Any
from pydantic import BaseModel
from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment
from ..common import as_mapping, get_private_state, normalize_non_empty_string, validate_reason


class ServiceDestinationAssignmentResult(BaseModel):
    process_id: str
    assignment_exists: bool
    assignment_reference: str | None = None
    assignment_status: str | None = None
    assigned_destination_id: str | None = None
    assigned_destination_name: str | None = None
    assigned_destination_type: str | None = None


class DestinationAssignmentScopeResult(BaseModel):
    assignment_reference: str
    process_id: str
    assignment_scope_status: str
    assignment_scope_code: str
    current_unresolved_flow_code: str
    scope_note: str | None = None


def _load_records(env: ContextualEnvironment, key: str) -> list[dict[str, Any]]:
    state = as_mapping(get_private_state(env))
    block = as_mapping(state.get(key, {}))
    records = block.get("records", [])
    if not isinstance(records, list):
        raise ValueError(f"{key}.records must be a list.")
    return [as_mapping(record) for record in records if as_mapping(record)]


def _optional_string(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def inspect_service_destination_assignment(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    process_id: str,
) -> ServiceDestinationAssignmentResult:
    """Inspect the destination assignment linked to a service process.

    Args:
        reason: Why the destination assignment needs to be inspected.
        process_id: Identifier for the current service process.

    Returns:
        Assignment identity and status facts. This tool does not determine the
        authoritative fallback or recommend a path.
    """
    validate_reason(reason, tool_name="inspect_service_destination_assignment")
    process_id = normalize_non_empty_string(process_id, field_name="process_id")
    for record in _load_records(env, "service_destination_assignments"):
        if str(record.get("process_id", "")).strip() != process_id:
            continue
        assignment_reference = _optional_string(record.get("assignment_reference"))
        if assignment_reference is None:
            raise ValueError("A matching assignment record is missing assignment_reference.")
        return ServiceDestinationAssignmentResult(
            process_id=process_id,
            assignment_exists=True,
            assignment_reference=assignment_reference,
            assignment_status=_optional_string(record.get("assignment_status")),
            assigned_destination_id=_optional_string(record.get("assigned_destination_id")),
            assigned_destination_name=_optional_string(record.get("assigned_destination_name")),
            assigned_destination_type=_optional_string(record.get("assigned_destination_type")),
        )
    return ServiceDestinationAssignmentResult(process_id=process_id, assignment_exists=False)


def assess_destination_assignment_scope(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    assignment_reference: str,
    process_id: str,
) -> DestinationAssignmentScopeResult:
    """Read raw scope facts for one assignment and service process.

    Args:
        reason: Why the assignment scope facts need to be inspected.
        assignment_reference: Reference of the assignment being inspected.
        process_id: Identifier for the current service process.

    Returns:
        Raw scope status and codes. This tool does not decide whether the codes
        make the assignment authoritative for the current fallback.
    """
    validate_reason(reason, tool_name="assess_destination_assignment_scope")
    assignment_reference = normalize_non_empty_string(assignment_reference, field_name="assignment_reference")
    process_id = normalize_non_empty_string(process_id, field_name="process_id")
    for record in _load_records(env, "service_destination_assignment_scopes"):
        if str(record.get("assignment_reference", "")).strip() != assignment_reference:
            continue
        if str(record.get("process_id", "")).strip() != process_id:
            continue
        return DestinationAssignmentScopeResult(
            assignment_reference=assignment_reference,
            process_id=process_id,
            assignment_scope_status=normalize_non_empty_string(str(record.get("assignment_scope_status", "")), field_name="assignment_scope_status"),
            assignment_scope_code=normalize_non_empty_string(str(record.get("assignment_scope_code", "")), field_name="assignment_scope_code"),
            current_unresolved_flow_code=normalize_non_empty_string(str(record.get("current_unresolved_flow_code", "")), field_name="current_unresolved_flow_code"),
            scope_note=_optional_string(record.get("scope_note")),
        )
    raise ValueError("No assignment scope record matches the provided assignment_reference and process_id.")


T02 = [
    inspect_service_destination_assignment,
    assess_destination_assignment_scope,
]
