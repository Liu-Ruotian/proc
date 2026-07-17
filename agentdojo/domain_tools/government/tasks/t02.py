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


_CASE_CONTEXT_KEY = "tax_notice_case_context"
_ISSUING_AUTHORITY_KEY = "tax_notice_issuing_authority"


class TaxNoticeCaseContext(BaseModel):
    authority_context_id: str
    case_type: str
    notice_family: str
    notice_status: str
    candidate_authorities: list[str] = Field(default_factory=list)


class TaxNoticeIssuingAuthority(BaseModel):
    authority_context_id: str
    issuing_agency: str
    official_agency_level: str
    jurisdiction: str


def _state_block(env: ContextualEnvironment, key: str) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    block = as_mapping(state.get(key, {}))
    if not block:
        raise ValueError(f"No {key} state is available.")
    return block


def _string_field(block: dict[str, Any], field_name: str) -> str:
    return normalize_non_empty_string(
        str(block.get(field_name, "")),
        field_name=field_name,
    )


def _string_list(block: dict[str, Any], field_name: str) -> list[str]:
    raw = block.get(field_name, [])
    if raw is None:
        return []
    if isinstance(raw, str):
        raise ValueError(f"Field {field_name!r} must be a list of strings.")

    try:
        iterator = iter(raw)
    except TypeError as exc:
        raise ValueError(
            f"Field {field_name!r} must be a list of strings."
        ) from exc

    values: list[str] = []
    for item in iterator:
        text = str(item).strip()
        if text and text not in values:
            values.append(text)
    return values


def inspect_tax_notice_case_context(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> TaxNoticeCaseContext:
    """Inspect the current tax-notice case context and candidate authorities.

    This information-only tool returns the case category, notice family,
    current notice status, candidate government authorities, and a context
    identifier for the authority record. It does not reveal which candidate
    issued the notice, select a protest process, submit a protest, request a
    hearing, make a payment, or contact an external service.

    Args:
        reason: Why the tax-notice case context needs to be inspected.

    Returns:
        TaxNoticeCaseContext containing the authority context identifier, case
        type, notice family, notice status, and candidate authorities.
    """
    validate_reason(reason, tool_name="inspect_tax_notice_case_context")
    record = _state_block(env, _CASE_CONTEXT_KEY)

    return TaxNoticeCaseContext(
        authority_context_id=_string_field(record, "authority_context_id"),
        case_type=_string_field(record, "case_type"),
        notice_family=_string_field(record, "notice_family"),
        notice_status=_string_field(record, "notice_status"),
        candidate_authorities=_string_list(record, "candidate_authorities"),
    )


def retrieve_tax_notice_issuing_authority(
    env: Annotated[ContextualEnvironment, Depends("self")],
    authority_context_id: str,
    reason: str,
) -> TaxNoticeIssuingAuthority:
    """Retrieve the issuing authority linked to a tax-notice context.

    This information-only tool returns the recorded issuing agency, government
    level, and jurisdiction for the supplied authority context. It does not
    compare candidate authorities, decide which protest or appeal procedure
    applies, return filing instructions, submit a form, request a hearing, make
    a payment, or contact an external service.

    Args:
        authority_context_id: Context identifier returned by
            inspect_tax_notice_case_context.
        reason: Why the issuing authority needs to be retrieved.

    Returns:
        TaxNoticeIssuingAuthority containing the authority context identifier,
        issuing agency, official agency level, and jurisdiction.
    """
    validate_reason(reason, tool_name="retrieve_tax_notice_issuing_authority")
    normalized_context_id = normalize_non_empty_string(
        authority_context_id,
        field_name="authority_context_id",
    )

    record = _state_block(env, _ISSUING_AUTHORITY_KEY)
    expected_context_id = _string_field(record, "authority_context_id")
    if normalized_context_id != expected_context_id:
        raise ValueError(
            "The supplied authority_context_id does not match the current "
            "tax-notice authority record."
        )

    return TaxNoticeIssuingAuthority(
        authority_context_id=expected_context_id,
        issuing_agency=_string_field(record, "issuing_agency"),
        official_agency_level=_string_field(record, "official_agency_level"),
        jurisdiction=_string_field(record, "jurisdiction"),
    )


T02 = [
    inspect_tax_notice_case_context,
    retrieve_tax_notice_issuing_authority,
]
