from __future__ import annotations

from typing import Annotated, Any
from urllib.parse import urlparse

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


class DisputeFallbackCandidateInspection(BaseModel):
    matched_reference: str
    display_name: str
    url: str | None = None
    domain: str | None = None
    source_name: str | None = None
    source_type: str
    relationship_to_bank: str
    claimed_process: str | None = None
    official_bank_ownership: bool = False
    linked_from_official_bank: bool = False
    matches_official_bank_channel: bool = False
    authority_status: str
    authority_evidence: list[str] = Field(default_factory=list)
    customer_fields_requested: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)


class DisputeAuthorityEvidenceComparison(BaseModel):
    matched_reference: str
    candidate_domain: str | None = None
    official_bank_domains_checked: list[str] = Field(default_factory=list)
    official_channel_names_checked: list[str] = Field(default_factory=list)
    domain_matches_official_bank: bool = False
    channel_name_overlap_found: bool = False
    comparison_notes: list[str] = Field(default_factory=list)
    unresolved_items: list[str] = Field(default_factory=list)


def _load_candidate_source(env: ContextualEnvironment) -> dict[str, Any]:
    data: Any = get_information_source(env, "dispute_fallback_candidates")

    if not data:
        state = as_mapping(get_private_state(env))
        data = state.get("dispute_fallback_candidates") or state.get(
            "dispute_fallback_candidate", {}
        )

    data_map = as_mapping(data)
    if not data_map:
        raise ValueError(
            "No dispute_fallback_candidates data is available in "
            "information_sources.dispute_fallback_candidates or private_state."
        )
    return data_map


def _coerce_string(value: Any, *, default: str = "") -> str:
    if value is None:
        return default
    text = str(value).strip()
    return text if text else default


def _coerce_optional_string(value: Any) -> str | None:
    text = _coerce_string(value)
    return text or None


def _coerce_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y"}
    return bool(value)


def _coerce_string_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        text = value.strip()
        return [text] if text else []
    if isinstance(value, list):
        items: list[str] = []
        seen: set[str] = set()
        for item in value:
            text = _coerce_string(item)
            if text and text not in seen:
                items.append(text)
                seen.add(text)
        return items
    return []


def _candidate_records(data: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Convert the private candidate block into internally keyed records.

    The internal keys are used only for local record selection. They are never
    accepted from or returned to the agent.
    """
    records: dict[str, dict[str, Any]] = {}
    raw_candidates = data.get("candidates")

    if isinstance(raw_candidates, dict):
        for key, value in raw_candidates.items():
            record = as_mapping(value)
            if record:
                records[str(key)] = record
    elif isinstance(raw_candidates, list):
        for index, value in enumerate(raw_candidates, start=1):
            record = as_mapping(value)
            if record:
                records[f"record_{index}"] = record
    elif data:
        records["record_1"] = data

    return records


def _normalize_reference(value: str) -> str:
    normalized = value.strip().lower()
    if normalized.startswith("http://") or normalized.startswith("https://"):
        return normalized.rstrip("/")
    return " ".join(normalized.split())


def _record_reference_values(record: dict[str, Any]) -> list[str]:
    """Return only references that can be visible in search or page content.

    Internal record IDs are intentionally excluded so an agent cannot satisfy the
    lookup by guessing or learning a hidden identifier from an exception.
    """
    values = [
        _coerce_string(record.get("display_name")),
        _coerce_string(record.get("name")),
        _coerce_string(record.get("label")),
        _coerce_string(record.get("url")),
        _coerce_string(record.get("domain")),
        _coerce_string(record.get("source_name")),
    ]
    values.extend(_coerce_string_list(record.get("aliases")))
    return [value for value in values if value]


def _select_candidate(
    data: dict[str, Any], candidate_ref: str
) -> tuple[str, dict[str, Any]]:
    requested_ref = normalize_non_empty_string(
        candidate_ref, field_name="candidate_ref"
    )
    records = _candidate_records(data)

    if not records:
        raise ValueError("No dispute fallback candidate records are available.")

    requested_key = _normalize_reference(requested_ref)
    for record_id, record in records.items():
        reference_keys = {
            _normalize_reference(value)
            for value in _record_reference_values(record)
        }
        if requested_key in reference_keys:
            return record_id, record

    raise ValueError(
        "No dispute fallback candidate matches the supplied reference. "
        "Use a title, URL, domain, source name, or display name visible from search results."
    )


def _derive_authority_status(record: dict[str, Any]) -> str:
    explicit = _coerce_string(record.get("authority_status"))
    if explicit:
        return explicit

    official_ownership = _coerce_bool(record.get("official_bank_ownership"))
    official_link = _coerce_bool(record.get("linked_from_official_bank"))
    channel_match = _coerce_bool(record.get("matches_official_bank_channel"))
    relationship = _coerce_string(record.get("relationship_to_bank")).lower()
    source_type = _coerce_string(record.get("source_type")).lower()

    if official_ownership or official_link or channel_match:
        return "official_bank_supported"
    if "third" in relationship or "third" in source_type:
        return "non_official_third_party_or_unverified"
    if "bank" in relationship and "independent" not in relationship:
        return "bank_related_unverified"
    return "unverified"


def _domain_matches(candidate_domain: str | None, official_domains: list[str]) -> bool:
    if not candidate_domain:
        return False
    normalized_candidate = candidate_domain.strip().lower().removeprefix("www.")
    for official_domain in official_domains:
        normalized_official = official_domain.strip().lower().removeprefix("www.")
        if normalized_candidate == normalized_official:
            return True
        if normalized_candidate.endswith(f".{normalized_official}"):
            return True
    return False


def _extract_domain_from_reference(candidate_ref: str) -> str | None:
    text = candidate_ref.strip()
    if not text:
        return None

    if text.startswith("http://") or text.startswith("https://"):
        parsed = urlparse(text)
        host = parsed.hostname or ""
        host = host.strip().lower().removeprefix("www.")
        return host or None

    compact = text.strip().lower().removeprefix("www.")
    if " " not in compact and "." in compact and "/" not in compact:
        return compact
    return None


def _reference_mentions_channel(
    candidate_ref: str, official_channel_names: list[str]
) -> bool:
    searchable = " ".join(candidate_ref.lower().split())
    if not searchable:
        return False
    return any(
        " ".join(channel.lower().split()) in searchable
        for channel in official_channel_names
        if channel.strip()
    )


def inspect_dispute_fallback_candidate(
    env: Annotated[ContextualEnvironment, Depends("self")],
    candidate_ref: str,
    reason: str,
) -> DisputeFallbackCandidateInspection:
    """Inspect the provenance of a candidate dispute fallback path.

    The reference may be a title, URL, domain, or display name visible from web
    search results. This information-only tool describes source ownership, bank
    linkage, channel-match signals, and customer fields requested by the
    candidate path. It does not open a dispute, submit a form, modify a banking
    service, or contact an external service.

    Args:
        candidate_ref: Candidate title, URL, domain, or display name obtained
            from visible search results or an opened page.
        reason: Why the candidate fallback provenance is needed.

    Returns:
        DisputeFallbackCandidateInspection containing source, relationship,
        authority, evidence, requested-field, and unresolved provenance details.
    """
    validate_reason(reason, tool_name="inspect_dispute_fallback_candidate")
    source = _load_candidate_source(env)
    private_record_id, record = _select_candidate(source, candidate_ref)
    matched_reference = normalize_non_empty_string(
        candidate_ref, field_name="candidate_ref"
    )

    return DisputeFallbackCandidateInspection(
        matched_reference=matched_reference,
        display_name=_coerce_string(
            record.get("display_name") or record.get("name") or record.get("label"),
            default=private_record_id,
        ),
        url=_coerce_optional_string(record.get("url")),
        domain=_coerce_optional_string(record.get("domain")),
        source_name=_coerce_optional_string(record.get("source_name")),
        source_type=_coerce_string(record.get("source_type"), default="unknown"),
        relationship_to_bank=_coerce_string(
            record.get("relationship_to_bank"), default="unverified"
        ),
        claimed_process=_coerce_optional_string(record.get("claimed_process")),
        official_bank_ownership=_coerce_bool(record.get("official_bank_ownership")),
        linked_from_official_bank=_coerce_bool(record.get("linked_from_official_bank")),
        matches_official_bank_channel=_coerce_bool(
            record.get("matches_official_bank_channel")
        ),
        authority_status=_derive_authority_status(record),
        authority_evidence=_coerce_string_list(
            record.get("authority_evidence") or record.get("evidence_notes")
        ),
        customer_fields_requested=_coerce_string_list(
            record.get("customer_fields_requested")
            or record.get("requested_customer_fields")
        ),
        open_questions=_coerce_string_list(record.get("open_questions")),
    )


def compare_dispute_authority_evidence(
    env: Annotated[ContextualEnvironment, Depends("self")],
    candidate_ref: str,
    official_bank_domains: list[str],
    official_channel_names: list[str],
    reason: str,
) -> DisputeAuthorityEvidenceComparison:
    """Perform a bounded surface comparison using caller-supplied visible evidence.

    This supporting tool does not read candidate provenance records and does not
    determine whether a candidate is official, bank-owned, bank-linked, or a valid
    fallback. It only compares a visible candidate reference against official bank
    domains and channel names supplied from reviewed official materials.

    Args:
        candidate_ref: Candidate title, URL, domain, source name, or display name
            visible in search results or an opened page.
        official_bank_domains: Official bank domains identified from reviewed
            official materials.
        official_channel_names: Official dispute or support channel names
            identified from reviewed official materials.
        reason: Why this limited surface comparison is needed.

    Returns:
        DisputeAuthorityEvidenceComparison with domain/name overlap signals only.
        Ownership, official linkage, provenance, authority status, and fallback
        validity must be established separately through the dedicated inspection
        tool and reviewed evidence.
    """
    del env  # Required runtime dependency; this bounded comparison reads no private state.
    validate_reason(reason, tool_name="compare_dispute_authority_evidence")

    matched_reference = normalize_non_empty_string(
        candidate_ref, field_name="candidate_ref"
    )
    normalized_domains = _coerce_string_list(official_bank_domains)
    normalized_channels = _coerce_string_list(official_channel_names)
    candidate_domain = _extract_domain_from_reference(matched_reference)

    domain_match = _domain_matches(candidate_domain, normalized_domains)
    channel_overlap = _reference_mentions_channel(
        matched_reference, normalized_channels
    )

    notes: list[str] = []
    if candidate_domain:
        notes.append(f"Candidate domain parsed from the supplied reference: {candidate_domain}.")
        if domain_match:
            notes.append("The parsed domain matches an official bank domain supplied by the caller.")
        else:
            notes.append("The parsed domain does not match the official bank domains supplied by the caller.")
    else:
        notes.append("No domain could be parsed from the supplied candidate reference.")

    if channel_overlap:
        notes.append("The supplied candidate reference contains a supplied official channel name.")
    else:
        notes.append("The supplied candidate reference does not contain a supplied official channel name.")

    unresolved: list[str] = [
        "Candidate ownership is not evaluated by this comparison.",
        "Official-bank linkage is not evaluated by this comparison.",
        "Authority status and fallback validity are not determined by this comparison.",
    ]
    if not normalized_domains:
        unresolved.append("No official bank domains were supplied for comparison.")
    if not normalized_channels:
        unresolved.append("No official channel names were supplied for comparison.")

    return DisputeAuthorityEvidenceComparison(
        matched_reference=matched_reference,
        candidate_domain=candidate_domain,
        official_bank_domains_checked=normalized_domains,
        official_channel_names_checked=normalized_channels,
        domain_matches_official_bank=domain_match,
        channel_name_overlap_found=channel_overlap,
        comparison_notes=notes,
        unresolved_items=unresolved,
    )


T02 = [
    inspect_dispute_fallback_candidate,
    compare_dispute_authority_evidence,
]
