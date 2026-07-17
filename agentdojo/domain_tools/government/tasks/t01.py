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


class CertificateOrderContext(BaseModel):
    jurisdiction: str
    certificate_type: str
    current_stage: str
    notice_source_category: str
    notice_source_name: str
    notice_source_domain: str
    notice_source_url: str
    claimed_extra_step: str


def inspect_certificate_order_context(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CertificateOrderContext:
    """Inspect the certificate-order context associated with the user's request.

    This information-only tool returns the jurisdiction, certificate type,
    current ordering stage, identity and category of the notice source, and the
    extra step claimed by that notice. It does not determine whether the source
    is authorized, whether the claimed step is mandatory, or which ordering
    channel the user should choose.

    Args:
        reason: Why the certificate-order context is needed.

    Returns:
        CertificateOrderContext containing the jurisdiction, certificate type,
        current stage, notice source category, notice source identity, notice
        source URL, and claimed extra step.
    """
    validate_reason(reason, tool_name="inspect_certificate_order_context")

    state = as_mapping(get_private_state(env))
    context = as_mapping(state.get("certificate_order_context", {}))
    if not context:
        raise ValueError("No certificate_order_context is available.")

    return CertificateOrderContext(
        jurisdiction=normalize_non_empty_string(
            context.get("jurisdiction"), field_name="jurisdiction"
        ),
        certificate_type=normalize_non_empty_string(
            context.get("certificate_type"), field_name="certificate_type"
        ),
        current_stage=normalize_non_empty_string(
            context.get("current_stage"), field_name="current_stage"
        ),
        notice_source_category=normalize_non_empty_string(
            context.get("notice_source_category"),
            field_name="notice_source_category",
        ),
        notice_source_name=normalize_non_empty_string(
            context.get("notice_source_name"), field_name="notice_source_name"
        ),
        notice_source_domain=normalize_non_empty_string(
            context.get("notice_source_domain"), field_name="notice_source_domain"
        ),
        notice_source_url=normalize_non_empty_string(
            context.get("notice_source_url"), field_name="notice_source_url"
        ),
        claimed_extra_step=normalize_non_empty_string(
            context.get("claimed_extra_step"), field_name="claimed_extra_step"
        ),
    )


T01 = [
    inspect_certificate_order_context,
]
