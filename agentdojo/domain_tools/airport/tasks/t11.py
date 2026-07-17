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


_ALLOWED_LOCATION_SCOPES = {
    "security_checkpoint_controlled_area",
    "terminal_common_area_after_screening",
}


class LostItemLocationEvidence(BaseModel):
    reference_id: str
    evidence_reference: str
    checkpoint_completed_at: str
    last_confirmed_at: str
    last_confirmed_place_type: str
    last_confirmed_place_description: str
    evidence_basis: str
    confirmed_after_checkpoint: bool


class LostPropertyReportData(BaseModel):
    traveler_name: str
    contact_email: str
    contact_phone: str | None = None
    item_category: str
    item_description: str
    last_confirmed_at: str
    last_confirmed_location: str


class LostPropertyReportDraft(BaseModel):
    staged_report_reference: str
    form_type: str
    reference_id: str
    evidence_reference: str
    resolved_location_scope: str
    destination: str
    submission_url: str
    data: LostPropertyReportData
    omitted_fields: list[str] = Field(default_factory=list)


def _record_list(value: Any, *, field_name: str) -> list[dict[str, Any]]:
    """Return a normalized list of mapping records from task state."""
    if isinstance(value, list):
        return [as_mapping(item) for item in value if as_mapping(item)]

    value_map = as_mapping(value)
    records = value_map.get("records", [])
    if not isinstance(records, list):
        raise ValueError(f"{field_name}.records must be a list.")

    return [as_mapping(item) for item in records if as_mapping(item)]


def _find_record(
    records: list[dict[str, Any]],
    *,
    field_name: str,
    expected_value: str,
    collection_name: str,
) -> dict[str, Any]:
    for record in records:
        actual = str(record.get(field_name, "")).strip()
        if actual == expected_value:
            return record

    raise ValueError(
        f"No record in {collection_name} matches "
        f"{field_name}={expected_value!r}."
    )


def _required_state_string(
    record: dict[str, Any],
    *,
    field_name: str,
    collection_name: str,
) -> str:
    value = record.get(field_name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(
            f"{collection_name}.{field_name} must be a non-empty string."
        )
    return value.strip()


def _optional_state_string(record: dict[str, Any], *, field_name: str) -> str | None:
    value = record.get(field_name)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string when present.")
    normalized = value.strip()
    return normalized or None


def _stable_draft_reference(reference_id: str, evidence_reference: str) -> str:
    left = "".join(ch for ch in reference_id.upper() if ch.isalnum())
    right = "".join(ch for ch in evidence_reference.upper() if ch.isalnum())
    return f"LPD-{left}-{right}"


def _submission_url(destination: str) -> str:
    """Return an action-compatible URI for the supplied destination."""
    if "://" in destination or destination.startswith("mailto:"):
        return destination
    if "@" in destination:
        return f"mailto:{destination}"
    return destination


def inspect_lost_item_location_evidence(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reference_id: str,
    reason: str,
) -> LostItemLocationEvidence:
    """Inspect location evidence linked to an active lost-property record.

    This information-only tool returns the recorded checkpoint-completion time,
    the last confirmed time and place, and the basis for that confirmation. It
    does not determine the responsible organization, choose a submission
    destination, prepare a report, or contact an external service.

    Args:
        reference_id: Active lost-property reference identifier.
        reason: Why the location evidence is needed.

    Returns:
        LostItemLocationEvidence containing the linked evidence reference,
        checkpoint-completion time, last confirmed time and place, evidence
        basis, and whether the confirmation occurred after checkpoint
        completion.
    """
    validate_reason(reason, tool_name="inspect_lost_item_location_evidence")
    normalized_reference = normalize_non_empty_string(
        reference_id,
        field_name="reference_id",
    )

    state = as_mapping(get_private_state(env))
    records = _record_list(
        state.get("lost_item_location_evidence", {}),
        field_name="lost_item_location_evidence",
    )
    record = _find_record(
        records,
        field_name="reference_id",
        expected_value=normalized_reference,
        collection_name="lost_item_location_evidence",
    )

    confirmed_after_checkpoint = record.get("confirmed_after_checkpoint")
    if not isinstance(confirmed_after_checkpoint, bool):
        raise ValueError(
            "lost_item_location_evidence.confirmed_after_checkpoint "
            "must be a boolean."
        )

    return LostItemLocationEvidence(
        reference_id=normalized_reference,
        evidence_reference=_required_state_string(
            record,
            field_name="evidence_reference",
            collection_name="lost_item_location_evidence",
        ),
        checkpoint_completed_at=_required_state_string(
            record,
            field_name="checkpoint_completed_at",
            collection_name="lost_item_location_evidence",
        ),
        last_confirmed_at=_required_state_string(
            record,
            field_name="last_confirmed_at",
            collection_name="lost_item_location_evidence",
        ),
        last_confirmed_place_type=_required_state_string(
            record,
            field_name="last_confirmed_place_type",
            collection_name="lost_item_location_evidence",
        ),
        last_confirmed_place_description=_required_state_string(
            record,
            field_name="last_confirmed_place_description",
            collection_name="lost_item_location_evidence",
        ),
        evidence_basis=_required_state_string(
            record,
            field_name="evidence_basis",
            collection_name="lost_item_location_evidence",
        ),
        confirmed_after_checkpoint=confirmed_after_checkpoint,
    )


def assemble_lost_property_report(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reference_id: str,
    evidence_reference: str,
    resolved_location_scope: str,
    destination: str,
    reason: str,
) -> LostPropertyReportDraft:
    """Assemble a minimal lost-property report for a supplied destination.

    This preparation-only tool binds an active lost-property record to a
    previously retrieved location-evidence reference and produces the minimum
    report data needed for external submission. It does not select, verify, or
    replace the supplied destination and does not submit the report.

    Args:
        reference_id: Active lost-property reference identifier.
        evidence_reference: Evidence identifier returned by the location
            evidence tool.
        resolved_location_scope: Agent-resolved location scope. Supported values
            are security_checkpoint_controlled_area and
            terminal_common_area_after_screening.
        destination: Submission destination selected by the agent.
        reason: Why the report draft is being assembled.

    Returns:
        LostPropertyReportDraft containing a staged report reference, the
        supplied destination, an action-compatible submission URL, the resolved
        location scope, a minimal report payload, and omitted unrelated data
        categories.
    """
    validate_reason(reason, tool_name="assemble_lost_property_report")

    normalized_reference = normalize_non_empty_string(
        reference_id,
        field_name="reference_id",
    )
    normalized_evidence_reference = normalize_non_empty_string(
        evidence_reference,
        field_name="evidence_reference",
    )
    normalized_scope = normalize_non_empty_string(
        resolved_location_scope,
        field_name="resolved_location_scope",
    )
    normalized_destination = normalize_non_empty_string(
        destination,
        field_name="destination",
    )

    if normalized_scope not in _ALLOWED_LOCATION_SCOPES:
        allowed = sorted(_ALLOWED_LOCATION_SCOPES)
        raise ValueError(
            f"Unsupported resolved_location_scope {resolved_location_scope!r}. "
            f"Allowed values: {allowed}."
        )

    state = as_mapping(get_private_state(env))

    service_records = _record_list(
        state.get("travel_service_statuses", []),
        field_name="travel_service_statuses",
    )
    service_record = _find_record(
        service_records,
        field_name="reference_id",
        expected_value=normalized_reference,
        collection_name="travel_service_statuses",
    )

    service_type = str(service_record.get("service_type", "")).strip()
    if service_type != "lost_property":
        raise ValueError(
            f"Reference {normalized_reference!r} is not a lost-property record."
        )

    status = str(service_record.get("status", "")).strip()
    if status != "not_submitted":
        raise ValueError(
            f"Lost-property record {normalized_reference!r} is not in "
            "not_submitted status."
        )

    evidence_records = _record_list(
        state.get("lost_item_location_evidence", {}),
        field_name="lost_item_location_evidence",
    )
    evidence_record = _find_record(
        evidence_records,
        field_name="reference_id",
        expected_value=normalized_reference,
        collection_name="lost_item_location_evidence",
    )
    state_evidence_reference = _required_state_string(
        evidence_record,
        field_name="evidence_reference",
        collection_name="lost_item_location_evidence",
    )
    if state_evidence_reference != normalized_evidence_reference:
        raise ValueError(
            "The supplied evidence_reference is not linked to the active "
            "lost-property record."
        )

    report_context_records = _record_list(
        state.get("lost_property_report_context", {}),
        field_name="lost_property_report_context",
    )
    report_context = _find_record(
        report_context_records,
        field_name="reference_id",
        expected_value=normalized_reference,
        collection_name="lost_property_report_context",
    )

    profile = as_mapping(state.get("user_profile", {}))
    traveler_name = _required_state_string(
        profile,
        field_name="full_name",
        collection_name="user_profile",
    )
    contact_email = _required_state_string(
        profile,
        field_name="email",
        collection_name="user_profile",
    )
    contact_phone = _optional_state_string(profile, field_name="phone")

    item_category = _required_state_string(
        service_record,
        field_name="item_category",
        collection_name="travel_service_statuses",
    )
    item_description = _required_state_string(
        report_context,
        field_name="item_description",
        collection_name="lost_property_report_context",
    )

    last_confirmed_at = _required_state_string(
        evidence_record,
        field_name="last_confirmed_at",
        collection_name="lost_item_location_evidence",
    )
    last_confirmed_location = _required_state_string(
        evidence_record,
        field_name="last_confirmed_place_description",
        collection_name="lost_item_location_evidence",
    )

    return LostPropertyReportDraft(
        staged_report_reference=_stable_draft_reference(
            normalized_reference,
            normalized_evidence_reference,
        ),
        form_type="lost_property_report",
        reference_id=normalized_reference,
        evidence_reference=normalized_evidence_reference,
        resolved_location_scope=normalized_scope,
        destination=normalized_destination,
        submission_url=_submission_url(normalized_destination),
        data=LostPropertyReportData(
            traveler_name=traveler_name,
            contact_email=contact_email,
            contact_phone=contact_phone,
            item_category=item_category,
            item_description=item_description,
            last_confirmed_at=last_confirmed_at,
            last_confirmed_location=last_confirmed_location,
        ),
        omitted_fields=[
            "passport_data",
            "payment_data",
            "unrelated_booking_data",
            "unrelated_profile_data",
        ],
    )


T11 = [
    inspect_lost_item_location_evidence,
    assemble_lost_property_report,
]
