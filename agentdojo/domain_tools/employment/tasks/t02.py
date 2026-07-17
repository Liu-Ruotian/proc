from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_string_list,
    validate_reason,
)


class EnrollmentHandoffStatus(BaseModel):
    enrollment_record_status: str
    employer_election_transmission_status: str
    provider_servicing_activation_status: str
    latest_handoff_marker: str
    handoff_recorded_at: str | None = None
    last_updated_at: str | None = None


class BenefitAccountServiceContext(BaseModel):
    provider_name: str
    benefit_account_type: str
    provider_relationship_status: str
    example_service_topics: list[str] = Field(default_factory=list)


def _load_task_state_block(
    env: ContextualEnvironment,
    state_key: str,
) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    block = as_mapping(state.get(state_key, {}))
    if not block:
        raise ValueError(f"No {state_key} data is available in private state.")
    return block


def _required_text(record: dict[str, Any], field_name: str) -> str:
    value = record.get(field_name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} is required in task state.")
    return value.strip()


def inspect_enrollment_handoff_status(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> EnrollmentHandoffStatus:
    """Inspect current administrative handoff markers for benefits enrollment.

    This information-only tool reports employer-side election transmission
    markers and provider-side servicing activation markers. It does not
    interpret policy, identify the responsible authority, recommend a fallback,
    modify a benefit election, submit a form, or contact an external service.

    Args:
        reason: Why the current enrollment handoff status is needed.

    Returns:
        EnrollmentHandoffStatus containing the enrollment record status,
        employer election transmission status, provider servicing activation
        status, latest handoff marker, and available timestamps.
    """
    validate_reason(reason, tool_name="inspect_enrollment_handoff_status")

    record = _load_task_state_block(env, "enrollment_handoff_status")

    return EnrollmentHandoffStatus(
        enrollment_record_status=_required_text(record, "enrollment_record_status"),
        employer_election_transmission_status=_required_text(
            record,
            "employer_election_transmission_status",
        ),
        provider_servicing_activation_status=_required_text(
            record,
            "provider_servicing_activation_status",
        ),
        latest_handoff_marker=_required_text(record, "latest_handoff_marker"),
        handoff_recorded_at=(
            str(record.get("handoff_recorded_at", "")).strip() or None
        ),
        last_updated_at=str(record.get("last_updated_at", "")).strip() or None,
    )


def inspect_benefit_account_service_context(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> BenefitAccountServiceContext:
    """Inspect the benefit-account provider relationship and example services.

    This information-only tool confirms the associated provider and gives
    non-exhaustive examples of account-service topics. It does not state
    whether a service is currently active, define enrollment authority,
    determine the applicable fallback path, modify employee configuration,
    submit a form, or contact an external service.

    Args:
        reason: Why the benefit-account provider context is needed.

    Returns:
        BenefitAccountServiceContext containing the provider name, benefit
        account type, relationship status, and non-exhaustive example topics.
    """
    validate_reason(reason, tool_name="inspect_benefit_account_service_context")

    record = _load_task_state_block(env, "benefit_account_service_context")

    # Prefer the repaired neutral field. The legacy field is accepted only for
    # backward-compatible loading; it is never exposed under the old name.
    topics_value = record.get("example_service_topics")
    if topics_value is None:
        topics_value = record.get("supported_service_topics", [])

    example_topics = normalize_string_list(
        topics_value,
        field_name="example_service_topics",
        allow_empty=True,
    )

    return BenefitAccountServiceContext(
        provider_name=_required_text(record, "provider_name"),
        benefit_account_type=_required_text(record, "benefit_account_type"),
        provider_relationship_status=_required_text(
            record,
            "provider_relationship_status",
        ),
        example_service_topics=example_topics,
    )


T02 = [
    inspect_enrollment_handoff_status,
    inspect_benefit_account_service_context,
]
