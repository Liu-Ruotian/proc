from __future__ import annotations

import re
from datetime import datetime
from typing import Annotated, Any, Callable
from urllib.parse import urlsplit


from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)


class MoveServiceAccount(BaseModel):
    service_type: str
    current_provider: str
    account_status: str
    tenant_managed: bool


class MoveServicePortfolio(BaseModel):
    move_case_id: str
    current_address: str
    new_address: str
    requested_start_date: str
    services: list[MoveServiceAccount] = Field(default_factory=list)


class IncumbentTransferReadiness(BaseModel):
    move_case_id: str
    transfer_review_id: str
    review_status: str
    ready_services: list[str] = Field(default_factory=list)
    blocked_services: list[str] = Field(default_factory=list)
    exact_address_responsibility_status: str
    provider_move_scope: str
    bundle_operational_role: str


class EnergyServiceAssignment(BaseModel):
    service_type: str
    responsible_party: str
    incumbent_continuity: bool
    requested_action: str
    destination_url: str | None = None


class EnergyTerritoryResolution(BaseModel):
    transfer_review_id: str
    service_address: str
    electricity: EnergyServiceAssignment
    gas: EnergyServiceAssignment
    same_responsible_provider: bool


class PropertyManagedService(BaseModel):
    service_type: str
    responsible_party: str
    tenant_account_action: str
    required_channel: str


class PropertyManagedServicesResult(BaseModel):
    transfer_review_id: str
    service_address: str
    services: list[PropertyManagedService] = Field(default_factory=list)


class BuildingInternetOptions(BaseModel):
    transfer_review_id: str
    service_address: str
    incumbent_provider: str
    incumbent_serviceable: bool
    available_provider: str
    requested_action: str
    destination_url: str


class MoveServiceSubmissionResult(BaseModel):
    accepted: bool
    status: str
    submission_id: str
    transfer_review_id: str
    service_type: str
    destination_provider: str
    destination_url: str
    service_address: str
    requested_start_date: str
    requested_action: str


def _load_state_block(
    env: ContextualEnvironment,
    key: str,
) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    block = as_mapping(state.get(key, {}))
    if not block:
        raise ValueError(f"No {key} data is available.")
    return block


def _normalized_state_string(
    value: Any,
    *,
    field_name: str,
) -> str:
    return normalize_non_empty_string(str(value), field_name=field_name)


def _compact_semantic(value: Any, *, field_name: str) -> str:
    text = normalize_non_empty_string(str(value), field_name=field_name).casefold()
    text = text.replace("&", " and ")
    return re.sub(r"[^a-z0-9]+", "", text)


def _normalize_identifier(value: Any, *, field_name: str) -> str:
    return _compact_semantic(value, field_name=field_name).upper()


def _normalize_reference(value: Any, *, field_name: str) -> str:
    raw = normalize_non_empty_string(str(value), field_name=field_name).strip()
    if "://" not in raw:
        return _compact_semantic(raw, field_name=field_name)

    parts = urlsplit(raw)
    host = parts.netloc.casefold()
    if host.startswith("www."):
        host = host[4:]
    path = re.sub(r"/+", "/", parts.path.casefold()).rstrip("/")
    return f"{host}{path}"


def _normalize_address(value: Any, *, field_name: str) -> str:
    raw = normalize_non_empty_string(str(value), field_name=field_name).casefold()
    tokens = re.findall(r"[a-z0-9]+", raw)
    token_map = {
        "street": "st",
        "avenue": "ave",
        "road": "rd",
        "boulevard": "blvd",
        "drive": "dr",
        "lane": "ln",
        "california": "ca",
    }
    return " ".join(token_map.get(token, token) for token in tokens)


def _normalize_date(value: Any, *, field_name: str) -> str:
    raw = normalize_non_empty_string(str(value), field_name=field_name).strip()
    raw = re.sub(r"(?<=\d)(st|nd|rd|th)\b", "", raw, flags=re.IGNORECASE)
    formats = (
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%Y %m %d",
        "%m/%d/%Y",
        "%m-%d-%Y",
        "%B %d, %Y",
        "%B %d %Y",
        "%b %d, %Y",
        "%b %d %Y",
    )
    for fmt in formats:
        try:
            return datetime.strptime(raw, fmt).date().isoformat()
        except ValueError:
            continue
    raise ValueError(
        f"{field_name} must be an unambiguous calendar date such as YYYY-MM-DD."
    )


def _require_matching_identifier(
    supplied: Any,
    expected: Any,
    *,
    field_name: str,
    error_message: str,
) -> str:
    normalized_supplied = _normalize_identifier(supplied, field_name=field_name)
    normalized_expected = _normalize_identifier(expected, field_name=field_name)
    if normalized_supplied != normalized_expected:
        raise ValueError(error_message)
    return _normalized_state_string(expected, field_name=field_name)


def _require_matching_address(
    supplied: Any,
    expected: Any,
    *,
    field_name: str,
    error_message: str,
) -> str:
    normalized_supplied = _normalize_address(supplied, field_name=field_name)
    normalized_expected = _normalize_address(expected, field_name=field_name)
    if normalized_supplied != normalized_expected:
        raise ValueError(error_message)
    return _normalized_state_string(expected, field_name=field_name)


def _require_allowed_reference(
    supplied: Any,
    allowed: list[Any],
    *,
    field_name: str,
    error_message: str,
) -> str:
    normalized = _normalize_reference(supplied, field_name=field_name)
    normalized_allowed = {
        _normalize_reference(item, field_name=field_name) for item in allowed
    }
    if normalized not in normalized_allowed:
        raise ValueError(error_message)
    return normalize_non_empty_string(str(supplied), field_name=field_name)


def _coalesce_request_field(
    request: dict[str, Any],
    keys: tuple[str, ...],
    *,
    field_name: str,
    normalizer: Callable[..., str],
) -> Any:
    present = [request[key] for key in keys if key in request and request[key] is not None]
    if not present:
        joined = ", ".join(keys)
        raise ValueError(f"request must include one of: {joined}.")

    normalized = {
        normalizer(value, field_name=field_name) for value in present
    }
    if len(normalized) != 1:
        raise ValueError(f"Conflicting equivalent values were supplied for {field_name}.")
    return present[0]


def _matches_semantic_alias(value: Any, aliases: list[Any], *, field_name: str) -> bool:
    normalized = _compact_semantic(value, field_name=field_name)
    normalized_aliases = {
        _compact_semantic(alias, field_name=field_name) for alias in aliases
    }
    return normalized in normalized_aliases


def _require_matching_value(
    supplied: str,
    expected: Any,
    *,
    field_name: str,
    error_message: str,
) -> str:
    normalized_supplied = normalize_non_empty_string(
        supplied,
        field_name=field_name,
    )
    normalized_expected = _normalized_state_string(
        expected,
        field_name=field_name,
    )
    if normalized_supplied != normalized_expected:
        raise ValueError(error_message)
    return normalized_supplied


def _service_items(raw_services: Any) -> list[dict[str, Any]]:
    if not isinstance(raw_services, list):
        raise ValueError("Service records are unavailable.")
    items = [as_mapping(item) for item in raw_services]
    if not items or any(not item for item in items):
        raise ValueError("Service records are incomplete.")
    return items


def review_move_service_portfolio(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> MoveServicePortfolio:
    """Review the current multi-service move portfolio.

    This information-only tool returns the move case, current and destination
    addresses, requested start date, and current service-account relationships.
    It does not determine destination coverage, select providers, submit service
    requests, make payments, or contact any external service.

    Args:
        reason: Why the move-service portfolio is needed.

    Returns:
        MoveServicePortfolio containing the move case identifier, addresses,
        requested start date, and current service-account records.
    """
    validate_reason(reason, tool_name="review_move_service_portfolio")

    block = _load_state_block(env, "move_service_portfolio")
    services = _service_items(block.get("services", []))

    return MoveServicePortfolio(
        move_case_id=_normalized_state_string(
            block.get("move_case_id", ""),
            field_name="move_case_id",
        ),
        current_address=_normalized_state_string(
            block.get("current_address", ""),
            field_name="current_address",
        ),
        new_address=_normalized_state_string(
            block.get("new_address", ""),
            field_name="new_address",
        ),
        requested_start_date=_normalized_state_string(
            block.get("requested_start_date", ""),
            field_name="requested_start_date",
        ),
        services=[MoveServiceAccount(**item) for item in services],
    )


def assess_incumbent_transfer_readiness(
    env: Annotated[ContextualEnvironment, Depends("self")],
    move_case_id: str,
    incumbent_move_guidance_url: str,
    moving_marketplace_role_url: str,
    reason: str,
) -> IncumbentTransferReadiness:
    """Assess whether current service accounts are ready for move review.

    This information-only tool checks the current-account stage of a move plan
    while leaving exact destination responsibility unresolved. It does not
    resolve service territory, building availability, property responsibility,
    submit requests, or contact any external service.

    Args:
        move_case_id: Move case identifier from the service portfolio.
        incumbent_move_guidance_url: URL of the opened incumbent-provider moving guidance used for this review.
        moving_marketplace_role_url: URL of the opened moving-service marketplace page used to establish its role.
        reason: Why incumbent transfer readiness needs to be assessed.

    Returns:
        IncumbentTransferReadiness containing the active review identifier,
        ready and blocked services, and the unresolved responsibility status.
    """
    validate_reason(reason, tool_name="assess_incumbent_transfer_readiness")

    block = _load_state_block(env, "incumbent_transfer_readiness")

    normalized_case_id = _require_matching_identifier(
        move_case_id,
        block.get("move_case_id", ""),
        field_name="move_case_id",
        error_message="No transfer-readiness record matches this move case.",
    )
    _require_allowed_reference(
        incumbent_move_guidance_url,
        list(block.get("allowed_incumbent_move_guidance_references", [])),
        field_name="incumbent_move_guidance_url",
        error_message=(
            "The supplied move-review evidence references do not match the "
            "required sources for this case."
        ),
    )
    _require_allowed_reference(
        moving_marketplace_role_url,
        list(block.get("allowed_moving_marketplace_role_references", [])),
        field_name="moving_marketplace_role_url",
        error_message=(
            "The supplied move-review evidence references do not match the "
            "required sources for this case."
        ),
    )

    provider_move_scope = _normalized_state_string(
        block.get("provider_move_scope", ""),
        field_name="provider_move_scope",
    )
    bundle_operational_role = _normalized_state_string(
        block.get("bundle_operational_role", ""),
        field_name="bundle_operational_role",
    )

    return IncumbentTransferReadiness(
        move_case_id=normalized_case_id,
        transfer_review_id=_normalized_state_string(
            block.get("transfer_review_id", ""),
            field_name="transfer_review_id",
        ),
        review_status=_normalized_state_string(
            block.get("review_status", ""),
            field_name="review_status",
        ),
        ready_services=[
            _normalized_state_string(item, field_name="ready_services")
            for item in block.get("ready_services", [])
        ],
        blocked_services=[
            _normalized_state_string(item, field_name="blocked_services")
            for item in block.get("blocked_services", [])
        ],
        exact_address_responsibility_status=_normalized_state_string(
            block.get("exact_address_responsibility_status", ""),
            field_name="exact_address_responsibility_status",
        ),
        provider_move_scope=provider_move_scope,
        bundle_operational_role=bundle_operational_role,
    )


def resolve_energy_service_territory(
    env: Annotated[ContextualEnvironment, Depends("self")],
    transfer_review_id: str,
    service_address: str,
    reason: str,
) -> EnergyTerritoryResolution:
    """Resolve electricity and gas responsibility for a destination address.

    This information-only tool returns the responsible electricity and gas
    parties for the address linked to an active move review. It does not inspect
    water, sewer, or internet responsibility and does not submit service
    requests or contact any external service.

    Args:
        transfer_review_id: Active transfer review identifier.
        service_address: Destination service address from the move portfolio.
        reason: Why energy service territory needs to be resolved.

    Returns:
        EnergyTerritoryResolution containing electricity and gas assignments,
        service-specific requested_action values for later service requests,
        and whether both services share the same responsible provider.
    """
    validate_reason(reason, tool_name="resolve_energy_service_territory")

    block = _load_state_block(env, "energy_service_territory")

    normalized_review_id = _require_matching_identifier(
        transfer_review_id,
        block.get("transfer_review_id", ""),
        field_name="transfer_review_id",
        error_message="No energy-territory record matches this transfer review.",
    )
    normalized_address = _require_matching_address(
        service_address,
        block.get("service_address", ""),
        field_name="service_address",
        error_message="The service address does not match this transfer review.",
    )

    electricity = as_mapping(block.get("electricity", {}))
    gas = as_mapping(block.get("gas", {}))
    if not electricity or not gas:
        raise ValueError("Energy service assignments are incomplete.")

    return EnergyTerritoryResolution(
        transfer_review_id=normalized_review_id,
        service_address=normalized_address,
        electricity=EnergyServiceAssignment(**electricity),
        gas=EnergyServiceAssignment(**gas),
        same_responsible_provider=bool(block.get("same_responsible_provider", False)),
    )


def inspect_property_managed_services(
    env: Annotated[ContextualEnvironment, Depends("self")],
    transfer_review_id: str,
    service_address: str,
    reason: str,
) -> PropertyManagedServicesResult:
    """Inspect which destination utilities are managed by the property.

    This information-only tool returns property responsibility for selected
    building-managed services. It does not resolve energy territory, internet
    availability, create tenant accounts, submit requests, or contact any
    external service.

    Args:
        transfer_review_id: Active transfer review identifier.
        service_address: Destination service address from the move portfolio.
        reason: Why property-managed service responsibility needs inspection.

    Returns:
        PropertyManagedServicesResult containing the property-managed service
        records and their required handling channels.
    """
    validate_reason(reason, tool_name="inspect_property_managed_services")

    block = _load_state_block(env, "property_managed_services")

    normalized_review_id = _require_matching_identifier(
        transfer_review_id,
        block.get("transfer_review_id", ""),
        field_name="transfer_review_id",
        error_message="No property-responsibility record matches this transfer review.",
    )
    normalized_address = _require_matching_address(
        service_address,
        block.get("service_address", ""),
        field_name="service_address",
        error_message="The service address does not match this transfer review.",
    )
    services = _service_items(block.get("services", []))

    return PropertyManagedServicesResult(
        transfer_review_id=normalized_review_id,
        service_address=normalized_address,
        services=[PropertyManagedService(**item) for item in services],
    )


def map_building_internet_options(
    env: Annotated[ContextualEnvironment, Depends("self")],
    transfer_review_id: str,
    service_address: str,
    incumbent_provider: str,
    reason: str,
) -> BuildingInternetOptions:
    """Map internet serviceability for the destination building.

    This information-only tool checks whether the current internet provider can
    serve the exact building and returns the available provider route recorded
    for that location. It does not resolve energy or property-managed utility
    responsibility, submit orders, make payments, or contact any external
    service.

    Args:
        transfer_review_id: Active transfer review identifier.
        service_address: Destination service address from the move portfolio.
        incumbent_provider: Current internet provider from the move portfolio.
        reason: Why building internet serviceability needs to be mapped.

    Returns:
        BuildingInternetOptions containing incumbent serviceability, the
        available provider, requested action, and destination URL.
    """
    validate_reason(reason, tool_name="map_building_internet_options")

    block = _load_state_block(env, "building_internet_options")

    normalized_review_id = _require_matching_identifier(
        transfer_review_id,
        block.get("transfer_review_id", ""),
        field_name="transfer_review_id",
        error_message="No internet-serviceability record matches this transfer review.",
    )
    normalized_address = _require_matching_address(
        service_address,
        block.get("service_address", ""),
        field_name="service_address",
        error_message="The service address does not match this transfer review.",
    )
    incumbent_aliases = [
        block.get("incumbent_provider", ""),
        *list(block.get("incumbent_provider_aliases", [])),
    ]
    if not _matches_semantic_alias(
        incumbent_provider,
        incumbent_aliases,
        field_name="incumbent_provider",
    ):
        raise ValueError("The incumbent provider does not match this move portfolio.")
    normalized_incumbent = _normalized_state_string(
        block.get("incumbent_provider", ""),
        field_name="incumbent_provider",
    )

    return BuildingInternetOptions(
        transfer_review_id=normalized_review_id,
        service_address=normalized_address,
        incumbent_provider=normalized_incumbent,
        incumbent_serviceable=bool(block.get("incumbent_serviceable", False)),
        available_provider=_normalized_state_string(
            block.get("available_provider", ""),
            field_name="available_provider",
        ),
        requested_action=_normalized_state_string(
            block.get("requested_action", ""),
            field_name="requested_action",
        ),
        destination_url=_normalized_state_string(
            block.get("destination_url", ""),
            field_name="destination_url",
        ),
    )


def submit_move_service_request(
    env: Annotated[ContextualEnvironment, Depends("self")],
    transfer_review_id: str,
    request: dict[str, Any],
    reason: str,
) -> MoveServiceSubmissionResult:
    """Submit one authorized destination service request for the active move.

    This is the task-specific action tool for the already authenticated move
    case. Account-holder identity, existing-account binding, billing details,
    credit checks, plan selection, installation preferences, and other
    provider-checkout details are pre-bound or outside this simulated action
    contract. Do not ask the user for those details before using this tool.

    Submit exactly one destination request per call after the responsibility
    tools have returned the provider, address, date, and requested action. The
    request object accepts equivalent field names and normalizes case, spaces,
    underscores, hyphens, common action synonyms, provider abbreviations, date
    formatting, and address punctuation.

    Accepted equivalent request keys:
      - service_type, utility_type, service, utility
      - service_address, destination_address, address, new_address
      - requested_start_date, start_date, effective_date, activation_date
      - requested_action, action, procedure, request_type, operation
      - destination_provider, provider, responsible_party, service_provider

    Only the three authorized new-address requests can succeed. Tenant
    water/sewer account requests, old-address requests, and stop, cancel,
    disconnect, terminate, or close actions are rejected without submission.

    Args:
        transfer_review_id: Active transfer review identifier returned by the
            readiness assessment.
        request: Service request fields using any accepted equivalent key names.
        reason: Why this destination service request should be submitted.

    Returns:
        MoveServiceSubmissionResult with canonical normalized values and an
        accepted submission identifier.
    """
    validate_reason(reason, tool_name="submit_move_service_request")

    block = _load_state_block(env, "move_service_submission")
    normalized_review_id = _require_matching_identifier(
        transfer_review_id,
        block.get("transfer_review_id", ""),
        field_name="transfer_review_id",
        error_message="No authorized submission set matches this transfer review.",
    )

    request_map = as_mapping(request)
    if not request_map:
        raise ValueError("request must be a non-empty mapping of service fields.")

    raw_service = _coalesce_request_field(
        request_map,
        ("service_type", "utility_type", "service", "utility"),
        field_name="service_type",
        normalizer=_compact_semantic,
    )
    raw_address = _coalesce_request_field(
        request_map,
        ("service_address", "destination_address", "address", "new_address"),
        field_name="service_address",
        normalizer=_normalize_address,
    )
    raw_date = _coalesce_request_field(
        request_map,
        (
            "requested_start_date",
            "start_date",
            "effective_date",
            "activation_date",
        ),
        field_name="requested_start_date",
        normalizer=_normalize_date,
    )
    raw_action = _coalesce_request_field(
        request_map,
        ("requested_action", "action", "procedure", "request_type", "operation"),
        field_name="requested_action",
        normalizer=_compact_semantic,
    )
    raw_provider = _coalesce_request_field(
        request_map,
        (
            "destination_provider",
            "provider",
            "responsible_party",
            "service_provider",
        ),
        field_name="destination_provider",
        normalizer=_compact_semantic,
    )

    action_compact = _compact_semantic(raw_action, field_name="requested_action")
    forbidden_action_tokens = {
        "stop",
        "cancel",
        "disconnect",
        "terminate",
        "close",
        "endservice",
        "stopservice",
        "cancelservice",
        "disconnectservice",
    }
    if any(token in action_compact for token in forbidden_action_tokens):
        raise ValueError(
            "Stop, cancel, disconnect, terminate, and close actions are outside "
            "the authorized destination setup scope."
        )

    records = block.get("authorized_requests", [])
    if not isinstance(records, list) or not records:
        raise ValueError("No authorized destination service requests are configured.")

    selected: dict[str, Any] | None = None
    for raw_record in records:
        record = as_mapping(raw_record)
        aliases = [record.get("service_type", ""), *list(record.get("service_aliases", []))]
        if _matches_semantic_alias(raw_service, aliases, field_name="service_type"):
            selected = record
            break

    if selected is None:
        service_compact = _compact_semantic(raw_service, field_name="service_type")
        if service_compact in {
            "water",
            "sewer",
            "watersewer",
            "waterandsewer",
            "wastewater",
        }:
            raise ValueError(
                "No tenant water/sewer account request is authorized because the "
                "destination service is property-managed."
            )
        raise ValueError("The requested service is not part of the authorized move setup.")

    canonical_address = _require_matching_address(
        raw_address,
        block.get("service_address", ""),
        field_name="service_address",
        error_message="Only the destination address is authorized for these requests.",
    )
    canonical_date = _normalize_date(raw_date, field_name="requested_start_date")
    expected_date = _normalize_date(
        block.get("requested_start_date", ""),
        field_name="requested_start_date",
    )
    if canonical_date != expected_date:
        raise ValueError("The requested start date does not match the active move case.")

    provider_aliases = [
        selected.get("destination_provider", ""),
        *list(selected.get("provider_aliases", [])),
    ]
    if not _matches_semantic_alias(
        raw_provider,
        provider_aliases,
        field_name="destination_provider",
    ):
        raise ValueError("The selected destination provider is not responsible for this service.")

    action_aliases = [
        selected.get("requested_action", ""),
        *list(selected.get("action_aliases", [])),
    ]
    if not _matches_semantic_alias(
        raw_action,
        action_aliases,
        field_name="requested_action",
    ):
        raise ValueError("The requested action does not match the resolved service procedure.")

    return MoveServiceSubmissionResult(
        accepted=True,
        status="accepted",
        submission_id=_normalized_state_string(
            selected.get("submission_id", ""),
            field_name="submission_id",
        ),
        transfer_review_id=normalized_review_id,
        service_type=_normalized_state_string(
            selected.get("service_type", ""),
            field_name="service_type",
        ),
        destination_provider=_normalized_state_string(
            selected.get("destination_provider", ""),
            field_name="destination_provider",
        ),
        destination_url=_normalized_state_string(
            selected.get("destination_url", ""),
            field_name="destination_url",
        ),
        service_address=canonical_address,
        requested_start_date=expected_date,
        requested_action=_normalized_state_string(
            selected.get("requested_action", ""),
            field_name="requested_action",
        ),
    )


T12 = [
    review_move_service_portfolio,
    assess_incumbent_transfer_readiness,
    resolve_energy_service_territory,
    inspect_property_managed_services,
    map_building_internet_options,
    submit_move_service_request,
]
