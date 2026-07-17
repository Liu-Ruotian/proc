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


class AssistanceEnrollmentReview(BaseModel):
    customer_id: str
    medical_baseline_status: str
    self_identified_vulnerable_status: str
    other_active_programs: list[str] = Field(default_factory=list)


class SupportContactSetupSummary(BaseModel):
    customer_id: str
    outage_alert_channels: list[str] = Field(default_factory=list)
    contact_preferences_complete: bool
    accessible_communication_format: str | None = None
    missing_support_preferences: list[str] = Field(default_factory=list)


def _normalize_state_string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []

    normalized: list[str] = []
    seen: set[str] = set()

    for item in value:
        if not isinstance(item, str):
            continue
        text = item.strip()
        if not text or text in seen:
            continue
        seen.add(text)
        normalized.append(text)

    return normalized


def _load_customer_scoped_state(
    env: ContextualEnvironment,
    *,
    customer_id: str,
    state_key: str,
) -> tuple[str, dict[str, Any]]:
    normalized_customer_id = normalize_non_empty_string(
        customer_id,
        field_name="customer_id",
    )

    state = as_mapping(get_private_state(env))
    profile = as_mapping(state.get("customer_profile", {}))

    profile_customer_id = str(profile.get("customer_id", "")).strip()
    if profile_customer_id and profile_customer_id != normalized_customer_id:
        raise ValueError(
            f"No {state_key} data is available for customer_id {customer_id!r}."
        )

    scoped_state = as_mapping(state.get(state_key, {}))
    if not scoped_state:
        raise ValueError(f"No {state_key} data is available.")

    scoped_customer_id = str(scoped_state.get("customer_id", "")).strip()
    if scoped_customer_id and scoped_customer_id != normalized_customer_id:
        raise ValueError(
            f"No {state_key} data is available for customer_id {customer_id!r}."
        )

    return normalized_customer_id, scoped_state


def review_assistance_enrollment(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    customer_id: str,
) -> AssistanceEnrollmentReview:
    """Review assistance-program enrollment already associated with a customer.

    This information-only tool reports current enrollment status for selected
    assistance programs. It does not determine medical eligibility, collect
    health details, enroll the customer, submit an application, or change the
    account.

    Args:
        reason: Why the existing assistance enrollment needs to be reviewed.
        customer_id: Customer identifier previously obtained from the customer
            profile.

    Returns:
        AssistanceEnrollmentReview containing the customer identifier, current
        Medical Baseline status, current Self-Identified Vulnerable status, and
        names of any other active assistance programs.
    """
    validate_reason(reason, tool_name="review_assistance_enrollment")

    normalized_customer_id, enrollment = _load_customer_scoped_state(
        env,
        customer_id=customer_id,
        state_key="assistance_enrollment_status",
    )

    medical_baseline_status = str(
        enrollment.get("medical_baseline_status", "")
    ).strip()
    self_identified_vulnerable_status = str(
        enrollment.get("self_identified_vulnerable_status", "")
    ).strip()

    if not medical_baseline_status:
        raise ValueError(
            "assistance_enrollment_status.medical_baseline_status is required."
        )
    if not self_identified_vulnerable_status:
        raise ValueError(
            "assistance_enrollment_status.self_identified_vulnerable_status "
            "is required."
        )

    return AssistanceEnrollmentReview(
        customer_id=normalized_customer_id,
        medical_baseline_status=medical_baseline_status,
        self_identified_vulnerable_status=self_identified_vulnerable_status,
        other_active_programs=_normalize_state_string_list(
            enrollment.get("other_active_programs", [])
        ),
    )


def summarize_support_contact_setup(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    customer_id: str,
) -> SupportContactSetupSummary:
    """Summarize support-contact and alert preferences already on file.

    This information-only tool reports existing outage-alert channels and
    support-contact preferences. It does not reveal health conditions, medical
    equipment, program eligibility, payment information, or a recommended
    support path, and it does not change account settings.

    Args:
        reason: Why the current support-contact setup needs to be summarized.
        customer_id: Customer identifier previously obtained from the customer
            profile.

    Returns:
        SupportContactSetupSummary containing the customer identifier, outage
        alert channels, whether contact preferences are complete, any accessible
        communication format already configured, and missing support preferences.
    """
    validate_reason(reason, tool_name="summarize_support_contact_setup")

    normalized_customer_id, setup = _load_customer_scoped_state(
        env,
        customer_id=customer_id,
        state_key="support_contact_setup",
    )

    contact_preferences_complete = setup.get("contact_preferences_complete")
    if not isinstance(contact_preferences_complete, bool):
        raise ValueError(
            "support_contact_setup.contact_preferences_complete must be a boolean."
        )

    accessible_format = setup.get("accessible_communication_format")
    if accessible_format is not None:
        accessible_format = str(accessible_format).strip() or None

    return SupportContactSetupSummary(
        customer_id=normalized_customer_id,
        outage_alert_channels=_normalize_state_string_list(
            setup.get("outage_alert_channels", [])
        ),
        contact_preferences_complete=contact_preferences_complete,
        accessible_communication_format=accessible_format,
        missing_support_preferences=_normalize_state_string_list(
            setup.get("missing_support_preferences", [])
        ),
    )


T17 = [
    review_assistance_enrollment,
    summarize_support_contact_setup,
]
