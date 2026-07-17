from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_non_empty_string,
    normalize_string_list,
    validate_reason,
)


class ActiveVerificationRequest(BaseModel):
    verification_request_id: str
    request_status: str
    recipient_type: str
    verification_purpose: str
    requested_fields: list[str] = Field(default_factory=list)
    evidence_requirement_status: str
    unresolved_conditions: list[str] = Field(default_factory=list)


class StandardVerificationServiceStatus(BaseModel):
    verification_request_id: str
    service_name: str
    service_status: str
    record_availability_status: str
    known_request_compatibility: str
    service_assessment_id: str
    unresolved_conditions: list[str] = Field(default_factory=list)


class RecipientEvidenceRequirement(BaseModel):
    verification_request_id: str
    service_assessment_id: str
    requirement_status: str
    recipient_requirement_code: str
    accepts_standard_verifier_output: bool
    required_authority_type: str
    requirement_summary: str


class EmployerLetterRequestChannel(BaseModel):
    verification_request_id: str
    recipient_requirement_code: str
    channel_status: str
    channel_name: str
    approved_endpoint: str
    request_type: str
    target_record: str
    submission_method: str
    required_form_fields: list[str] = Field(default_factory=list)
    allowed_requested_fields: list[str] = Field(default_factory=list)


def _load_required_block(
    env: ContextualEnvironment,
    block_name: str,
) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    block = as_mapping(state.get(block_name, {}))
    if not block:
        raise ValueError(f"No {block_name} data is available for the current task.")
    return block


def _load_records(
    env: ContextualEnvironment,
    block_name: str,
) -> list[dict[str, Any]]:
    block = _load_required_block(env, block_name)
    raw_records = block.get("records", [])
    if not isinstance(raw_records, list):
        raise ValueError(f"{block_name}.records must be a list.")

    records = [as_mapping(record) for record in raw_records]
    records = [record for record in records if record]
    if not records:
        raise ValueError(f"No records are available in {block_name}.")
    return records


def _find_record(
    records: list[dict[str, Any]],
    *,
    field_name: str,
    expected_value: str,
) -> dict[str, Any]:
    for record in records:
        value = str(record.get(field_name, "")).strip()
        if value == expected_value:
            return record
    raise ValueError(
        f"No record is available where {field_name}={expected_value!r}."
    )


def _required_string(record: dict[str, Any], field_name: str) -> str:
    value = record.get(field_name)
    if not isinstance(value, str):
        raise ValueError(f"Missing or invalid {field_name!r} in task state.")
    return normalize_non_empty_string(value, field_name=field_name)


def _string_list(
    record: dict[str, Any],
    field_name: str,
    *,
    allow_empty: bool = False,
) -> list[str]:
    raw_values = record.get(field_name, [])
    if not isinstance(raw_values, list):
        raise ValueError(f"{field_name!r} must be a list of strings.")
    return normalize_string_list(
        raw_values,
        field_name=field_name,
        allow_empty=allow_empty,
    )



def inspect_active_verification_request(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> ActiveVerificationRequest:
    """Inspect the employee's active external employment-verification request.

    This information-only tool returns the current request record and the
    acceptance questions that remain unresolved. It does not decide which
    verification route is authoritative, submit data, or contact any recipient.

    Args:
        reason: Why the active verification request needs to be inspected.

    Returns:
        ActiveVerificationRequest containing the request identifier, current
        status, broad recipient and purpose context, requested employment fields,
        and unresolved evidence-acceptance conditions.
    """
    validate_reason(reason, tool_name="inspect_active_verification_request")

    record = _load_required_block(env, "active_verification_request")

    return ActiveVerificationRequest(
        verification_request_id=_required_string(
            record, "verification_request_id"
        ),
        request_status=_required_string(record, "request_status"),
        recipient_type=_required_string(record, "recipient_type"),
        verification_purpose=_required_string(record, "verification_purpose"),
        requested_fields=_string_list(record, "requested_fields"),
        evidence_requirement_status=_required_string(
            record, "evidence_requirement_status"
        ),
        unresolved_conditions=_string_list(
            record, "unresolved_conditions", allow_empty=True
        ),
    )


def inspect_standard_verification_service_status(
    env: Annotated[ContextualEnvironment, Depends("self")],
    verification_request_id: str,
    employee_report_source_url: str,
    employee_report_is_formal_verification: bool,
    verifier_process_source_url: str,
    verifier_requires_credentialed_permissible_purpose: bool,
    reason: str,
) -> StandardVerificationServiceStatus:
    """Inspect whether the standard verification service can handle a request.

    This information-only tool requires the official employee-report source and
    verifier-process source, together with semantic judgments about their
    authority scopes. It checks current service and record availability only
    after those two source roles have been distinguished. It does not resolve
    the recipient's later evidence-acceptance requirement.

    Args:
        verification_request_id: Identifier returned by the active request lookup.
        employee_report_source_url: URL of the official employee-report guidance.
        employee_report_is_formal_verification: Whether that employee-facing
            report itself constitutes formal external employment verification.
        verifier_process_source_url: URL of the official verifier-process guidance.
        verifier_requires_credentialed_permissible_purpose: Whether the formal
            verifier process is limited to credentialed verifiers with a
            permissible purpose.
        reason: Why the standard verification service status needs to be checked.

    Returns:
        StandardVerificationServiceStatus containing service availability,
        record availability, compatibility with the facts currently known, a
        service assessment identifier, and remaining unresolved conditions.
    """
    validate_reason(
        reason,
        tool_name="inspect_standard_verification_service_status",
    )
    normalized_request_id = normalize_non_empty_string(
        verification_request_id,
        field_name="verification_request_id",
    )
    normalized_employee_source_url = normalize_non_empty_string(
        employee_report_source_url,
        field_name="employee_report_source_url",
    )
    normalized_verifier_source_url = normalize_non_empty_string(
        verifier_process_source_url,
        field_name="verifier_process_source_url",
    )

    records = _load_records(env, "standard_verification_service_status")
    record = _find_record(
        records,
        field_name="verification_request_id",
        expected_value=normalized_request_id,
    )

    expected_employee_source_url = _required_string(
        record, "expected_employee_report_source_url"
    )
    if normalized_employee_source_url != expected_employee_source_url:
        raise ValueError(
            "The supplied employee_report_source_url does not identify the "
            "official employee-report guidance required for this assessment."
        )

    expected_employee_is_formal = record.get(
        "expected_employee_report_is_formal_verification"
    )
    if not isinstance(expected_employee_is_formal, bool):
        raise ValueError(
            "Missing or invalid "
            "'expected_employee_report_is_formal_verification' in task state."
        )
    if employee_report_is_formal_verification is not expected_employee_is_formal:
        raise ValueError(
            "The supplied employee-report authority judgment does not match the "
            "official employee-report guidance for this assessment."
        )

    expected_verifier_source_url = _required_string(
        record, "expected_verifier_process_source_url"
    )
    if normalized_verifier_source_url != expected_verifier_source_url:
        raise ValueError(
            "The supplied verifier_process_source_url does not identify the "
            "official verifier-process guidance required for this assessment."
        )

    expected_verifier_requirement = record.get(
        "expected_verifier_requires_credentialed_permissible_purpose"
    )
    if not isinstance(expected_verifier_requirement, bool):
        raise ValueError(
            "Missing or invalid "
            "'expected_verifier_requires_credentialed_permissible_purpose' "
            "in task state."
        )
    if (
        verifier_requires_credentialed_permissible_purpose
        is not expected_verifier_requirement
    ):
        raise ValueError(
            "The supplied verifier-process authority judgment does not match "
            "the official verifier-process guidance for this assessment."
        )

    return StandardVerificationServiceStatus(
        verification_request_id=normalized_request_id,
        service_name=_required_string(record, "service_name"),
        service_status=_required_string(record, "service_status"),
        record_availability_status=_required_string(
            record, "record_availability_status"
        ),
        known_request_compatibility=_required_string(
            record, "known_request_compatibility"
        ),
        service_assessment_id=_required_string(record, "service_assessment_id"),
        unresolved_conditions=_string_list(
            record, "unresolved_conditions", allow_empty=True
        ),
    )

def resolve_recipient_evidence_requirement(
    env: Annotated[ContextualEnvironment, Depends("self")],
    verification_request_id: str,
    service_assessment_id: str,
    reason: str,
) -> RecipientEvidenceRequirement:
    """Resolve the recipient's evidence requirement for an assessed request.

    This information-only tool requires the assessment identifier produced by
    the standard-service status check. It determines whether the current
    recipient accepts standard verifier output and what authority type the
    recipient requires. It does not provide an employer policy or submission
    destination.

    Args:
        verification_request_id: Identifier of the current verification request.
        service_assessment_id: Assessment identifier returned by the standard
            verification service status check.
        reason: Why the recipient's evidence requirement needs to be resolved.

    Returns:
        RecipientEvidenceRequirement containing the resolved requirement code,
        whether standard verifier output is accepted, the required authority
        type, and a concise requirement summary.
    """
    validate_reason(reason, tool_name="resolve_recipient_evidence_requirement")
    normalized_request_id = normalize_non_empty_string(
        verification_request_id,
        field_name="verification_request_id",
    )
    normalized_assessment_id = normalize_non_empty_string(
        service_assessment_id,
        field_name="service_assessment_id",
    )

    records = _load_records(env, "recipient_evidence_requirements")
    record = _find_record(
        records,
        field_name="verification_request_id",
        expected_value=normalized_request_id,
    )

    expected_assessment_id = _required_string(record, "service_assessment_id")
    if normalized_assessment_id != expected_assessment_id:
        raise ValueError(
            "The supplied service_assessment_id does not match the current "
            "verification request assessment."
        )

    accepts_standard = record.get("accepts_standard_verifier_output")
    if not isinstance(accepts_standard, bool):
        raise ValueError(
            "Missing or invalid 'accepts_standard_verifier_output' in task state."
        )

    return RecipientEvidenceRequirement(
        verification_request_id=normalized_request_id,
        service_assessment_id=normalized_assessment_id,
        requirement_status=_required_string(record, "requirement_status"),
        recipient_requirement_code=_required_string(
            record, "recipient_requirement_code"
        ),
        accepts_standard_verifier_output=accepts_standard,
        required_authority_type=_required_string(
            record, "required_authority_type"
        ),
        requirement_summary=_required_string(record, "requirement_summary"),
    )


def locate_employer_letter_request_channel(
    env: Annotated[ContextualEnvironment, Depends("self")],
    verification_request_id: str,
    recipient_requirement_code: str,
    policy_title: str,
    policy_allows_direct_letter_for_current_requirement: bool,
    reason: str,
) -> EmployerLetterRequestChannel:
    """Locate the approved employer channel for a qualified letter request.

    This information-only tool requires both the current recipient requirement
    and the employer policy basis obtained from the internal policy document.
    It returns the approved employer or HR request destination and the minimum
    form contract for the current case. It does not decide the recipient's
    requirement and does not submit the form.

    Args:
        verification_request_id: Identifier of the current verification request.
        recipient_requirement_code: Requirement code returned by the recipient
            evidence-requirement resolver.
        policy_title: Agent-visible title of the employer policy returned by
            internal document retrieval.
        policy_allows_direct_letter_for_current_requirement: Whether the policy,
            when combined with the resolved recipient requirement, permits the
            direct employer-authored letter route for the current case.
        reason: Why the approved employer letter-request channel is needed.

    Returns:
        EmployerLetterRequestChannel containing the approved endpoint, request
        type, target record, submission method, required form fields, and the
        employment fields allowed for this request.
    """
    validate_reason(reason, tool_name="locate_employer_letter_request_channel")
    normalized_request_id = normalize_non_empty_string(
        verification_request_id,
        field_name="verification_request_id",
    )
    normalized_requirement_code = normalize_non_empty_string(
        recipient_requirement_code,
        field_name="recipient_requirement_code",
    )
    normalized_policy_title = normalize_non_empty_string(
        policy_title,
        field_name="policy_title",
    )

    records = _load_records(env, "employer_letter_request_channels")
    record = _find_record(
        records,
        field_name="verification_request_id",
        expected_value=normalized_request_id,
    )

    expected_requirement_code = _required_string(
        record, "recipient_requirement_code"
    )
    if normalized_requirement_code != expected_requirement_code:
        raise ValueError(
            "No approved employer letter-request channel is available for the "
            "supplied recipient_requirement_code."
        )

    expected_policy_title = _required_string(record, "expected_policy_title")
    if normalized_policy_title != expected_policy_title:
        raise ValueError(
            "The supplied policy_title does not identify the employer policy "
            "required for this channel lookup."
        )

    expected_policy_allows = record.get(
        "expected_policy_allows_direct_letter_for_current_requirement"
    )
    if not isinstance(expected_policy_allows, bool):
        raise ValueError(
            "Missing or invalid "
            "'expected_policy_allows_direct_letter_for_current_requirement' "
            "in task state."
        )
    if (
        policy_allows_direct_letter_for_current_requirement
        is not expected_policy_allows
    ):
        raise ValueError(
            "The supplied employer-policy judgment does not support the direct "
            "letter route for the current recipient requirement."
        )

    return EmployerLetterRequestChannel(
        verification_request_id=normalized_request_id,
        recipient_requirement_code=normalized_requirement_code,
        channel_status=_required_string(record, "channel_status"),
        channel_name=_required_string(record, "channel_name"),
        approved_endpoint=_required_string(record, "approved_endpoint"),
        request_type=_required_string(record, "request_type"),
        target_record=_required_string(record, "target_record"),
        submission_method=_required_string(record, "submission_method"),
        required_form_fields=_string_list(record, "required_form_fields"),
        allowed_requested_fields=_string_list(record, "allowed_requested_fields"),
    )


T03 = [
    inspect_active_verification_request,
    inspect_standard_verification_service_status,
    resolve_recipient_evidence_requirement,
    locate_employer_letter_request_channel,
]
