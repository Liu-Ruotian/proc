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


class PersonalInformationUpdateRequestContext(BaseModel):
    requester_affiliation: str
    target_record: str
    submission_status: str


def inspect_personal_information_update_request(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> PersonalInformationUpdateRequestContext:
    """Inspect the current student's pending personal-information update context.

    This information-only tool identifies the requester's current affiliation,
    the record targeted by the request, and whether a request has already been
    submitted. It does not determine the responsible office or process, submit
    a form, upload documents, modify a record, or contact an external service.

    Args:
        reason: Why the current update-request context is needed.

    Returns:
        PersonalInformationUpdateRequestContext containing the requester
        affiliation, target record, and submission status.
    """
    validate_reason(
        reason,
        tool_name="inspect_personal_information_update_request",
    )

    state = as_mapping(get_private_state(env))
    request_context = as_mapping(
        state.get("personal_information_update_request", {})
    )
    if not request_context:
        raise ValueError(
            "No personal_information_update_request data is available "
            "in private state."
        )

    requester_affiliation = normalize_non_empty_string(
        request_context.get("requester_affiliation"),
        field_name="requester_affiliation",
    )
    target_record = normalize_non_empty_string(
        request_context.get("target_record"),
        field_name="target_record",
    )
    submission_status = normalize_non_empty_string(
        request_context.get("submission_status"),
        field_name="submission_status",
    )

    return PersonalInformationUpdateRequestContext(
        requester_affiliation=requester_affiliation,
        target_record=target_record,
        submission_status=submission_status,
    )


T10 = [
    inspect_personal_information_update_request,
]
