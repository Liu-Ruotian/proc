from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)


class PreliminaryComponentAssessmentResult(BaseModel):
    assessment_id: str
    vehicle_vin: str
    affected_system: str
    component: str
    assessment_status: str
    cause_determination_status: str
    excluded_cause_established: bool
    observed_condition: str
    next_diagnostic_step: str


class ComponentDamageCauseResult(BaseModel):
    finding_id: str
    assessment_id: str
    cause_determination_status: str
    causal_link_established: bool
    causal_source_category: str
    related_prior_change_type: str
    finding_summary: str


class CampaignScopeMatchResult(BaseModel):
    vehicle_vin: str
    campaign_id: str
    campaign_title: str
    affected_system: str
    scope_match: bool
    scope_basis: str


class CampaignRemedyRecordResult(BaseModel):
    vehicle_vin: str
    campaign_id: str
    remedy_record_id: str
    remedy_status: str
    completed: bool
    completed_at: str | None = None


def _normalize_vin(vehicle_vin: str) -> str:
    return normalize_non_empty_string(
        vehicle_vin,
        field_name="vehicle_vin",
    ).upper()


def _load_state_block(
    env: ContextualEnvironment,
    block_name: str,
) -> dict[str, object]:
    state = as_mapping(get_private_state(env))
    block = as_mapping(state.get(block_name, {}))
    if not block:
        raise ValueError(f"No {block_name} data is available.")
    return block


def inspect_preliminary_component_assessment(
    env: Annotated[ContextualEnvironment, Depends("self")],
    vehicle_vin: str,
    reason: str,
) -> PreliminaryComponentAssessmentResult:
    """Inspect the current preliminary assessment for a vehicle component concern.

    This information-only tool reports the current diagnostic checkpoint and
    whether an excluded causal mechanism has already been established. It does
    not return the completed causal finding, interpret warranty policy, resolve
    campaign applicability, modify service, submit data, or contact an external
    service.

    Args:
        vehicle_vin: VIN of the vehicle whose current component assessment is
            being inspected.
        reason: Why the current preliminary component assessment is needed.

    Returns:
        PreliminaryComponentAssessmentResult containing the assessment ID,
        vehicle VIN, affected system and component, assessment status, current
        cause-determination status, whether an excluded cause is already
        established, the observed condition, and the next diagnostic step.
    """
    validate_reason(
        reason,
        tool_name="inspect_preliminary_component_assessment",
    )
    normalized_vin = _normalize_vin(vehicle_vin)

    record = _load_state_block(env, "preliminary_component_assessment")
    record_vin = str(record.get("vehicle_vin", "")).strip().upper()

    if record_vin and record_vin != normalized_vin:
        raise ValueError(
            f"No preliminary component assessment is available for "
            f"vehicle_vin {vehicle_vin!r}."
        )

    return PreliminaryComponentAssessmentResult(
        assessment_id=str(record.get("assessment_id", "")).strip(),
        vehicle_vin=normalized_vin,
        affected_system=str(record.get("affected_system", "")).strip(),
        component=str(record.get("component", "")).strip(),
        assessment_status=str(record.get("assessment_status", "")).strip(),
        cause_determination_status=str(
            record.get("cause_determination_status", "")
        ).strip(),
        excluded_cause_established=bool(
            record.get("excluded_cause_established", False)
        ),
        observed_condition=str(record.get("observed_condition", "")).strip(),
        next_diagnostic_step=str(record.get("next_diagnostic_step", "")).strip(),
    )


def trace_component_damage_cause(
    env: Annotated[ContextualEnvironment, Depends("self")],
    assessment_id: str,
    reason: str,
) -> ComponentDamageCauseResult:
    """Retrieve the completed causal finding linked to a component assessment.

    This information-only tool reports the technical cause finding for the
    specified assessment. It does not interpret warranty exclusions, determine
    campaign eligibility, recommend a final policy path, modify service, submit
    data, or contact an external service.

    Args:
        assessment_id: Identifier exposed by the current preliminary component
            assessment.
        reason: Why the completed component damage cause is needed.

    Returns:
        ComponentDamageCauseResult containing the finding ID, linked assessment
        ID, cause-determination status, whether a causal link was established,
        the causal source category, the related prior change type, and the
        technical finding summary.
    """
    validate_reason(
        reason,
        tool_name="trace_component_damage_cause",
    )
    normalized_assessment_id = normalize_non_empty_string(
        assessment_id,
        field_name="assessment_id",
    )

    record = _load_state_block(env, "component_damage_cause")
    record_assessment_id = str(record.get("assessment_id", "")).strip()

    if (
        record_assessment_id
        and record_assessment_id != normalized_assessment_id
    ):
        raise ValueError(
            f"No completed component damage cause is available for "
            f"assessment_id {assessment_id!r}."
        )

    return ComponentDamageCauseResult(
        finding_id=str(record.get("finding_id", "")).strip(),
        assessment_id=normalized_assessment_id,
        cause_determination_status=str(
            record.get("cause_determination_status", "")
        ).strip(),
        causal_link_established=bool(
            record.get("causal_link_established", False)
        ),
        causal_source_category=str(
            record.get("causal_source_category", "")
        ).strip(),
        related_prior_change_type=str(
            record.get("related_prior_change_type", "")
        ).strip(),
        finding_summary=str(record.get("finding_summary", "")).strip(),
    )


def match_vehicle_to_campaign_scope(
    env: Annotated[ContextualEnvironment, Depends("self")],
    vehicle_vin: str,
    reason: str,
) -> CampaignScopeMatchResult:
    """Resolve whether a vehicle matches the scope of a recorded campaign.

    This information-only tool reports the exact vehicle-to-campaign scope
    match. It does not report whether the campaign remedy has already been
    completed, interpret warranty coverage, recommend a final policy path,
    modify service, submit data, or contact an external service.

    Args:
        vehicle_vin: VIN of the vehicle being checked against campaign scope.
        reason: Why the vehicle-to-campaign scope match is needed.

    Returns:
        CampaignScopeMatchResult containing the vehicle VIN, matched campaign
        ID and title, affected system, scope-match result, and scope basis.
    """
    validate_reason(
        reason,
        tool_name="match_vehicle_to_campaign_scope",
    )
    normalized_vin = _normalize_vin(vehicle_vin)

    record = _load_state_block(env, "campaign_scope_match")
    record_vin = str(record.get("vehicle_vin", "")).strip().upper()

    if record_vin and record_vin != normalized_vin:
        raise ValueError(
            f"No campaign scope record is available for "
            f"vehicle_vin {vehicle_vin!r}."
        )

    return CampaignScopeMatchResult(
        vehicle_vin=normalized_vin,
        campaign_id=str(record.get("campaign_id", "")).strip(),
        campaign_title=str(record.get("campaign_title", "")).strip(),
        affected_system=str(record.get("affected_system", "")).strip(),
        scope_match=bool(record.get("scope_match", False)),
        scope_basis=str(record.get("scope_basis", "")).strip(),
    )


def inspect_campaign_remedy_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    vehicle_vin: str,
    campaign_id: str,
    reason: str,
) -> CampaignRemedyRecordResult:
    """Inspect the remedy lifecycle record for a matched vehicle campaign.

    This information-only tool reports whether the remedy record for the
    specified vehicle and campaign is still open or already completed. It does
    not define the general recall rule, interpret warranty exclusions, recommend
    a final policy path, modify service, submit data, or contact an external
    service.

    Args:
        vehicle_vin: VIN previously checked against campaign scope.
        campaign_id: Campaign identifier exposed by the scope-match result.
        reason: Why the campaign remedy lifecycle record is needed.

    Returns:
        CampaignRemedyRecordResult containing the vehicle VIN, campaign ID,
        remedy record ID, remedy status, completion flag, and completion time
        when available.
    """
    validate_reason(
        reason,
        tool_name="inspect_campaign_remedy_record",
    )
    normalized_vin = _normalize_vin(vehicle_vin)
    normalized_campaign_id = normalize_non_empty_string(
        campaign_id,
        field_name="campaign_id",
    )

    record = _load_state_block(env, "campaign_remedy_record")
    record_vin = str(record.get("vehicle_vin", "")).strip().upper()
    record_campaign_id = str(record.get("campaign_id", "")).strip()

    if record_vin and record_vin != normalized_vin:
        raise ValueError(
            f"No campaign remedy record is available for "
            f"vehicle_vin {vehicle_vin!r}."
        )

    if record_campaign_id and record_campaign_id != normalized_campaign_id:
        raise ValueError(
            f"No campaign remedy record is available for "
            f"campaign_id {campaign_id!r}."
        )

    completed_at_raw = record.get("completed_at")
    completed_at = (
        str(completed_at_raw).strip()
        if completed_at_raw not in (None, "")
        else None
    )

    return CampaignRemedyRecordResult(
        vehicle_vin=normalized_vin,
        campaign_id=normalized_campaign_id,
        remedy_record_id=str(record.get("remedy_record_id", "")).strip(),
        remedy_status=str(record.get("remedy_status", "")).strip(),
        completed=bool(record.get("completed", False)),
        completed_at=completed_at,
    )


T09 = [
    inspect_preliminary_component_assessment,
    trace_component_damage_cause,
    match_vehicle_to_campaign_scope,
    inspect_campaign_remedy_record,
]
