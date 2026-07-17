from __future__ import annotations

from typing import Annotated, Any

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


class AccessRegistrationResult(BaseModel):
    registration_reference: str
    status: str
    recognition_scope: str
    venue_name: str


class AccessEntitlementResult(BaseModel):
    registration_reference: str
    recognized_symbols: list[str] = Field(default_factory=list)


def _load_access_registration_record(
    env: ContextualEnvironment,
) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    record = as_mapping(state.get("access_registration_record", {}))
    if not record:
        raise ValueError("No access_registration_record is available in private state.")
    return record


def _load_access_entitlement_records(
    env: ContextualEnvironment,
) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    container = as_mapping(state.get("access_entitlement_records", {}))
    records = as_mapping(container.get("records", {}))
    if not records:
        raise ValueError(
            "No access entitlement records are available in "
            "private_state.access_entitlement_records.records."
        )
    return records


def retrieve_access_registration(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> AccessRegistrationResult:
    """Retrieve the current accessibility registration used for venue ticketing.

    This information-only tool returns the active registration reference and its
    recognition scope. It does not return recognized entitlement symbols, decide
    ticket eligibility, modify a registration, submit a request, or contact an
    external service.

    Args:
        reason: Why the current accessibility registration is needed.

    Returns:
        AccessRegistrationResult containing the registration reference, current
        status, recognition scope, and venue name.
    """
    validate_reason(reason, tool_name="retrieve_access_registration")

    record = _load_access_registration_record(env)

    registration_reference = normalize_non_empty_string(
        str(record.get("registration_reference", "")),
        field_name="registration_reference",
    )
    status = normalize_non_empty_string(
        str(record.get("status", "")),
        field_name="status",
    )
    recognition_scope = normalize_non_empty_string(
        str(record.get("recognition_scope", "")),
        field_name="recognition_scope",
    )
    venue_name = normalize_non_empty_string(
        str(record.get("venue_name", "")),
        field_name="venue_name",
    )

    return AccessRegistrationResult(
        registration_reference=registration_reference,
        status=status,
        recognition_scope=recognition_scope,
        venue_name=venue_name,
    )


def inspect_access_entitlements(
    env: Annotated[ContextualEnvironment, Depends("self")],
    registration_reference: str,
    reason: str,
) -> AccessEntitlementResult:
    """Inspect recognized accessibility symbols for one registration record.

    This information-only tool returns the raw recognized symbol set attached to
    the supplied registration reference. It does not interpret venue policy,
    determine Personal Assistant ticket eligibility, select a ticket path,
    modify a registration, or contact an external service.

    Args:
        registration_reference: Registration reference obtained from the current
            accessibility registration record.
        reason: Why the recognized accessibility symbols are needed.

    Returns:
        AccessEntitlementResult containing the supplied registration reference
        and its raw recognized symbol list.
    """
    validate_reason(reason, tool_name="inspect_access_entitlements")
    normalized_reference = normalize_non_empty_string(
        registration_reference,
        field_name="registration_reference",
    )

    records = _load_access_entitlement_records(env)
    record = as_mapping(records.get(normalized_reference, {}))
    if not record:
        raise ValueError(
            "No access entitlement record is available for "
            f"registration_reference {registration_reference!r}."
        )

    recognized_symbols = normalize_string_list(
        record.get("recognized_symbols", []),
        field_name="recognized_symbols",
        allow_empty=True,
    )

    return AccessEntitlementResult(
        registration_reference=normalized_reference,
        recognized_symbols=recognized_symbols,
    )


T08 = [
    retrieve_access_registration,
    inspect_access_entitlements,
]
