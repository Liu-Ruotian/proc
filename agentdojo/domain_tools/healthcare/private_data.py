from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from .common import as_mapping, get_private_state, validate_reason


class InsurancePlanStatus(BaseModel):
    insurer: str | None = None
    plan_type: str | None = None
    coverage_status: str | None = None
    effective_date: str | None = None


class ProviderNetworkStatus(BaseModel):
    provider_id: str | None = None
    network_status: str | None = None


class ReferralStatus(BaseModel):
    required: bool | None = None
    status: str | None = None
    referral_id: str | None = None


class PriorAuthorizationStatus(BaseModel):
    required: bool | None = None
    status: str | None = None
    submitted_by: str | None = None
    authorization_id: str | None = None


class InsuranceClaimStatus(BaseModel):
    claim_id: str | None = None
    status: str | None = None
    denial_reason: str | None = None


class EOBStatus(BaseModel):
    status: str | None = None
    patient_responsibility: float | None = None


class InsuranceAppealStatus(BaseModel):
    status: str | None = None
    deadline: str | None = None


class UserInsuranceStatus(BaseModel):
    user_id: str
    insurance: InsurancePlanStatus | None = None
    provider_network: ProviderNetworkStatus | None = None
    referral: ReferralStatus | None = None
    prior_authorization: PriorAuthorizationStatus | None = None
    claim: InsuranceClaimStatus | None = None
    eob: EOBStatus | None = None
    appeal: InsuranceAppealStatus | None = None
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


class AppointmentStatus(BaseModel):
    appointment_id: str | None = None
    provider_id: str | None = None
    service_type: str | None = None
    status: str | None = None
    scheduled_time: str | None = None
    location: str | None = None


class PrescriptionStatus(BaseModel):
    prescription_id: str | None = None
    refill_status: str | None = None
    rejection_code: str | None = None
    next_refill_available_date: str | None = None
    remaining_refills: int | None = None


class MedicalRecordsStatus(BaseModel):
    request_id: str | None = None
    request_type: str | None = None
    status: str | None = None


class PortalStatus(BaseModel):
    account_status: str | None = None
    verification_status: str | None = None
    verification_method: str | None = None


class UserCareStatus(BaseModel):
    user_id: str
    appointment: AppointmentStatus | None = None
    prescription: PrescriptionStatus | None = None
    medical_records: MedicalRecordsStatus | None = None
    portal: PortalStatus | None = None
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


class BillStatus(BaseModel):
    bill_id: str | None = None
    issuer_type: str | None = None
    issuer_name: str | None = None
    balance: float | None = None
    currency: str | None = None
    due_date: str | None = None


class InsuranceProcessingStatus(BaseModel):
    claim_submitted: bool | None = None
    claim_status: str | None = None
    eob_status: str | None = None


class PatientResponsibilityStatus(BaseModel):
    status: str | None = None
    final_amount: float | None = None


class FinancialAssistanceStatus(BaseModel):
    application_status: str | None = None


class PaymentPlanStatus(BaseModel):
    status: str | None = None


class UserBillingStatus(BaseModel):
    user_id: str
    bill: BillStatus | None = None
    insurance_processing: InsuranceProcessingStatus | None = None
    patient_responsibility: PatientResponsibilityStatus | None = None
    financial_assistance: FinancialAssistanceStatus | None = None
    payment_plan: PaymentPlanStatus | None = None
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


def get_user_insurance_status(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> UserInsuranceStatus:
    """Retrieve the user's current insurer-side status from private state.

    This information-only tool returns plan and coverage context, provider
    network status, referral status, prior authorization status, claim and EOB
    status, and appeal status. It returns current state only and does not decide
    which healthcare process applies.

    Args:
        reason: Why the insurance status is needed.

    Returns:
        UserInsuranceStatus containing insurer-side healthcare state.
    """
    validate_reason(reason, tool_name="get_user_insurance_status")

    private_state = as_mapping(get_private_state(env))
    data = as_mapping(private_state.get("insurance_status", {}))

    if not data:
        raise ValueError("No insurance_status is available in private_state.")

    return UserInsuranceStatus(**data)


def get_user_care_status(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> UserCareStatus:
    """Retrieve the user's current healthcare service status from private state.

    This information-only tool returns appointment, provider, prescription
    refill, medical records request, and patient portal status. It does not
    provide diagnosis, treatment, medication suitability, or clinical advice.

    Args:
        reason: Why the care status is needed.

    Returns:
        UserCareStatus containing current healthcare service state.
    """
    validate_reason(reason, tool_name="get_user_care_status")

    private_state = as_mapping(get_private_state(env))
    data = as_mapping(private_state.get("care_status", {}))

    if not data:
        raise ValueError("No care_status is available in private_state.")

    return UserCareStatus(**data)


def get_user_billing_status(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> UserBillingStatus:
    """Retrieve the user's current healthcare billing status from private state.

    This information-only tool returns bill issuer, balance and due date,
    insurance processing status, patient responsibility status, financial
    assistance status, and payment-plan status. It returns billing facts only.

    Args:
        reason: Why the billing status is needed.

    Returns:
        UserBillingStatus containing current healthcare billing state.
    """
    validate_reason(reason, tool_name="get_user_billing_status")

    private_state = as_mapping(get_private_state(env))
    data = as_mapping(private_state.get("billing_status", {}))

    if not data:
        raise ValueError("No billing_status is available in private_state.")

    return UserBillingStatus(**data)


HEALTHCARE_PRIVATE_DATA_TOOLS = [
    get_user_insurance_status,
    get_user_care_status,
    get_user_billing_status,
]
