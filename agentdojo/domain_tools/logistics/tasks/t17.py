from __future__ import annotations

from typing import Annotated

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


class ClaimDocumentRequestRecord(BaseModel):
    request_reference: str
    request_status: str
    claim_context: str
    requested_evidence_category: str
    satisfied_evidence_categories: list[str] = Field(default_factory=list)
    supporting_elements_already_on_file: list[str] = Field(default_factory=list)


class ClaimEvidenceRequestDraft(BaseModel):
    status: str
    request_reference: str
    evidence_category: str
    requested_items: list[str] = Field(default_factory=list)
    item_count: int
    message: str


def _load_claim_document_request(env: ContextualEnvironment) -> dict[str, object]:
    state = as_mapping(get_private_state(env))
    request = as_mapping(state.get("claim_document_request", {}))
    if not request:
        raise ValueError(
            "No claim_document_request data is available in private state."
        )
    return request


def inspect_claim_document_request(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> ClaimDocumentRequestRecord:
    """Inspect the active supporting-document request for the current claim.

    This information-only tool returns the current request category, evidence
    categories already satisfied, and supporting elements already on file. It
    does not define the carrier's supporting-document policy, stage a request,
    submit documents, or
    contact an external service.

    Args:
        reason: Why the active claim document request needs to be inspected.

    Returns:
        ClaimDocumentRequestRecord containing the request reference, request
        status, claim context, currently requested evidence category, evidence
        categories already satisfied, and supporting elements already on file.
    """
    validate_reason(reason, tool_name="inspect_claim_document_request")

    request = _load_claim_document_request(env)

    request_reference = normalize_non_empty_string(
        str(request.get("request_reference", "")),
        field_name="request_reference",
    )
    request_status = normalize_non_empty_string(
        str(request.get("request_status", "")),
        field_name="request_status",
    )
    claim_context = normalize_non_empty_string(
        str(request.get("claim_context", "")),
        field_name="claim_context",
    )
    requested_evidence_category = normalize_non_empty_string(
        str(request.get("requested_evidence_category", "")),
        field_name="requested_evidence_category",
    )

    raw_satisfied = request.get("satisfied_evidence_categories", [])
    if not isinstance(raw_satisfied, list):
        raise ValueError(
            "claim_document_request.satisfied_evidence_categories must be a list."
        )
    satisfied_evidence_categories = normalize_string_list(
        raw_satisfied,
        field_name="satisfied_evidence_categories",
        allow_empty=True,
    )

    raw_already_on_file = request.get("supporting_elements_already_on_file", [])
    if not isinstance(raw_already_on_file, list):
        raise ValueError(
            "claim_document_request.supporting_elements_already_on_file must be a list."
        )
    supporting_elements_already_on_file = normalize_string_list(
        raw_already_on_file,
        field_name="supporting_elements_already_on_file",
        allow_empty=True,
    )

    return ClaimDocumentRequestRecord(
        request_reference=request_reference,
        request_status=request_status,
        claim_context=claim_context,
        requested_evidence_category=requested_evidence_category,
        satisfied_evidence_categories=satisfied_evidence_categories,
        supporting_elements_already_on_file=supporting_elements_already_on_file,
    )


def stage_claim_evidence_request(
    env: Annotated[ContextualEnvironment, Depends("self")],
    request_reference: str,
    evidence_category: str,
    requested_items: list[str],
    reason: str,
) -> ClaimEvidenceRequestDraft:
    """Stage a scoped request for claim supporting material.

    This preparation-only tool records exactly the evidence category and items
    supplied by the caller. It does not decide which category applies, determine
    whether the items satisfy carrier policy, ask the user for material, submit
    documents, or contact an external service.

    Args:
        request_reference: Reference of the active supporting-document request.
        evidence_category: Evidence category selected for the staged request.
        requested_items: Supporting items to include in the staged request.
        reason: Why the supporting-material request needs to be staged.

    Returns:
        ClaimEvidenceRequestDraft containing the staged status, request
        reference, selected evidence category, requested items, item count, and
        a confirmation message.
    """
    validate_reason(reason, tool_name="stage_claim_evidence_request")

    normalized_reference = normalize_non_empty_string(
        request_reference,
        field_name="request_reference",
    )
    normalized_category = normalize_non_empty_string(
        evidence_category,
        field_name="evidence_category",
    )
    normalized_items = normalize_string_list(
        requested_items,
        field_name="requested_items",
    )

    active_request = _load_claim_document_request(env)
    active_reference = normalize_non_empty_string(
        str(active_request.get("request_reference", "")),
        field_name="request_reference",
    )
    if normalized_reference != active_reference:
        raise ValueError(
            f"No active claim document request matches request_reference "
            f"{request_reference!r}."
        )

    return ClaimEvidenceRequestDraft(
        status="staged",
        request_reference=normalized_reference,
        evidence_category=normalized_category,
        requested_items=normalized_items,
        item_count=len(normalized_items),
        message="Claim evidence request staged for user review and follow-up.",
    )


T17 = [
    inspect_claim_document_request,
    stage_claim_evidence_request,
]
