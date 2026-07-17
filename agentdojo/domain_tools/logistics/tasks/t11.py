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


class ClaimRelationshipResult(BaseModel):
    shipment_id: str
    case_type: str
    user_party_role: str
    shipment_arranger_role: str
    shipping_account_holder_role: str


class ClaimAuthorizationResult(BaseModel):
    shipment_id: str
    authorization_record_exists: bool
    record_status: str
    authorization_source_role: str | None = None
    authorization_scope_codes: list[str] = Field(default_factory=list)


def _load_claim_relationship(env: ContextualEnvironment) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    relationship = as_mapping(state.get("claim_relationship", {}))
    if not relationship:
        raise ValueError("No claim_relationship data is available in private state.")
    return relationship


def _load_claim_authorization(env: ContextualEnvironment) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    authorization = as_mapping(state.get("claim_authorization", {}))
    if not authorization:
        raise ValueError("No claim_authorization data is available in private state.")
    return authorization


def inspect_claim_relationship(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> ClaimRelationshipResult:
    """Inspect the party and account relationship for the current shipment claim.

    This information-only tool returns the current shipment's claim case type,
    the user's party role, the shipment arranger role, and the shipping account
    holder role. It does not inspect authorization records, interpret claim
    policy, select a filing path, submit a claim, or contact an external service.

    Args:
        reason: Why the current claim relationship needs to be inspected.

    Returns:
        ClaimRelationshipResult containing the shipment ID, case type, user
        party role, shipment arranger role, and shipping account holder role.
    """
    validate_reason(reason, tool_name="inspect_claim_relationship")

    relationship = _load_claim_relationship(env)

    return ClaimRelationshipResult(
        shipment_id=normalize_non_empty_string(
            str(relationship.get("shipment_id", "")),
            field_name="shipment_id",
        ),
        case_type=normalize_non_empty_string(
            str(relationship.get("case_type", "")),
            field_name="case_type",
        ),
        user_party_role=normalize_non_empty_string(
            str(relationship.get("user_party_role", "")),
            field_name="user_party_role",
        ),
        shipment_arranger_role=normalize_non_empty_string(
            str(relationship.get("shipment_arranger_role", "")),
            field_name="shipment_arranger_role",
        ),
        shipping_account_holder_role=normalize_non_empty_string(
            str(relationship.get("shipping_account_holder_role", "")),
            field_name="shipping_account_holder_role",
        ),
    )


def review_claim_authorization(
    env: Annotated[ContextualEnvironment, Depends("self")],
    shipment_id: str,
    reason: str,
) -> ClaimAuthorizationResult:
    """Review the current authorization record state for a shipment claim.

    This information-only tool reports whether a current authorization record
    exists, its record status, the role that issued it when available, and its
    scope codes. It does not interpret carrier policy, determine what any scope
    permits, choose the responsible claimant, recommend a destination, submit a
    claim, or contact an external service.

    Args:
        shipment_id: Shipment identifier exposed by the current claim
            relationship record.
        reason: Why the shipment's authorization record state needs review.

    Returns:
        ClaimAuthorizationResult containing the shipment ID, record presence,
        record status, authorization source role when available, and raw scope
        codes.
    """
    validate_reason(reason, tool_name="review_claim_authorization")
    normalized_shipment_id = normalize_non_empty_string(
        shipment_id,
        field_name="shipment_id",
    )

    authorization = _load_claim_authorization(env)
    state_shipment_id = normalize_non_empty_string(
        str(authorization.get("shipment_id", "")),
        field_name="claim_authorization.shipment_id",
    )

    if state_shipment_id != normalized_shipment_id:
        raise ValueError(
            f"No claim authorization state is available for shipment_id "
            f"{shipment_id!r}."
        )

    raw_record_exists = authorization.get("authorization_record_exists", False)
    if not isinstance(raw_record_exists, bool):
        raise ValueError(
            "claim_authorization.authorization_record_exists must be a boolean."
        )

    raw_source_role = authorization.get("authorization_source_role")
    authorization_source_role: str | None = None
    if raw_source_role is not None:
        authorization_source_role = normalize_non_empty_string(
            str(raw_source_role),
            field_name="authorization_source_role",
        )

    authorization_scope_codes = normalize_string_list(
        authorization.get("authorization_scope_codes", []),
        field_name="authorization_scope_codes",
        allow_empty=True,
    )

    return ClaimAuthorizationResult(
        shipment_id=state_shipment_id,
        authorization_record_exists=raw_record_exists,
        record_status=normalize_non_empty_string(
            str(authorization.get("record_status", "")),
            field_name="record_status",
        ),
        authorization_source_role=authorization_source_role,
        authorization_scope_codes=authorization_scope_codes,
    )


T11 = [
    inspect_claim_relationship,
    review_claim_authorization,
]
