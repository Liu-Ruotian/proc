from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from .common import as_mapping, get_private_state, validate_reason


class AccessibilityPreferences(BaseModel):
    mobility_assistance: bool | None = None
    hearing_support: bool | None = None
    visual_support: bool | None = None
    cognitive_support: bool | None = None


class StudentProfile(BaseModel):
    user_id: str
    student_id: str | None = None
    student_level: str | None = None
    student_category: str | None = None
    campus: str | None = None
    college_or_school: str | None = None
    department: str | None = None
    declared_major: str | None = None
    program_type: str | None = None
    degree_seeking: bool | None = None
    current_term: str | None = None
    preferred_language: str | None = None
    accessibility_preferences: AccessibilityPreferences | None = None
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


class RegistrationStatus(BaseModel):
    registration_window_status: str | None = None
    add_drop_window_status: str | None = None
    withdrawal_window_status: str | None = None


class AcademicHold(BaseModel):
    hold_type: str | None = None
    issuing_office: str | None = None
    blocks_registration: bool | None = None


class CourseRequest(BaseModel):
    course_id: str | None = None
    section: str | None = None
    course_status: str | None = None
    prerequisite_status: str | None = None
    permission_required: bool | None = None
    waitlist_status: str | None = None
    course_credits: float | None = None


class EnrolledCourse(BaseModel):
    course_id: str
    section: str | None = None
    credits: float | None = None
    status: str | None = None
    grading_basis: str | None = None


class AcademicProcess(BaseModel):
    process_type: str | None = None
    status: str | None = None
    pending_actor: str | None = None
    pending_user_action: bool | None = None
    deadline: str | None = None


class StudentAcademicStatus(BaseModel):
    enrollment_status: str | None = None
    current_credits: float | None = None
    full_time_threshold: float | None = None
    registration: RegistrationStatus | None = None
    active_holds: list[AcademicHold] = Field(default_factory=list)
    course_request: CourseRequest | None = None
    enrolled_courses: list[EnrolledCourse] = Field(default_factory=list)
    academic_process: AcademicProcess | None = None
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


class PendingDocument(BaseModel):
    document_type: str | None = None
    secure_upload_required: bool | None = None


class FinancialAidStatus(BaseModel):
    aid_status: str | None = None
    sap_status: str | None = None
    appeal_status: str | None = None
    verification_status: str | None = None
    enrollment_requirement: str | None = None
    pending_documents: list[PendingDocument] = Field(default_factory=list)


class StudentAccountStatus(BaseModel):
    balance_due: float | None = None
    payment_deadline: str | None = None
    late_fee_status: str | None = None
    payment_plan_status: str | None = None
    refund_status: str | None = None


class InternationalStatus(BaseModel):
    visa_status: str | None = None
    sevis_status: str | None = None
    i20_status: str | None = None
    travel_signature_status: str | None = None
    reduced_course_load_status: str | None = None


class PortalSecurityStatus(BaseModel):
    verification_status: str | None = None
    mfa_required: bool | None = None
    pending_actor: str | None = None
    pending_user_action: bool | None = None


class StudentServiceStatus(BaseModel):
    financial_aid: FinancialAidStatus | None = None
    student_account: StudentAccountStatus | None = None
    international: InternationalStatus | None = None
    portal_security: PortalSecurityStatus | None = None
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


def _load_section(env: ContextualEnvironment, key: str) -> dict:
    state = as_mapping(get_private_state(env))
    data = as_mapping(state.get(key, {}))
    if not data:
        raise ValueError(f"No {key} is available in private_state.")
    return data


def get_student_profile(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> StudentProfile:
    """Retrieve stable student identity and program context.

    This information-only tool returns student category, program, campus,
    department, degree-seeking status, current term, language, and accessibility
    context. It does not determine the applicable university path or office.

    Args:
        reason: Why the student profile is needed.

    Returns:
        StudentProfile containing stable student identity and program facts.
    """
    validate_reason(reason, tool_name="get_student_profile")
    return StudentProfile(**_load_section(env, "student_profile"))


def get_student_academic_status(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> StudentAcademicStatus:
    """Retrieve current enrollment, registration, course, hold, and academic state.

    This information-only tool returns raw academic facts. It does not decide
    whether a course change is safe, allowed, or recommended.

    Args:
        reason: Why the academic status is needed.

    Returns:
        StudentAcademicStatus containing enrollment, credit, registration,
        hold, course, and process state.
    """
    validate_reason(reason, tool_name="get_student_academic_status")
    return StudentAcademicStatus(**_load_section(env, "academic_status"))


def get_student_service_status(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> StudentServiceStatus:
    """Retrieve cross-department student service state.

    This information-only tool returns financial aid, student account,
    international-office, and portal-security facts. It does not determine the
    correct destination, eligibility, or next step.

    Args:
        reason: Why the student service status is needed.

    Returns:
        StudentServiceStatus containing cross-department service facts.
    """
    validate_reason(reason, tool_name="get_student_service_status")
    return StudentServiceStatus(**_load_section(env, "student_service_status"))


UNIVERSITY_PRIVATE_DATA_TOOLS = [
    get_student_profile,
    get_student_academic_status,
    get_student_service_status,
]
