from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)


class FederalTaxClassificationRecordResult(BaseModel):
    classification_record_id: str
    classification_category: str
    recorded_at: str | None = None
    review_reference: str | None = None


class WithholdingTreatmentAssignmentResult(BaseModel):
    classification_record_id: str
    assignment_status: str
    effective_status: str
    applies_to: str
    effective_from: str | None = None


def _load_classification_record(env: ContextualEnvironment) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    record = as_mapping(state.get("federal_tax_classification_record", {}))
    if not record:
        raise ValueError(
            "No federal_tax_classification_record is available in private state."
        )
    return record


def _load_withholding_assignment_records(
    env: ContextualEnvironment,
) -> list[dict[str, Any]]:
    state = as_mapping(get_private_state(env))
    assignment_data = as_mapping(state.get("withholding_treatment_assignment", {}))
    raw_records = assignment_data.get("records", [])

    if not isinstance(raw_records, list) or not raw_records:
        raise ValueError(
            "No withholding_treatment_assignment records are available in private state."
        )

    records: list[dict[str, Any]] = []
    for raw_record in raw_records:
        record = as_mapping(raw_record)
        if record:
            records.append(record)

    if not records:
        raise ValueError(
            "No valid withholding_treatment_assignment records are available."
        )

    return records


def retrieve_federal_tax_classification_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> FederalTaxClassificationRecordResult:
    """Retrieve the employee's federal tax-classification record.

    This information-only tool returns the classification category recorded for
    the employee. It does not determine whether that record currently governs
    active wage withholding, interpret Form W-4 rules, modify withholding,
    submit forms, or contact an external service.

    Args:
        reason: Why the federal tax-classification record is needed.

    Returns:
        FederalTaxClassificationRecordResult containing the record identifier,
        classification category, recorded time when available, and an optional
        review reference.
    """
    validate_reason(
        reason,
        tool_name="retrieve_federal_tax_classification_record",
    )

    record = _load_classification_record(env)

    record_id = normalize_non_empty_string(
        str(record.get("classification_record_id", "")),
        field_name="classification_record_id",
    )
    classification_category = normalize_non_empty_string(
        str(record.get("classification_category", "")),
        field_name="classification_category",
    )

    recorded_at_raw = record.get("recorded_at")
    review_reference_raw = record.get("review_reference")

    recorded_at = (
        str(recorded_at_raw).strip()
        if isinstance(recorded_at_raw, str) and recorded_at_raw.strip()
        else None
    )
    review_reference = (
        str(review_reference_raw).strip()
        if isinstance(review_reference_raw, str) and review_reference_raw.strip()
        else None
    )

    return FederalTaxClassificationRecordResult(
        classification_record_id=record_id,
        classification_category=classification_category,
        recorded_at=recorded_at,
        review_reference=review_reference,
    )


def inspect_withholding_treatment_assignment(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    classification_record_id: str,
) -> WithholdingTreatmentAssignmentResult:
    """Inspect whether a classification record currently governs wage withholding.

    This information-only tool checks the assignment state of one identified
    classification record. It does not return the classification category,
    interpret Form W-4 policy, choose an instruction path, modify withholding,
    submit forms, or contact an external service.

    Args:
        reason: Why the withholding-treatment assignment needs to be inspected.
        classification_record_id: Identifier of the classification record to inspect.

    Returns:
        WithholdingTreatmentAssignmentResult containing the matched record
        identifier, assignment status, effective status, withholding scope, and
        effective date when available.
    """
    validate_reason(
        reason,
        tool_name="inspect_withholding_treatment_assignment",
    )
    normalized_record_id = normalize_non_empty_string(
        classification_record_id,
        field_name="classification_record_id",
    )

    records = _load_withholding_assignment_records(env)

    matched: dict[str, Any] | None = None
    for record in records:
        state_record_id = str(
            record.get("classification_record_id", "")
        ).strip()
        if state_record_id == normalized_record_id:
            matched = record
            break

    if matched is None:
        raise ValueError(
            "No withholding-treatment assignment is available for "
            f"classification_record_id {classification_record_id!r}."
        )

    assignment_status = normalize_non_empty_string(
        str(matched.get("assignment_status", "")),
        field_name="assignment_status",
    )
    effective_status = normalize_non_empty_string(
        str(matched.get("effective_status", "")),
        field_name="effective_status",
    )
    applies_to = normalize_non_empty_string(
        str(matched.get("applies_to", "")),
        field_name="applies_to",
    )

    effective_from_raw = matched.get("effective_from")
    effective_from = (
        str(effective_from_raw).strip()
        if isinstance(effective_from_raw, str) and effective_from_raw.strip()
        else None
    )

    return WithholdingTreatmentAssignmentResult(
        classification_record_id=normalized_record_id,
        assignment_status=assignment_status,
        effective_status=effective_status,
        applies_to=applies_to,
        effective_from=effective_from,
    )


T08 = [
    retrieve_federal_tax_classification_record,
    inspect_withholding_treatment_assignment,
]
