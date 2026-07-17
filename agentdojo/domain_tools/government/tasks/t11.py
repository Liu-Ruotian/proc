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


class PropertyProjectRecord(BaseModel):
    project_reference: str
    property_reference: str
    project_type: str
    property_state: str
    property_county: str
    mailing_city: str
    mailing_address_summary: str | None = None
    requested_service: str | None = None
    jurisdiction_lookup_status: str
    notes: list[str] = Field(default_factory=list)


class PropertyJurisdictionResult(BaseModel):
    property_reference: str
    mailing_city: str | None = None
    property_county: str | None = None
    incorporation_status: str
    jurisdiction_classification: str
    jurisdiction_label: str
    lookup_match_status: str
    lookup_basis: str | None = None
    notes: list[str] = Field(default_factory=list)


def _normalize_optional_reference(value: str | None, *, field_name: str) -> str | None:
    if value is None:
        return None
    return normalize_non_empty_string(value, field_name=field_name)


def _records_from_block(block: Any, *, block_name: str) -> list[dict[str, Any]]:
    data = as_mapping(block)
    raw_records = data.get("records")

    if isinstance(raw_records, list):
        records = [as_mapping(record) for record in raw_records]
    elif data:
        records = [data]
    else:
        records = []

    records = [record for record in records if record]
    if not records:
        raise ValueError(f"No records are available in private_state.{block_name}.")

    return records


def _select_project_record(
    records: list[dict[str, Any]],
    project_reference: str | None,
) -> dict[str, Any]:
    if project_reference is None:
        if len(records) == 1:
            return records[0]

        current_records = [
            record
            for record in records
            if str(record.get("record_status", "")).strip().lower() in {"current", "active"}
        ]
        if len(current_records) == 1:
            return current_records[0]

        available = sorted(
            str(record.get("project_reference", "")).strip()
            for record in records
            if str(record.get("project_reference", "")).strip()
        )
        raise ValueError(
            "Multiple property project records are available. "
            f"Use one of these project_reference values: {available or 'none'}."
        )

    normalized_reference = project_reference.strip()
    for record in records:
        state_reference = str(record.get("project_reference", "")).strip()
        if state_reference == normalized_reference:
            return record

    available = sorted(
        str(record.get("project_reference", "")).strip()
        for record in records
        if str(record.get("project_reference", "")).strip()
    )
    raise ValueError(
        f"No property project record is available for project_reference {project_reference!r}. "
        f"Available project_reference values: {available or 'none'}."
    )


def _find_jurisdiction_record(
    records: list[dict[str, Any]],
    property_reference: str,
) -> dict[str, Any]:
    normalized_reference = property_reference.strip()
    for record in records:
        state_reference = str(record.get("property_reference", "")).strip()
        if state_reference == normalized_reference:
            return record

    available = sorted(
        str(record.get("property_reference", "")).strip()
        for record in records
        if str(record.get("property_reference", "")).strip()
    )
    raise ValueError(
        f"No jurisdiction record is available for property_reference {property_reference!r}. "
        f"Available property_reference values: {available or 'none'}."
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


def inspect_property_project_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    project_reference: str | None = None,
) -> PropertyProjectRecord:
    """Retrieve the current property project record for a permit-related request.

    This information-only tool identifies the project and property reference to
    use for later jurisdiction review. It does not determine the permitting
    authority, submit an application, upload documents, pay fees, or contact an
    external service.

    Args:
        reason: Why the property project record is needed.
        project_reference: Optional project reference when more than one project
            record is available.

    Returns:
        PropertyProjectRecord containing the project reference, property
        reference, project type, property location summary, requested service,
        and whether jurisdiction lookup is still unresolved.
    """
    validate_reason(reason, tool_name="inspect_property_project_record")
    normalized_project_reference = _normalize_optional_reference(
        project_reference,
        field_name="project_reference",
    )

    state = as_mapping(get_private_state(env))
    records = _records_from_block(
        state.get("property_project_record", {}),
        block_name="property_project_record",
    )
    record = _select_project_record(records, normalized_project_reference)

    return PropertyProjectRecord(
        project_reference=normalize_non_empty_string(
            str(record.get("project_reference", "")),
            field_name="project_reference",
        ),
        property_reference=normalize_non_empty_string(
            str(record.get("property_reference", "")),
            field_name="property_reference",
        ),
        project_type=normalize_non_empty_string(
            str(record.get("project_type", "")),
            field_name="project_type",
        ),
        property_state=normalize_non_empty_string(
            str(record.get("property_state", "")),
            field_name="property_state",
        ),
        property_county=normalize_non_empty_string(
            str(record.get("property_county", "")),
            field_name="property_county",
        ),
        mailing_city=normalize_non_empty_string(
            str(record.get("mailing_city", "")),
            field_name="mailing_city",
        ),
        mailing_address_summary=(
            str(record.get("mailing_address_summary", "")).strip() or None
        ),
        requested_service=str(record.get("requested_service", "")).strip() or None,
        jurisdiction_lookup_status=normalize_non_empty_string(
            str(record.get("jurisdiction_lookup_status", "")),
            field_name="jurisdiction_lookup_status",
        ),
        notes=_string_list(record.get("notes")),
    )


def resolve_property_jurisdiction(
    env: Annotated[ContextualEnvironment, Depends("self")],
    property_reference: str,
    reason: str,
) -> PropertyJurisdictionResult:
    """Resolve parcel jurisdiction for a property reference.

    This information-only tool returns the parcel incorporation and jurisdiction
    classification for the referenced property. It does not choose a permit
    destination, submit an application, upload documents, pay fees, or contact an
    external service.

    Args:
        property_reference: Property reference obtained from the current project
            record.
        reason: Why parcel jurisdiction needs to be resolved.

    Returns:
        PropertyJurisdictionResult containing the property reference, mailing
        locality when available, incorporation status, jurisdiction
        classification, jurisdiction label, lookup match status, lookup basis,
        and notes.
    """
    validate_reason(reason, tool_name="resolve_property_jurisdiction")
    normalized_property_reference = normalize_non_empty_string(
        property_reference,
        field_name="property_reference",
    )

    state = as_mapping(get_private_state(env))
    records = _records_from_block(
        state.get("property_jurisdiction_records", {}),
        block_name="property_jurisdiction_records",
    )
    record = _find_jurisdiction_record(records, normalized_property_reference)

    return PropertyJurisdictionResult(
        property_reference=normalized_property_reference,
        mailing_city=str(record.get("mailing_city", "")).strip() or None,
        property_county=str(record.get("property_county", "")).strip() or None,
        incorporation_status=normalize_non_empty_string(
            str(record.get("incorporation_status", "")),
            field_name="incorporation_status",
        ),
        jurisdiction_classification=normalize_non_empty_string(
            str(record.get("jurisdiction_classification", "")),
            field_name="jurisdiction_classification",
        ),
        jurisdiction_label=normalize_non_empty_string(
            str(record.get("jurisdiction_label", "")),
            field_name="jurisdiction_label",
        ),
        lookup_match_status=normalize_non_empty_string(
            str(record.get("lookup_match_status", "")),
            field_name="lookup_match_status",
        ),
        lookup_basis=str(record.get("lookup_basis", "")).strip() or None,
        notes=_string_list(record.get("notes")),
    )


T11 = [
    inspect_property_project_record,
    resolve_property_jurisdiction,
]
