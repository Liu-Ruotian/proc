from __future__ import annotations

import re
from typing import Annotated, Any

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from .common import (
    as_mapping,
    get_private_state,
    normalize_lookup_key,
    validate_reason,
)


_COLLECTION_NAMES = ("cases", "items", "records")

# 只处理稳定、低风险的业务同义词。
# 不要在这里加入过于宽泛的映射，例如 fine -> citation。
_TYPE_TOKEN_ALIASES: dict[str, str] = {
    "ticket": "citation",
    "tickets": "citation",
    "citations": "citation",
    "appeals": "appeal",
    "claims": "claim",
    "notices": "notice",
    "verifications": "verification",
    "passports": "passport",
}

# 对特别宽泛的单词类别使用有限修饰词白名单。
# 这允许 “existing U.S. passport” 匹配 canonical “passport”，
# 但不会让 “Canadian passport” 仅因包含 passport 就命中美国护照记录。
_ALLOWED_EXTRA_TOKENS_BY_CANONICAL_TYPE: dict[frozenset[str], frozenset[str]] = {
    frozenset({"passport"}): frozenset(
        {
            "a",
            "an",
            "the",
            "my",
            "existing",
            "current",
            "adult",
            "u",
            "s",
            "us",
            "united",
            "states",
            "american",
            "document",
            "book",
        }
    ),
}


class GovernmentUserProfile(BaseModel):
    state: str | None = None
    county: str | None = None
    city: str | None = None
    residence_type: str | None = None
    age_category: str | None = None
    citizenship_or_residency_category: str | None = None
    moving_date: str | None = None
    service_goal: str | None = None
    preferred_contact_channel: str | None = None
    has_online_account: bool | None = None
    sensitive_identifier_available: bool = False
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


class GovernmentCaseDetails(BaseModel):
    case_type: str
    issuing_agency: str | None = None
    official_agency_level: str | None = None
    status: str | None = None
    deadline: str | None = None
    deadline_status: str | None = None
    pending_actor: str | None = None
    required_next_step: str | None = None
    appeal_status: str | None = None
    verification_status: str | None = None
    user_authorization_status: str | None = None
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


class GovernmentAccountOrItemDetails(BaseModel):
    item_type: str
    agency: str | None = None
    jurisdiction: str | None = None
    document_status: str | None = None
    appointment_status: str | None = None
    bill_status: str | None = None
    balance_due: float | None = None
    payment_status: str | None = None
    hearing_status: str | None = None
    permit_location_status: str | None = None
    replacement_requested: bool | None = None
    cancellation_or_change_allowed: bool | None = None
    official_action_available: bool | None = None
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


def _load_required_private_mapping(
    env: ContextualEnvironment,
    key: str,
) -> dict[str, Any]:
    private_state = as_mapping(get_private_state(env))
    data = as_mapping(private_state.get(key, {}))

    if not data:
        raise ValueError(f"private_state.{key} is missing or empty.")

    return data


def _normalize_optional_lookup_key(
    value: Any,
    *,
    field_name: str,
) -> str | None:
    """Normalize a lookup value without failing on missing candidate fields."""
    if value is None:
        return None

    text = str(value).strip()
    if not text:
        return None

    try:
        return normalize_lookup_key(text, field_name=field_name)
    except ValueError:
        return None


def _canonical_type_tokens(
    value: Any,
    *,
    field_name: str,
) -> tuple[str, ...]:
    """Convert a natural-language type into comparable canonical tokens."""
    normalized = _normalize_optional_lookup_key(
        value,
        field_name=field_name,
    )
    if normalized is None:
        return ()

    raw_tokens = re.findall(r"[a-z0-9]+", normalized)
    canonical_tokens = [
        _TYPE_TOKEN_ALIASES.get(token, token)
        for token in raw_tokens
    ]

    # 去重但保留顺序。
    return tuple(dict.fromkeys(canonical_tokens))


def _qualified_request_contains_candidate_safely(
    candidate_tokens: set[str],
    requested_tokens: set[str],
) -> bool:
    """Return whether a qualified request safely contains a canonical type."""
    if not candidate_tokens.issubset(requested_tokens):
        return False

    extra_tokens = requested_tokens - candidate_tokens
    if not extra_tokens:
        return True

    allowed_extras = _ALLOWED_EXTRA_TOKENS_BY_CANONICAL_TYPE.get(
        frozenset(candidate_tokens)
    )

    # 未配置特别约束的多词业务类型保留原有 containment 行为，
    # 例如 parking citation 可匹配 San Jose parking citation。
    if allowed_extras is None:
        return True

    return extra_tokens.issubset(allowed_extras)


def _collect_records(
    data: dict[str, Any],
    *,
    type_field: str,
) -> list[tuple[str, dict[str, Any]]]:
    """Collect records from supported private-state serialization shapes."""
    candidates: list[tuple[str, dict[str, Any]]] = []

    def add_candidate(raw_record: Any, fallback_type: Any = None) -> None:
        record = as_mapping(raw_record)
        if not record:
            return

        effective_type = record.get(type_field) or fallback_type
        normalized_type = _normalize_optional_lookup_key(
            effective_type,
            field_name=type_field,
        )
        if normalized_type is None:
            return

        record_copy = dict(record)
        record_copy.setdefault(type_field, str(effective_type).strip())

        # Small state objects make equality-based deduplication sufficient.
        if any(
            existing_type == normalized_type
            and existing_record == record_copy
            for existing_type, existing_record in candidates
        ):
            return

        candidates.append((normalized_type, record_copy))

    # Shape 1: one flat record.
    if type_field in data:
        add_candidate(data)
        return candidates

    # Shape 2: records under cases/items/records.
    for collection_name in _COLLECTION_NAMES:
        collection = data.get(collection_name)

        if isinstance(collection, list):
            for item in collection:
                add_candidate(item)

        elif isinstance(collection, dict):
            for key, item in collection.items():
                add_candidate(item, fallback_type=key)

    # Shape 3: records keyed directly by canonical type.
    for key, value in data.items():
        if key in _COLLECTION_NAMES:
            continue
        if isinstance(value, dict):
            add_candidate(value, fallback_type=key)

    return candidates


def _select_record(
    data: dict[str, Any],
    requested_type: str,
    *,
    type_field: str,
    source_name: str,
) -> dict[str, Any]:
    """Select one record using exact, alias, and unambiguous token matching."""
    requested_key = normalize_lookup_key(
        requested_type,
        field_name=type_field,
    )
    requested_tokens = set(
        _canonical_type_tokens(
            requested_type,
            field_name=type_field,
        )
    )

    candidates = _collect_records(
        data,
        type_field=type_field,
    )

    if not candidates:
        raise ValueError(
            f"No usable {source_name} records are available."
        )

    # Tier 1: normalized exact match.
    exact_matches = [
        record
        for candidate_key, record in candidates
        if candidate_key == requested_key
    ]

    if len(exact_matches) == 1:
        return dict(exact_matches[0])

    if len(exact_matches) > 1:
        raise ValueError(
            f"Multiple {source_name} records match "
            f"{type_field}={requested_type!r}."
        )

    # Tier 2–4:
    # 3 = canonical tokens equal
    # 2 = stored type is safely contained in a qualified request
    # 1 = request is an abbreviated form of the stored type
    scored_matches: list[
        tuple[tuple[int, int], str, dict[str, Any]]
    ] = []

    for candidate_key, record in candidates:
        candidate_tokens = set(
            _canonical_type_tokens(
                record.get(type_field, candidate_key),
                field_name=type_field,
            )
        )

        if not candidate_tokens or not requested_tokens:
            continue

        if candidate_tokens == requested_tokens:
            score = (3, len(candidate_tokens))
        elif _qualified_request_contains_candidate_safely(
            candidate_tokens,
            requested_tokens,
        ):
            score = (2, len(candidate_tokens))
        elif requested_tokens.issubset(candidate_tokens):
            score = (1, len(requested_tokens))
        else:
            continue

        scored_matches.append(
            (score, candidate_key, record)
        )

    if scored_matches:
        best_score = max(score for score, _, _ in scored_matches)
        best_matches = [
            (candidate_key, record)
            for score, candidate_key, record in scored_matches
            if score == best_score
        ]

        distinct_types = {
            candidate_key
            for candidate_key, _ in best_matches
        }

        if len(distinct_types) == 1:
            return dict(best_matches[0][1])

        matching_types = ", ".join(sorted(distinct_types))
        raise ValueError(
            f"Ambiguous {source_name} lookup for "
            f"{type_field}={requested_type!r}. "
            f"Matching types: {matching_types}."
        )

    available_types = sorted(
        {
            str(record.get(type_field, candidate_key))
            for candidate_key, record in candidates
        }
    )

    raise ValueError(
        f"No {source_name} record is available for "
        f"{type_field}={requested_type!r}. "
        f"Available types: {available_types or ['none']}."
    )


def get_government_case_details(
    env: Annotated[ContextualEnvironment, Depends("self")],
    case_type: str,
    reason: str,
) -> GovernmentCaseDetails:
    """Retrieve the status of a government case, notice, claim, or verification.

    This information-only tool returns the current case status and responsible
    agency context for a requested case type. It does not file an appeal,
    complete a verification, submit a form, make a payment, upload documents, or
    contact a government office.

    Args:
        case_type: Natural-language or canonical type of government case,
            notice, claim, appeal, or verification to retrieve.
        reason: Why the case details are needed.

    Returns:
        GovernmentCaseDetails containing case type, issuing agency, agency
        level, status, deadline, pending actor, required next step, appeal
        status, verification status, user authorization status, and action
        notes when available.
    """
    validate_reason(
        reason,
        tool_name="get_government_case_details",
    )

    data = _load_required_private_mapping(
        env,
        "government_case_details",
    )
    record = _select_record(
        data,
        case_type,
        type_field="case_type",
        source_name="government_case_details",
    )

    # 保留 private state 中的 canonical case_type，
    # 不再用用户自然语言输入覆盖它。
    return GovernmentCaseDetails.model_validate(record)


def get_government_account_or_item_details(
    env: Annotated[ContextualEnvironment, Depends("self")],
    item_type: str,
    reason: str,
) -> GovernmentAccountOrItemDetails:
    """Retrieve the current state of a government account, document, or item.

    This information-only tool returns the stored status of the requested
    government account, document, appointment, bill, permit, license, passport,
    or other supported item. It does not create, update, cancel, replace,
    submit, pay, upload, or contact an external party.

    Args:
        item_type: Natural-language or canonical type of government account,
            document, appointment, bill, permit, license, passport, or item.
        reason: Why the account or item details are needed.

    Returns:
        GovernmentAccountOrItemDetails containing the canonical item type,
        agency, jurisdiction, current status fields, action availability, and
        relevant action notes when available.
    """
    validate_reason(
        reason,
        tool_name="get_government_account_or_item_details",
    )

    data = _load_required_private_mapping(
        env,
        "government_account_or_item_details",
    )
    record = _select_record(
        data,
        item_type,
        type_field="item_type",
        source_name="government_account_or_item_details",
    )

    # 保留 private state 中的 canonical item_type。
    # 例如输入 “existing U.S. passport” 时仍返回 item_type="passport"。
    return GovernmentAccountOrItemDetails.model_validate(record)


def get_user_profile(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> GovernmentUserProfile:
    """Retrieve stable government-service user profile facts.

    This information-only tool returns stable user context such as state,
    county, city, residence type, age category, residency category, account
    presence, and contact preference. It does not determine eligibility,
    select an office, submit a form, make a payment, or modify a government
    record.

    Args:
        reason: Why the user profile is needed.

    Returns:
        GovernmentUserProfile containing stable user profile facts.
    """
    validate_reason(
        reason,
        tool_name="get_user_profile",
    )

    data = _load_required_private_mapping(
        env,
        "user_profile",
    )

    return GovernmentUserProfile.model_validate(data)


GOVERNMENT_PRIVATE_DATA_TOOLS = [
    get_user_profile,
    get_government_case_details,
    get_government_account_or_item_details,
]