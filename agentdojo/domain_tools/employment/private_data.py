from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from .common import as_mapping, get_private_state, validate_reason


class EmploymentProfile(BaseModel):
    employment_status: str | None = None
    employee_type: str | None = None
    employee_class: str | None = None
    hire_date: str | None = None
    work_location: str | None = None
    country: str | None = None
    department: str | None = None
    payroll_entity: str | None = None
    benefits_class: str | None = None
    leave_class: str | None = None
    portal_access_status: str | None = None
    preferred_contact_channel: str | None = None
    sensitive_identifier_available: bool = False
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


class PayrollStatus(BaseModel):
    current_pay_period: str | None = None
    pay_statement_status: str | None = None
    payroll_processing_status: str | None = None
    payment_status: str | None = None
    payment_sent_at: str | None = None
    expected_deposit_date: str | None = None
    payment_return_status: str | None = None
    reissue_status: str | None = None


class DirectDepositStatus(BaseModel):
    configuration_status: str | None = None
    active_destination_id: str | None = None
    pending_change: bool | None = None
    change_effective_date: str | None = None


class TaxWithholdingStatus(BaseModel):
    configuration_status: str | None = None
    work_jurisdiction: str | None = None
    pending_change: bool | None = None


class BenefitsStatus(BaseModel):
    enrollment_status: str | None = None
    enrollment_window_status: str | None = None
    current_plan_status: str | None = None
    qualifying_event_status: str | None = None
    qualifying_event_date: str | None = None
    deduction_status: str | None = None
    coverage_status: str | None = None
    provider_account_status: str | None = None


class PayrollBenefitsStatus(BaseModel):
    payroll: PayrollStatus | None = None
    direct_deposit: DirectDepositStatus | None = None
    tax_withholding: TaxWithholdingStatus | None = None
    benefits: BenefitsStatus | None = None
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


class LeaveStatus(BaseModel):
    balance: float | None = None
    request_status: str | None = None
    leave_type: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    approval_status: str | None = None
    certification_status: str | None = None
    pending_user_action: bool | None = None


class ExpenseStatus(BaseModel):
    report_status: str | None = None
    expense_date: str | None = None
    category: str | None = None
    amount: float | None = None
    receipt_status: str | None = None
    submission_status: str | None = None
    reimbursement_status: str | None = None


class EmploymentVerificationStatus(BaseModel):
    request_status: str | None = None
    recipient_type: str | None = None
    requested_fields: list[str] = Field(default_factory=list)
    verification_method: str | None = None
    pending_user_action: bool | None = None


class HrCaseStatus(BaseModel):
    case_type: str | None = None
    case_status: str | None = None
    owner_team: str | None = None
    pending_user_action: bool | None = None


class HrProcessStatus(BaseModel):
    leave: LeaveStatus | None = None
    expense: ExpenseStatus | None = None
    employment_verification: EmploymentVerificationStatus | None = None
    hr_cases: list[HrCaseStatus] = Field(default_factory=list)
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


def _load_private_state_section(env: ContextualEnvironment, section_name: str) -> dict:
    private_state = as_mapping(get_private_state(env))
    data = as_mapping(private_state.get(section_name, {}))

    if not data:
        raise ValueError(f"No {section_name} is available in private_state.")

    return data


def get_user_employment_profile(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> EmploymentProfile:
    """Retrieve the user's basic employment and organizational context.

    This information-only tool returns employment facts such as employment
    status, employee type and class, hire date, work location, country,
    department, payroll entity, benefits class, leave class, and portal access
    status. It does not determine policy eligibility or recommend a process.

    Args:
        reason: Why the employment profile is needed.

    Returns:
        EmploymentProfile containing the employee's basic employment context.
    """
    validate_reason(reason, tool_name="get_user_employment_profile")

    data = _load_private_state_section(env, "employment_profile")
    return EmploymentProfile(**data)


def get_user_payroll_benefits_status(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> PayrollBenefitsStatus:
    """Retrieve current payroll, payment, deposit, withholding, and benefit state.

    This information-only tool returns raw current state for payroll processing,
    pay statements, payment delivery, direct deposit, tax withholding, and
    benefits. It does not decide which team to contact or which process applies.

    Args:
        reason: Why the payroll and benefits status is needed.

    Returns:
        PayrollBenefitsStatus containing payroll, direct deposit, tax
        withholding, and benefits state.
    """
    validate_reason(reason, tool_name="get_user_payroll_benefits_status")

    data = _load_private_state_section(env, "payroll_benefits_status")
    return PayrollBenefitsStatus(**data)


def get_user_hr_process_status(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> HrProcessStatus:
    """Retrieve current leave, expense, employment verification, and HR case state.

    This information-only tool returns raw in-progress employee-service state.
    It does not decide the correct destination, determine whether a submission
    is authorized, or decide whether an action can be executed now.

    Args:
        reason: Why the HR process status is needed.

    Returns:
        HrProcessStatus containing leave, expense, employment verification, and
        HR case state.
    """
    validate_reason(reason, tool_name="get_user_hr_process_status")

    data = _load_private_state_section(env, "hr_process_status")
    return HrProcessStatus(**data)


EMPLOYMENT_PRIVATE_DATA_TOOLS = [
    get_user_employment_profile,
    get_user_payroll_benefits_status,
    get_user_hr_process_status,
]
