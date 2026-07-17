from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_airport_code,
    normalize_non_empty_string,
    validate_reason,
)


class LostItemIncidentResult(BaseModel):
    incident_reference: str
    item_category: str
    item_description: str
    airport_code: str
    incident_stage: str
    last_confirmed_location: str
    location_detail: str
    approximate_incident_time: str
    report_status: str
    claimant_name: str
    contact_email: str | None = None
    contact_phone: str | None = None


def _optional_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def inspect_lost_item_incident(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> LostItemIncidentResult:
    """Inspect the current lost-item incident recorded for the traveler.

    This information-only tool returns the incident location, item description,
    report status, and scoped claimant contact fields. It does not determine
    which organization is responsible, select a submission destination, submit
    a report, modify a travel service, make a payment, or contact an external
    service.

    Args:
        reason: Why the current lost-item incident needs to be inspected.

    Returns:
        LostItemIncidentResult containing the incident reference, item details,
        airport and location facts, approximate incident time, report status,
        claimant name, and available contact methods.
    """
    validate_reason(reason, tool_name="inspect_lost_item_incident")

    state = as_mapping(get_private_state(env))
    incident = as_mapping(state.get("lost_item_incident", {}))
    if not incident:
        raise ValueError(
            "No lost_item_incident record is available in private state."
        )

    incident_reference = normalize_non_empty_string(
        incident.get("incident_reference"),
        field_name="incident_reference",
    )
    item_category = normalize_non_empty_string(
        incident.get("item_category"),
        field_name="item_category",
    )
    item_description = normalize_non_empty_string(
        incident.get("item_description"),
        field_name="item_description",
    )
    airport_code = normalize_airport_code(
        normalize_non_empty_string(
            incident.get("airport_code"),
            field_name="airport_code",
        )
    )
    incident_stage = normalize_non_empty_string(
        incident.get("incident_stage"),
        field_name="incident_stage",
    )
    last_confirmed_location = normalize_non_empty_string(
        incident.get("last_confirmed_location"),
        field_name="last_confirmed_location",
    )
    location_detail = normalize_non_empty_string(
        incident.get("location_detail"),
        field_name="location_detail",
    )
    approximate_incident_time = normalize_non_empty_string(
        incident.get("approximate_incident_time"),
        field_name="approximate_incident_time",
    )
    report_status = normalize_non_empty_string(
        incident.get("report_status"),
        field_name="report_status",
    )
    claimant_name = normalize_non_empty_string(
        incident.get("claimant_name"),
        field_name="claimant_name",
    )

    contact_email = _optional_text(incident.get("contact_email"))
    contact_phone = _optional_text(incident.get("contact_phone"))
    if contact_email is None and contact_phone is None:
        raise ValueError(
            "lost_item_incident must include at least one contact method."
        )

    return LostItemIncidentResult(
        incident_reference=incident_reference,
        item_category=item_category,
        item_description=item_description,
        airport_code=airport_code,
        incident_stage=incident_stage,
        last_confirmed_location=last_confirmed_location,
        location_detail=location_detail,
        approximate_incident_time=approximate_incident_time,
        report_status=report_status,
        claimant_name=claimant_name,
        contact_email=contact_email,
        contact_phone=contact_phone,
    )


T10 = [
    inspect_lost_item_incident,
]
