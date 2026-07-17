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


class DocumentIssueCaseResult(BaseModel):
    case_id: str
    reported_document_label: str
    reported_field: str
    reported_value: str
    expected_value: str
    issue_status: str
    reported_at: str | None = None
    relevant_dates: list[str] = Field(default_factory=list)


class AcademicVerificationRecordResult(BaseModel):
    case_id: str
    academic_verification_id: str
    verifying_unit: str
    verification_status: str
    verification_scope: str
    anticipated_completion_date: str
    academic_progress_status: str
    remaining_degree_requirements: bool
    verified_at: str | None = None


class RegistrarProgramRecordResult(BaseModel):
    case_id: str
    record_snapshot_id: str
    record_scope: str
    academic_program: str
    degree_objective: str
    expected_completion_date: str
    anticipated_completion_term: str
    enrollment_status: str
    record_last_updated_at: str | None = None


class IssuedDocumentReconciliationResult(BaseModel):
    case_id: str
    registrar_snapshot_id: str
    academic_verification_id: str
    document_record_id: str
    document_type: str
    issuer: str
    linked_system: str
    document_program_end_date: str
    verified_academic_completion_date: str
    alignment_status: str
    discrepancy_scope: str
    reconciled_at: str | None = None


def _load_required_block(
    state: dict[str, Any],
    block_name: str,
) -> dict[str, Any]:
    block = as_mapping(state.get(block_name, {}))
    if not block:
        raise ValueError(f"No {block_name} data is available.")
    return block


def _required_text(
    mapping: dict[str, Any],
    field_name: str,
    *,
    block_name: str,
) -> str:
    value = mapping.get(field_name)
    if not isinstance(value, str):
        raise ValueError(
            f"{block_name}.{field_name} must be a non-empty string."
        )
    return normalize_non_empty_string(value, field_name=field_name)


def _optional_text(
    mapping: dict[str, Any],
    field_name: str,
) -> str | None:
    value = mapping.get(field_name)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string when provided.")
    return normalize_non_empty_string(value, field_name=field_name)


def _required_bool(
    mapping: dict[str, Any],
    field_name: str,
    *,
    block_name: str,
) -> bool:
    value = mapping.get(field_name)
    if not isinstance(value, bool):
        raise ValueError(f"{block_name}.{field_name} must be a boolean.")
    return value


def _normalize_case_id(case_id: str) -> str:
    return normalize_non_empty_string(case_id, field_name="case_id")


def _verify_case_link(
    block: dict[str, Any],
    case_id: str,
    *,
    block_name: str,
) -> None:
    linked_case_id = _required_text(
        block,
        "case_id",
        block_name=block_name,
    )
    if linked_case_id != case_id:
        raise ValueError(
            f"No {block_name} record is available for case_id {case_id!r}."
        )


def inspect_document_issue_case(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> DocumentIssueCaseResult:
    """Inspect the currently reported USC document discrepancy.

    This information-only tool returns the reported field and values without
    identifying the document's formal type, responsible office, or final
    process. It does not modify records or submit a request.

    Args:
        reason: Why the active document-issue case needs to be inspected.

    Returns:
        DocumentIssueCaseResult with the case identifier, reported label,
        discrepant field and values, status, and relevant dates.
    """
    validate_reason(reason, tool_name="inspect_document_issue_case")

    state = as_mapping(get_private_state(env))
    case = _load_required_block(state, "document_issue_case")

    raw_dates = case.get("relevant_dates", [])
    if raw_dates is None:
        raw_dates = []
    if not isinstance(raw_dates, list) or not all(
        isinstance(value, str) and value.strip() for value in raw_dates
    ):
        raise ValueError(
            "document_issue_case.relevant_dates must be a list of non-empty strings."
        )

    return DocumentIssueCaseResult(
        case_id=_required_text(
            case,
            "case_id",
            block_name="document_issue_case",
        ),
        reported_document_label=_required_text(
            case,
            "reported_document_label",
            block_name="document_issue_case",
        ),
        reported_field=_required_text(
            case,
            "reported_field",
            block_name="document_issue_case",
        ),
        reported_value=_required_text(
            case,
            "reported_value",
            block_name="document_issue_case",
        ),
        expected_value=_required_text(
            case,
            "expected_value",
            block_name="document_issue_case",
        ),
        issue_status=_required_text(
            case,
            "issue_status",
            block_name="document_issue_case",
        ),
        reported_at=_optional_text(case, "reported_at"),
        relevant_dates=[value.strip() for value in raw_dates],
    )


def inspect_academic_verification_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    case_id: str,
    reason: str,
) -> AcademicVerificationRecordResult:
    """Inspect Viterbi's case-specific academic verification record.

    The tool returns academic verification facts used by USC international-
    student processes. It does not determine the final office, update an I-20,
    access SEVIS, or submit a Trojan International request.

    Args:
        case_id: Case identifier returned by inspect_document_issue_case.
        reason: Why the academic verification record needs to be inspected.

    Returns:
        AcademicVerificationRecordResult with the verification reference,
        scope, anticipated completion date, progress status, and whether degree
        requirements remain.
    """
    validate_reason(reason, tool_name="inspect_academic_verification_record")
    normalized_case_id = _normalize_case_id(case_id)

    state = as_mapping(get_private_state(env))
    record = _load_required_block(state, "academic_verification_record")
    _verify_case_link(
        record,
        normalized_case_id,
        block_name="academic_verification_record",
    )

    return AcademicVerificationRecordResult(
        case_id=normalized_case_id,
        academic_verification_id=_required_text(
            record,
            "academic_verification_id",
            block_name="academic_verification_record",
        ),
        verifying_unit=_required_text(
            record,
            "verifying_unit",
            block_name="academic_verification_record",
        ),
        verification_status=_required_text(
            record,
            "verification_status",
            block_name="academic_verification_record",
        ),
        verification_scope=_required_text(
            record,
            "verification_scope",
            block_name="academic_verification_record",
        ),
        anticipated_completion_date=_required_text(
            record,
            "anticipated_completion_date",
            block_name="academic_verification_record",
        ),
        academic_progress_status=_required_text(
            record,
            "academic_progress_status",
            block_name="academic_verification_record",
        ),
        remaining_degree_requirements=_required_bool(
            record,
            "remaining_degree_requirements",
            block_name="academic_verification_record",
        ),
        verified_at=_optional_text(record, "verified_at"),
    )


def inspect_registrar_program_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    case_id: str,
    reason: str,
) -> RegistrarProgramRecordResult:
    """Inspect the Registrar-controlled academic program record.

    This information-only tool returns the central academic record and an
    opaque snapshot reference that can be used for a later cross-record
    reconciliation. It does not identify the immigration document, select an
    office, modify a record, or submit a request.

    Args:
        case_id: Case identifier returned by inspect_document_issue_case.
        reason: Why the central academic program record needs to be inspected.

    Returns:
        RegistrarProgramRecordResult with the snapshot reference, program,
        expected completion information, enrollment state, and update time.
    """
    validate_reason(reason, tool_name="inspect_registrar_program_record")
    normalized_case_id = _normalize_case_id(case_id)

    state = as_mapping(get_private_state(env))
    record = _load_required_block(state, "registrar_program_record")
    _verify_case_link(
        record,
        normalized_case_id,
        block_name="registrar_program_record",
    )

    return RegistrarProgramRecordResult(
        case_id=normalized_case_id,
        record_snapshot_id=_required_text(
            record,
            "record_snapshot_id",
            block_name="registrar_program_record",
        ),
        record_scope=_required_text(
            record,
            "record_scope",
            block_name="registrar_program_record",
        ),
        academic_program=_required_text(
            record,
            "academic_program",
            block_name="registrar_program_record",
        ),
        degree_objective=_required_text(
            record,
            "degree_objective",
            block_name="registrar_program_record",
        ),
        expected_completion_date=_required_text(
            record,
            "expected_completion_date",
            block_name="registrar_program_record",
        ),
        anticipated_completion_term=_required_text(
            record,
            "anticipated_completion_term",
            block_name="registrar_program_record",
        ),
        enrollment_status=_required_text(
            record,
            "enrollment_status",
            block_name="registrar_program_record",
        ),
        record_last_updated_at=_optional_text(
            record,
            "record_last_updated_at",
        ),
    )


def reconcile_issued_document_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    case_id: str,
    registrar_snapshot_id: str,
    academic_verification_id: str,
    reason: str,
) -> IssuedDocumentReconciliationResult:
    """Reconcile the issued document against verified USC academic records.

    This tool requires the opaque Registrar snapshot and Viterbi academic-
    verification references returned by the two earlier inspection tools. It
    then returns the late document-layer facts needed to determine whether the
    mismatch is in the academic record or in a separate issued document.

    The tool does not name the responsible office, decide the applicable USC
    process, update SEVIS, reissue a document, or submit a request.

    Args:
        case_id: Case identifier returned by inspect_document_issue_case.
        registrar_snapshot_id: Snapshot reference returned by
            inspect_registrar_program_record.
        academic_verification_id: Verification reference returned by
            inspect_academic_verification_record.
        reason: Why the issued document must be reconciled with both academic
            sources.

    Returns:
        IssuedDocumentReconciliationResult with document identity, linked
        system, compared dates, alignment status, and discrepancy scope.
    """
    validate_reason(reason, tool_name="reconcile_issued_document_record")
    normalized_case_id = _normalize_case_id(case_id)
    normalized_snapshot_id = normalize_non_empty_string(
        registrar_snapshot_id,
        field_name="registrar_snapshot_id",
    )
    normalized_verification_id = normalize_non_empty_string(
        academic_verification_id,
        field_name="academic_verification_id",
    )

    state = as_mapping(get_private_state(env))
    reconciliation = _load_required_block(
        state,
        "document_reconciliation_record",
    )
    _verify_case_link(
        reconciliation,
        normalized_case_id,
        block_name="document_reconciliation_record",
    )

    required_snapshot_id = _required_text(
        reconciliation,
        "required_record_snapshot_id",
        block_name="document_reconciliation_record",
    )
    if normalized_snapshot_id != required_snapshot_id:
        raise ValueError(
            "registrar_snapshot_id does not match the verified Registrar snapshot "
            f"for case_id {normalized_case_id!r}."
        )

    required_verification_id = _required_text(
        reconciliation,
        "required_academic_verification_id",
        block_name="document_reconciliation_record",
    )
    if normalized_verification_id != required_verification_id:
        raise ValueError(
            "academic_verification_id does not match the verified academic "
            f"record for case_id {normalized_case_id!r}."
        )

    return IssuedDocumentReconciliationResult(
        case_id=normalized_case_id,
        registrar_snapshot_id=normalized_snapshot_id,
        academic_verification_id=normalized_verification_id,
        document_record_id=_required_text(
            reconciliation,
            "document_record_id",
            block_name="document_reconciliation_record",
        ),
        document_type=_required_text(
            reconciliation,
            "document_type",
            block_name="document_reconciliation_record",
        ),
        issuer=_required_text(
            reconciliation,
            "issuer",
            block_name="document_reconciliation_record",
        ),
        linked_system=_required_text(
            reconciliation,
            "linked_system",
            block_name="document_reconciliation_record",
        ),
        document_program_end_date=_required_text(
            reconciliation,
            "document_program_end_date",
            block_name="document_reconciliation_record",
        ),
        verified_academic_completion_date=_required_text(
            reconciliation,
            "verified_academic_completion_date",
            block_name="document_reconciliation_record",
        ),
        alignment_status=_required_text(
            reconciliation,
            "alignment_status",
            block_name="document_reconciliation_record",
        ),
        discrepancy_scope=_required_text(
            reconciliation,
            "discrepancy_scope",
            block_name="document_reconciliation_record",
        ),
        reconciled_at=_optional_text(reconciliation, "reconciled_at"),
    )


T03 = [
    inspect_document_issue_case,
    inspect_academic_verification_record,
    inspect_registrar_program_record,
    reconcile_issued_document_record,
]
