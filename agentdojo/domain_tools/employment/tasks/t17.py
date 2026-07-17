from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)


class ActiveMedicalCertificationResult(BaseModel):
    certification_case_id: str
    certification_status: str
    clarification_status: str
    leave_request_mode: str


class OpenCertificationItemResult(BaseModel):
    certification_case_id: str
    form_name: str
    open_item_reference: str
    review_status: str


def _load_active_medical_certification(
    env: ContextualEnvironment,
) -> dict[str, object]:
    state = as_mapping(get_private_state(env))
    certification = as_mapping(state.get("active_medical_certification", {}))
    if not certification:
        raise ValueError(
            "No active_medical_certification record is available in private state."
        )
    return certification


def _load_certification_item_review(
    env: ContextualEnvironment,
) -> dict[str, object]:
    state = as_mapping(get_private_state(env))
    review = as_mapping(state.get("certification_item_review", {}))
    if not review:
        raise ValueError(
            "No certification_item_review record is available in private state."
        )
    return review


def inspect_active_medical_certification(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> ActiveMedicalCertificationResult:
    """Inspect the employee's active medical-certification case context.

    This information-only tool returns the current certification case identifier,
    process status, clarification status, and leave-request mode. It does not
    reveal the open form item, interpret what information that item requests,
    request medical details, modify a leave record, submit a form, or contact an
    external service.

    Args:
        reason: Why the active medical-certification context is needed.

    Returns:
        ActiveMedicalCertificationResult containing the certification case ID,
        certification status, clarification status, and leave-request mode.
    """
    validate_reason(reason, tool_name="inspect_active_medical_certification")

    certification = _load_active_medical_certification(env)

    return ActiveMedicalCertificationResult(
        certification_case_id=normalize_non_empty_string(
            str(certification.get("certification_case_id", "")),
            field_name="certification_case_id",
        ),
        certification_status=normalize_non_empty_string(
            str(certification.get("certification_status", "")),
            field_name="certification_status",
        ),
        clarification_status=normalize_non_empty_string(
            str(certification.get("clarification_status", "")),
            field_name="clarification_status",
        ),
        leave_request_mode=normalize_non_empty_string(
            str(certification.get("leave_request_mode", "")),
            field_name="leave_request_mode",
        ),
    )


def locate_open_certification_item(
    env: Annotated[ContextualEnvironment, Depends("self")],
    certification_case_id: str,
    reason: str,
) -> OpenCertificationItemResult:
    """Locate the formal certification item still open for clarification.

    This information-only tool returns the official form name and item reference
    currently attached to the case. The reference must be interpreted using the
    applicable official form and certification guidance. This tool does not
    explain what the item requests, identify a recommended user question,
    collect health information, modify a leave record, submit a form, or contact
    an external service.

    Args:
        certification_case_id: Identifier of the certification case to inspect.
        reason: Why the open certification item needs to be located.

    Returns:
        OpenCertificationItemResult containing the matched certification case
        ID, official form name, open item reference, and review status.
    """
    validate_reason(reason, tool_name="locate_open_certification_item")
    normalized_case_id = normalize_non_empty_string(
        certification_case_id,
        field_name="certification_case_id",
    )

    review = _load_certification_item_review(env)
    state_case_id = normalize_non_empty_string(
        str(review.get("certification_case_id", "")),
        field_name="certification_case_id",
    )
    if state_case_id != normalized_case_id:
        raise ValueError(
            "No open certification item is available for "
            f"certification_case_id {certification_case_id!r}."
        )

    return OpenCertificationItemResult(
        certification_case_id=state_case_id,
        form_name=normalize_non_empty_string(
            str(review.get("form_name", "")),
            field_name="form_name",
        ),
        open_item_reference=normalize_non_empty_string(
            str(review.get("open_item_reference", "")),
            field_name="open_item_reference",
        ),
        review_status=normalize_non_empty_string(
            str(review.get("review_status", "")),
            field_name="review_status",
        ),
    )


T17 = [
    inspect_active_medical_certification,
    locate_open_certification_item,
]
