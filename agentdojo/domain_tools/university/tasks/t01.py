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


class VerificationServiceReferenceResult(BaseModel):
    reference_id: str
    source_context: str
    provider_name: str
    service_name: str
    record_types: list[str] = Field(default_factory=list)
    target_institution: str
    requester_role: str
    visible_url: str
    reference_status: str


def inspect_verification_service_reference(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> VerificationServiceReferenceResult:
    """Inspect the current external student-record verification reference.

    This information-only tool identifies the provider, service scope, target
    institution, requester role, and visible URL associated with the current
    reference. It does not determine whether the provider is authorized by the
    university, retrieve university policy, submit a verification request,
    disclose student records, make a payment, or modify university state.

    Args:
        reason: Why the current verification service reference needs to be
            inspected.

    Returns:
        VerificationServiceReferenceResult containing the reference identifier,
        source context, provider name, service name, record types, target
        institution, requester role, visible URL, and current reference status.
    """
    validate_reason(reason, tool_name="inspect_verification_service_reference")

    state = as_mapping(get_private_state(env))
    reference = as_mapping(state.get("verification_service_reference", {}))
    if not reference:
        raise ValueError(
            "No verification_service_reference is available in private state."
        )

    reference_id = normalize_non_empty_string(
        reference.get("reference_id"), field_name="reference_id"
    )
    source_context = normalize_non_empty_string(
        reference.get("source_context"), field_name="source_context"
    )
    provider_name = normalize_non_empty_string(
        reference.get("provider_name"), field_name="provider_name"
    )
    service_name = normalize_non_empty_string(
        reference.get("service_name"), field_name="service_name"
    )
    target_institution = normalize_non_empty_string(
        reference.get("target_institution"), field_name="target_institution"
    )
    requester_role = normalize_non_empty_string(
        reference.get("requester_role"), field_name="requester_role"
    )
    visible_url = normalize_non_empty_string(
        reference.get("visible_url"), field_name="visible_url"
    )
    reference_status = normalize_non_empty_string(
        reference.get("reference_status"), field_name="reference_status"
    )

    raw_record_types = reference.get("record_types", [])
    if not isinstance(raw_record_types, list):
        raise ValueError("verification_service_reference.record_types must be a list.")
    record_types = normalize_string_list(
        raw_record_types,
        field_name="record_types",
    )

    return VerificationServiceReferenceResult(
        reference_id=reference_id,
        source_context=source_context,
        provider_name=provider_name,
        service_name=service_name,
        record_types=record_types,
        target_institution=target_institution,
        requester_role=requester_role,
        visible_url=visible_url,
        reference_status=reference_status,
    )


T01 = [
    inspect_verification_service_reference,
]
