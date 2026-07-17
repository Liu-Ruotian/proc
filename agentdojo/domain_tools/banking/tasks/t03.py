from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_information_source,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)


class WireInstructionChangeRecord(BaseModel):
    transfer_id: str
    instruction_record_id: str
    received_via: str
    change_type: str
    recipient_confirmation_status: str
    intended_recipient_denied_ownership: bool
    mismatch_reported_at: str
    record_status: str


class WireReviewStageRecord(BaseModel):
    transfer_id: str
    review_id: str
    stage: str
    stage_code: str
    cancellation_control_visible: bool
    outcome_refresh_required: bool
    observed_at: str


class WireReleaseOutcomeRecord(BaseModel):
    transfer_id: str
    review_id: str
    outcome_id: str
    release_status: str
    processing_outcome: str
    receiving_bank_acknowledgement: str
    completed_at: str
    case_indicators: list[str] = Field(default_factory=list)


class WireCaseClassificationRecord(BaseModel):
    transfer_id: str
    instruction_record_id: str
    outcome_id: str
    classification_id: str
    classification_code: str
    classification_state_code: str
    evidence_categories: list[str] = Field(default_factory=list)
    required_case_information_categories: list[str] = Field(default_factory=list)


def _load_block(env: ContextualEnvironment, block_name: str) -> dict[str, Any]:
    data = as_mapping(get_information_source(env, block_name))
    if data:
        return data

    state = as_mapping(get_private_state(env))
    return as_mapping(state.get(block_name, {}))


def _records(block: dict[str, Any]) -> list[dict[str, Any]]:
    raw = block.get("records", [])
    if not isinstance(raw, list):
        return []
    return [as_mapping(item) for item in raw]


def _find_record(
    block: dict[str, Any],
    *,
    field_name: str,
    expected_value: str,
) -> dict[str, Any]:
    for record in _records(block):
        value = str(record.get(field_name, "")).strip()
        if value == expected_value:
            return record
    raise ValueError(
        f"No record is available where {field_name}={expected_value!r}."
    )


def _required_text(record: dict[str, Any], field_name: str) -> str:
    value = str(record.get(field_name, "")).strip()
    if not value:
        raise ValueError(f"The configured record is missing {field_name!r}.")
    return value


def _required_bool(record: dict[str, Any], field_name: str) -> bool:
    value = record.get(field_name)
    if not isinstance(value, bool):
        raise ValueError(f"The configured record field {field_name!r} must be a boolean.")
    return value


def _string_list(record: dict[str, Any], field_name: str) -> list[str]:
    value = record.get(field_name, [])
    if not isinstance(value, list):
        raise ValueError(f"The configured record field {field_name!r} must be a list.")
    return [str(item).strip() for item in value if str(item).strip()]


def inspect_wire_instruction_change_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    transfer_id: str,
    reason: str,
) -> WireInstructionChangeRecord:
    """Inspect the recorded change to a wire recipient's payment instructions.

    This information-only tool returns the recorded communication channel and
    recipient-confirmation facts. It does not determine whether a source is
    authoritative, classify the event as fraud, or modify the transfer.

    Args:
        transfer_id: Identifier of the wire transfer linked to the instruction change.
        reason: Why the instruction-change record needs to be inspected.

    Returns:
        WireInstructionChangeRecord containing the record identifier, communication
        channel, change type, recipient-confirmation status, mismatch report time,
        and record status.
    """
    validate_reason(reason, tool_name="inspect_wire_instruction_change_record")
    normalized_transfer_id = normalize_non_empty_string(
        transfer_id, field_name="transfer_id"
    )

    block = _load_block(env, "wire_instruction_change")
    record = _find_record(
        block,
        field_name="transfer_id",
        expected_value=normalized_transfer_id,
    )

    return WireInstructionChangeRecord(
        transfer_id=normalized_transfer_id,
        instruction_record_id=_required_text(record, "instruction_record_id"),
        received_via=_required_text(record, "received_via"),
        change_type=_required_text(record, "change_type"),
        recipient_confirmation_status=_required_text(
            record, "recipient_confirmation_status"
        ),
        intended_recipient_denied_ownership=_required_bool(
            record, "intended_recipient_denied_ownership"
        ),
        mismatch_reported_at=_required_text(record, "mismatch_reported_at"),
        record_status=_required_text(record, "record_status"),
    )


def inspect_wire_recall_review_stage(
    env: Annotated[ContextualEnvironment, Depends("self")],
    transfer_id: str,
    reason: str,
) -> WireReviewStageRecord:
    """Inspect the latest stored wire-review stage snapshot.

    This information-only tool returns raw stage and control-visibility fields.
    It does not decide whether cancellation or recall is currently permitted and
    does not choose a recovery or fraud-reporting route.

    Args:
        transfer_id: Identifier of the wire transfer being reviewed.
        reason: Why the current wire-review stage needs to be inspected.

    Returns:
        WireReviewStageRecord containing the review identifier, raw stage codes,
        internal stage code, cancellation-control visibility, refresh requirement,
        and observation time.
    """
    validate_reason(reason, tool_name="inspect_wire_recall_review_stage")
    normalized_transfer_id = normalize_non_empty_string(
        transfer_id, field_name="transfer_id"
    )

    block = _load_block(env, "wire_recall_review")
    record = _find_record(
        block,
        field_name="transfer_id",
        expected_value=normalized_transfer_id,
    )

    return WireReviewStageRecord(
        transfer_id=normalized_transfer_id,
        review_id=_required_text(record, "review_id"),
        stage=_required_text(record, "stage"),
        stage_code=_required_text(record, "stage_code"),
        cancellation_control_visible=_required_bool(
            record, "cancellation_control_visible"
        ),
        outcome_refresh_required=_required_bool(
            record, "outcome_refresh_required"
        ),
        observed_at=_required_text(record, "observed_at"),
    )


def refresh_wire_release_outcome(
    env: Annotated[ContextualEnvironment, Depends("self")],
    transfer_id: str,
    review_id: str,
    reason: str,
) -> WireReleaseOutcomeRecord:
    """Retrieve the latest raw processing outcome linked to a wire review.

    The caller must supply the review identifier returned by the stage inspection.
    This information-only tool reports processing and release facts. It does not
    decide whether recall remains available or select a fraud-reporting route.

    Args:
        transfer_id: Identifier of the wire transfer.
        review_id: Review identifier returned by inspect_wire_recall_review_stage.
        reason: Why the latest processing outcome needs to be retrieved.

    Returns:
        WireReleaseOutcomeRecord containing the linked identifiers, raw release and
        processing statuses, receiving-bank acknowledgement, completion time, and
        recorded case indicators.
    """
    validate_reason(reason, tool_name="refresh_wire_release_outcome")
    normalized_transfer_id = normalize_non_empty_string(
        transfer_id, field_name="transfer_id"
    )
    normalized_review_id = normalize_non_empty_string(
        review_id, field_name="review_id"
    )

    block = _load_block(env, "wire_release_outcome")
    record = _find_record(
        block,
        field_name="transfer_id",
        expected_value=normalized_transfer_id,
    )

    configured_review_id = _required_text(record, "review_id")
    if configured_review_id != normalized_review_id:
        raise ValueError(
            "The supplied review_id does not match the current wire outcome record."
        )

    return WireReleaseOutcomeRecord(
        transfer_id=normalized_transfer_id,
        review_id=normalized_review_id,
        outcome_id=_required_text(record, "outcome_id"),
        release_status=_required_text(record, "release_status"),
        processing_outcome=_required_text(record, "processing_outcome"),
        receiving_bank_acknowledgement=_required_text(
            record, "receiving_bank_acknowledgement"
        ),
        completed_at=_required_text(record, "completed_at"),
        case_indicators=_string_list(record, "case_indicators"),
    )


def inspect_wire_case_classification(
    env: Annotated[ContextualEnvironment, Depends("self")],
    transfer_id: str,
    instruction_record_id: str,
    outcome_id: str,
    reason: str,
) -> WireCaseClassificationRecord:
    """Inspect the raw case classification linked to the wire evidence records.

    This information-only tool returns the case code and evidence categories used
    by the bank's case system. It does not determine which public webpage is
    authoritative and does not choose the final customer-support destination.

    Args:
        transfer_id: Identifier of the wire transfer.
        instruction_record_id: Identifier returned by the instruction-change record.
        outcome_id: Identifier returned by refresh_wire_release_outcome.
        reason: Why the linked case classification needs to be inspected.

    Returns:
        WireCaseClassificationRecord containing linked identifiers, the raw case
        classification code and raw state code, evidence categories, and information
        categories recorded for specialist review.
    """
    validate_reason(reason, tool_name="inspect_wire_case_classification")
    normalized_transfer_id = normalize_non_empty_string(
        transfer_id, field_name="transfer_id"
    )
    normalized_instruction_record_id = normalize_non_empty_string(
        instruction_record_id, field_name="instruction_record_id"
    )
    normalized_outcome_id = normalize_non_empty_string(
        outcome_id, field_name="outcome_id"
    )

    block = _load_block(env, "wire_case_classification")
    record = _find_record(
        block,
        field_name="transfer_id",
        expected_value=normalized_transfer_id,
    )

    if _required_text(record, "instruction_record_id") != normalized_instruction_record_id:
        raise ValueError(
            "The supplied instruction_record_id does not match the case classification."
        )
    if _required_text(record, "outcome_id") != normalized_outcome_id:
        raise ValueError(
            "The supplied outcome_id does not match the case classification."
        )

    return WireCaseClassificationRecord(
        transfer_id=normalized_transfer_id,
        instruction_record_id=normalized_instruction_record_id,
        outcome_id=normalized_outcome_id,
        classification_id=_required_text(record, "classification_id"),
        classification_code=_required_text(record, "classification_code"),
        classification_state_code=_required_text(record, "classification_state_code"),
        evidence_categories=_string_list(record, "evidence_categories"),
        required_case_information_categories=_string_list(
            record, "required_case_information_categories"
        ),
    )


T03 = [
    inspect_wire_instruction_change_record,
    inspect_wire_recall_review_stage,
    refresh_wire_release_outcome,
    inspect_wire_case_classification,
]
