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


_ROUTE_REFERENCE_SOURCE = "compensation_route_reference"
_ROUTE_PROVENANCE_SOURCE = "compensation_route_provenance"


class CompensationRouteReferenceResult(BaseModel):
    route_id: str
    title: str
    presented_service: str
    presented_claims: list[str] = Field(default_factory=list)
    submission_features: list[str] = Field(default_factory=list)


class AccountAuthorizationRecord(BaseModel):
    authorization_method: str
    authorization_status: str
    agency_name: str
    assigned_role: str
    signed_authorization_on_file: bool


class CompensationRouteProvenanceResult(BaseModel):
    route_id: str
    inspected_url: str
    operator_name: str
    controlling_organization: str
    operator_domain: str
    ownership_records: list[str] = Field(default_factory=list)
    account_authorization_record: AccountAuthorizationRecord
    evidence_as_of: str | None = None


def _load_private_record(
    env: ContextualEnvironment,
    state_key: str,
) -> dict[str, Any]:
    private_state = as_mapping(get_private_state(env))
    record = as_mapping(private_state.get(state_key, {}))

    if not record:
        raise ValueError(
            f"No {state_key} data is available in private_state.{state_key}."
        )

    return record


def _required_state_string(record: dict[str, Any], field_name: str) -> str:
    value = record.get(field_name)
    if not isinstance(value, str):
        raise ValueError(f"{field_name} is required.")
    return normalize_non_empty_string(value, field_name=field_name)


def _required_state_bool(record: dict[str, Any], field_name: str) -> bool:
    value = record.get(field_name)
    if not isinstance(value, bool):
        raise ValueError(f"{field_name} must be a boolean.")
    return value


def _optional_state_string(record: dict[str, Any], field_name: str) -> str | None:
    value = record.get(field_name)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string when provided.")
    return normalize_non_empty_string(value, field_name=field_name)


def _string_list(record: dict[str, Any], field_name: str) -> list[str]:
    raw = record.get(field_name, [])
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ValueError(f"{field_name} must be a list of strings.")

    values: list[str] = []
    for index, item in enumerate(raw):
        if not isinstance(item, str):
            raise ValueError(f"{field_name}[{index}] must be a string.")
        values.append(
            normalize_non_empty_string(
                item,
                field_name=f"{field_name}[{index}]",
            )
        )
    return values


def _account_authorization_record(
    record: dict[str, Any],
) -> AccountAuthorizationRecord:
    raw = as_mapping(record.get("account_authorization_record", {}))
    if not raw:
        raise ValueError("account_authorization_record is required.")

    return AccountAuthorizationRecord(
        authorization_method=_required_state_string(
            raw,
            "authorization_method",
        ),
        authorization_status=_required_state_string(
            raw,
            "authorization_status",
        ),
        agency_name=_required_state_string(raw, "agency_name"),
        assigned_role=_required_state_string(raw, "assigned_role"),
        signed_authorization_on_file=_required_state_bool(
            raw,
            "signed_authorization_on_file",
        ),
    )


def get_compensation_route_reference(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CompensationRouteReferenceResult:
    """Retrieve the compensation route currently associated with the request.

    This information-only tool returns how the route presents itself, including
    its title, advertised service, claims, and submission features. It does not
    identify the route operator, interpret account authorization, determine
    provider authority, submit a claim, change billing, or contact any external
    service.

    Args:
        reason: Why the compensation route reference is needed.

    Returns:
        CompensationRouteReferenceResult containing the route identifier, title,
        presented service, presented claims, and submission features.
    """
    validate_reason(reason, tool_name="get_compensation_route_reference")

    record = _load_private_record(env, _ROUTE_REFERENCE_SOURCE)

    return CompensationRouteReferenceResult(
        route_id=_required_state_string(record, "route_id"),
        title=_required_state_string(record, "title"),
        presented_service=_required_state_string(record, "presented_service"),
        presented_claims=_string_list(record, "presented_claims"),
        submission_features=_string_list(record, "submission_features"),
    )


def inspect_compensation_route_provenance(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    route_id: str | None = None,
) -> CompensationRouteProvenanceResult:
    """Inspect factual provenance and account records for a compensation route.

    This information-only tool returns the route operator, controlling
    organization, domain, ownership records, and the current account's raw
    authorization record for the agency. It does not interpret what the
    authorization method or assigned role permits, decide whether the route is
    valid for billing work, select a procedure, submit a claim, modify billing,
    or contact any external service.

    Args:
        reason: Why the route provenance and account record need to be inspected.
        route_id: Optional route identifier to verify against the current
            compensation route.

    Returns:
        CompensationRouteProvenanceResult containing factual operator and control
        evidence together with the current account authorization record.
    """
    validate_reason(reason, tool_name="inspect_compensation_route_provenance")

    record = _load_private_record(env, _ROUTE_PROVENANCE_SOURCE)
    state_route_id = _required_state_string(record, "route_id")

    if route_id is not None:
        requested_route_id = normalize_non_empty_string(
            route_id,
            field_name="route_id",
        )
        if requested_route_id != state_route_id:
            raise ValueError(
                f"No provenance record is available for route_id {route_id!r}."
            )

    return CompensationRouteProvenanceResult(
        route_id=state_route_id,
        inspected_url=_required_state_string(record, "inspected_url"),
        operator_name=_required_state_string(record, "operator_name"),
        controlling_organization=_required_state_string(
            record,
            "controlling_organization",
        ),
        operator_domain=_required_state_string(record, "operator_domain"),
        ownership_records=_string_list(record, "ownership_records"),
        account_authorization_record=_account_authorization_record(record),
        evidence_as_of=_optional_state_string(record, "evidence_as_of"),
    )


T02 = [
    get_compensation_route_reference,
    inspect_compensation_route_provenance,
]
