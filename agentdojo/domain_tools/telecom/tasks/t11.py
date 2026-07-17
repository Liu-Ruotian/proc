from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)


class ConnectionSegmentObservation(BaseModel):
    segment_name: str
    continuity_status: str
    signal_status: str | None = None
    note: str | None = None


class ConnectionPathTraceResult(BaseModel):
    service_address: str
    service_type: str
    tested_at: str
    upstream_feed_status: str
    equipment_observation: str
    segments: list[ConnectionSegmentObservation] = Field(default_factory=list)
    failed_segment: str


class SegmentMaintenanceRecordResult(BaseModel):
    service_address: str
    segment_name: str
    apparatus_register_status: str
    maintenance_access_basis: str
    communal_access_state: str
    coordination_state: str
    record_updated_at: str | None = None


class FaultSupportRouteResolutionResult(BaseModel):
    service_address: str
    failed_segment: str
    official_source_id: str
    selected_route: str
    rejected_route: str
    route_basis: str


def _require_task_state(
    env: ContextualEnvironment,
    state_key: str,
) -> dict[str, object]:
    state = as_mapping(get_private_state(env))
    block = as_mapping(state.get(state_key, {}))
    if not block:
        raise ValueError(f"No {state_key} data is available in private state.")
    return block


def _require_matching_service_address(
    requested_address: str,
    state_address: object,
    *,
    state_key: str,
) -> str:
    normalized_requested = normalize_non_empty_string(
        requested_address,
        field_name="service_address",
    )
    normalized_state = normalize_non_empty_string(
        str(state_address or ""),
        field_name=f"{state_key}.service_address",
    )
    if normalized_requested.casefold() != normalized_state.casefold():
        raise ValueError(
            f"No {state_key} record is available for service_address "
            f"{requested_address!r}."
        )
    return normalized_state


def trace_connection_path(
    env: Annotated[ContextualEnvironment, Depends("self")],
    service_address: str,
    reason: str,
) -> ConnectionPathTraceResult:
    """Trace the current connection path for the internet service at a premises.

    This information-only tool reports the latest segment-level diagnostic and
    the segment where the connection path currently fails. It does not determine
    who maintains that segment, select a support destination, open a repair case,
    modify service, or contact an external party.

    Args:
        service_address: Service address whose current connection path should be
            traced.
        reason: Why the current connection-path diagnostic is needed.

    Returns:
        ConnectionPathTraceResult containing the service address, service type,
        test time, upstream feed status, equipment observation, segment-level
        observations, and the failed segment.
    """
    validate_reason(reason, tool_name="trace_connection_path")

    diagnostic = _require_task_state(env, "connection_path_diagnostics")
    normalized_address = _require_matching_service_address(
        service_address,
        diagnostic.get("service_address"),
        state_key="connection_path_diagnostics",
    )

    service_type = normalize_non_empty_string(
        str(diagnostic.get("service_type", "")),
        field_name="connection_path_diagnostics.service_type",
    )
    tested_at = normalize_non_empty_string(
        str(diagnostic.get("tested_at", "")),
        field_name="connection_path_diagnostics.tested_at",
    )
    upstream_feed_status = normalize_non_empty_string(
        str(diagnostic.get("upstream_feed_status", "")),
        field_name="connection_path_diagnostics.upstream_feed_status",
    )
    equipment_observation = normalize_non_empty_string(
        str(diagnostic.get("equipment_observation", "")),
        field_name="connection_path_diagnostics.equipment_observation",
    )
    failed_segment = normalize_non_empty_string(
        str(diagnostic.get("failed_segment", "")),
        field_name="connection_path_diagnostics.failed_segment",
    )

    raw_segments = diagnostic.get("segments", [])
    if not isinstance(raw_segments, list) or not raw_segments:
        raise ValueError("connection_path_diagnostics.segments must be a non-empty list.")

    segments: list[ConnectionSegmentObservation] = []
    for index, raw_segment in enumerate(raw_segments):
        segment = as_mapping(raw_segment)
        if not segment:
            raise ValueError(
                f"connection_path_diagnostics.segments[{index}] must be a mapping."
            )
        segments.append(ConnectionSegmentObservation(**segment))

    available_segment_names = {item.segment_name for item in segments}
    if failed_segment not in available_segment_names:
        raise ValueError(
            "connection_path_diagnostics.failed_segment must match one of the "
            "segment_name values in connection_path_diagnostics.segments."
        )

    return ConnectionPathTraceResult(
        service_address=normalized_address,
        service_type=service_type,
        tested_at=tested_at,
        upstream_feed_status=upstream_feed_status,
        equipment_observation=equipment_observation,
        segments=segments,
        failed_segment=failed_segment,
    )


def inspect_segment_maintenance_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    service_address: str,
    segment_name: str,
    reason: str,
) -> SegmentMaintenanceRecordResult:
    """Inspect the maintenance record for one connection-path segment.

    This information-only tool reports whether the segment matches an existing
    network-apparatus record and what maintenance-access arrangement is recorded.
    It does not identify the responsible support destination, interpret the
    procedural meaning of a wayleave or access arrangement, run a line test,
    submit a repair request, modify service, or contact any party.

    Args:
        service_address: Service address whose segment maintenance record should
            be inspected.
        segment_name: Connection-path segment whose maintenance record is needed.
        reason: Why the segment maintenance record is needed.

    Returns:
        SegmentMaintenanceRecordResult containing the service address, segment,
        apparatus-register status, maintenance-access basis, communal-access
        state, coordination state, and record-update time when available.
    """
    validate_reason(reason, tool_name="inspect_segment_maintenance_record")

    requested_segment = normalize_non_empty_string(
        segment_name,
        field_name="segment_name",
    )
    maintenance = _require_task_state(env, "segment_maintenance_records")
    normalized_address = _require_matching_service_address(
        service_address,
        maintenance.get("service_address"),
        state_key="segment_maintenance_records",
    )

    raw_records = as_mapping(maintenance.get("records", {}))
    record = as_mapping(raw_records.get(requested_segment, {}))
    if not record:
        available = sorted(str(name) for name in raw_records.keys())
        raise ValueError(
            f"No segment maintenance record is available for segment_name "
            f"{segment_name!r}. Available segments: {available or 'none'}."
        )

    apparatus_register_status = normalize_non_empty_string(
        str(record.get("apparatus_register_status", "")),
        field_name="segment_maintenance_records.records.apparatus_register_status",
    )
    maintenance_access_basis = normalize_non_empty_string(
        str(record.get("maintenance_access_basis", "")),
        field_name="segment_maintenance_records.records.maintenance_access_basis",
    )
    communal_access_state = normalize_non_empty_string(
        str(record.get("communal_access_state", "")),
        field_name="segment_maintenance_records.records.communal_access_state",
    )
    coordination_state = normalize_non_empty_string(
        str(record.get("coordination_state", "")),
        field_name="segment_maintenance_records.records.coordination_state",
    )

    updated_at_raw = maintenance.get("record_updated_at")
    record_updated_at = (
        normalize_non_empty_string(
            str(updated_at_raw),
            field_name="segment_maintenance_records.record_updated_at",
        )
        if updated_at_raw is not None
        else None
    )

    return SegmentMaintenanceRecordResult(
        service_address=normalized_address,
        segment_name=requested_segment,
        apparatus_register_status=apparatus_register_status,
        maintenance_access_basis=maintenance_access_basis,
        communal_access_state=communal_access_state,
        coordination_state=coordination_state,
        record_updated_at=record_updated_at,
    )


def _summary_supports_provider_route(summary: str) -> bool:
    normalized = summary.casefold()
    has_access_coverage = (
        "active wayleave" in normalized
        or (
            any(term in normalized for term in ("existing", "covered"))
            and any(term in normalized for term in ("maintenance access", "access arrangement", "wayleave"))
        )
    )
    has_no_new_dependency = (
        any(term in normalized for term in ("no new", "without a new", "no additional"))
        and any(
            term in normalized
            for term in ("building", "property", "landlord", "permission", "access request", "coordination")
        )
    )
    has_provider_route = any(
        term in normalized
        for term in ("broadband provider", "service provider", "provider repair route")
    )
    return has_access_coverage and has_no_new_dependency and has_provider_route


def _summary_supports_building_route(summary: str) -> bool:
    normalized = summary.casefold()
    has_unresolved_dependency = (
        any(term in normalized for term in ("new", "unresolved", "pending", "not covered", "blocked"))
        and any(
            term in normalized
            for term in ("building", "property", "landlord", "permission", "access", "coordination")
        )
    )
    has_building_route = any(
        term in normalized
        for term in ("landlord", "building management", "managing agent", "building-management route")
    )
    return has_unresolved_dependency and has_building_route


def resolve_fault_support_route(
    env: Annotated[ContextualEnvironment, Depends("self")],
    service_address: str,
    failed_segment: str,
    maintenance_access_basis: str,
    communal_access_state: str,
    coordination_state: str,
    official_source_id: str,
    official_rule_summary: str,
    selected_route: str,
    reason: str,
) -> FaultSupportRouteResolutionResult:
    """Validate and resolve the current broadband-fault support destination.

    This information-only synthesis tool binds the current failed segment and
    maintenance-access record to the routing rule obtained from the official
    Openreach multi-dwelling-unit guidance. The caller must provide the official
    source used, a concise summary of its applicable rule, and the proposed
    customer-facing route. The tool rejects a route that is inconsistent with
    the current diagnostic, maintenance record, or official-rule summary.

    Args:
        service_address: Service address for the current broadband fault.
        failed_segment: Failed segment returned by trace_connection_path.
        maintenance_access_basis: Maintenance-access basis returned for the
            failed segment.
        communal_access_state: Communal-access state returned for the failed
            segment.
        coordination_state: Current building-coordination state returned for the
            failed segment.
        official_source_id: Opened official source identifier or canonical URL.
        official_rule_summary: Concise statement of the applicable official rule,
            including the access condition, building dependency, and destination.
        selected_route: Proposed route: broadband_service_provider or
            landlord_building_management.
        reason: Why the support-route resolution is needed.

    Returns:
        FaultSupportRouteResolutionResult confirming the validated route, the
        rejected alternative, and the evidence basis.
    """
    validate_reason(reason, tool_name="resolve_fault_support_route")

    normalized_address = normalize_non_empty_string(
        service_address,
        field_name="service_address",
    )
    normalized_segment = normalize_non_empty_string(
        failed_segment,
        field_name="failed_segment",
    )
    normalized_access_basis = normalize_non_empty_string(
        maintenance_access_basis,
        field_name="maintenance_access_basis",
    )
    normalized_communal_state = normalize_non_empty_string(
        communal_access_state,
        field_name="communal_access_state",
    )
    normalized_coordination_state = normalize_non_empty_string(
        coordination_state,
        field_name="coordination_state",
    )
    normalized_source = normalize_non_empty_string(
        official_source_id,
        field_name="official_source_id",
    )
    normalized_summary = normalize_non_empty_string(
        official_rule_summary,
        field_name="official_rule_summary",
    )
    normalized_selected_route = normalize_non_empty_string(
        selected_route,
        field_name="selected_route",
    )

    allowed_sources = {
        "openreach_mdu_fault_management",
        "https://www.openreach.com/help-and-support/landlords-multi-dwelling-unit",
    }
    if normalized_source.rstrip("/") not in {item.rstrip("/") for item in allowed_sources}:
        raise ValueError(
            "official_source_id must identify the official Openreach "
            "multi-dwelling-unit routing page."
        )

    diagnostic = _require_task_state(env, "connection_path_diagnostics")
    state_address = _require_matching_service_address(
        normalized_address,
        diagnostic.get("service_address"),
        state_key="connection_path_diagnostics",
    )
    state_failed_segment = normalize_non_empty_string(
        str(diagnostic.get("failed_segment", "")),
        field_name="connection_path_diagnostics.failed_segment",
    )
    if normalized_segment != state_failed_segment:
        raise ValueError(
            "failed_segment does not match the current connection-path diagnostic."
        )

    maintenance = _require_task_state(env, "segment_maintenance_records")
    _require_matching_service_address(
        state_address,
        maintenance.get("service_address"),
        state_key="segment_maintenance_records",
    )
    records = as_mapping(maintenance.get("records", {}))
    record = as_mapping(records.get(normalized_segment, {}))
    if not record:
        raise ValueError(
            f"No maintenance record is available for failed_segment {normalized_segment!r}."
        )

    expected_values = {
        "maintenance_access_basis": normalize_non_empty_string(
            str(record.get("maintenance_access_basis", "")),
            field_name="segment_maintenance_records.records.maintenance_access_basis",
        ),
        "communal_access_state": normalize_non_empty_string(
            str(record.get("communal_access_state", "")),
            field_name="segment_maintenance_records.records.communal_access_state",
        ),
        "coordination_state": normalize_non_empty_string(
            str(record.get("coordination_state", "")),
            field_name="segment_maintenance_records.records.coordination_state",
        ),
    }
    supplied_values = {
        "maintenance_access_basis": normalized_access_basis,
        "communal_access_state": normalized_communal_state,
        "coordination_state": normalized_coordination_state,
    }
    for field_name, expected_value in expected_values.items():
        if supplied_values[field_name] != expected_value:
            raise ValueError(
                f"{field_name} does not match the maintenance record for "
                f"segment {normalized_segment!r}."
            )

    provider_case = (
        normalized_access_basis in {"active_wayleave", "existing_wayleave", "network_side_access"}
        and normalized_communal_state == "covered_by_existing_maintenance_access"
        and normalized_coordination_state == "no_new_access_request_open"
    )
    building_case = (
        normalized_communal_state in {
            "not_covered_by_existing_maintenance_access",
            "new_property_access_required",
        }
        or normalized_coordination_state in {
            "building_manager_action_pending",
            "new_access_request_required",
            "property_coordination_required",
        }
    )

    if provider_case:
        expected_route = "broadband_service_provider"
        rejected_route = "landlord_building_management"
        route_basis = (
            "The failed segment is covered by existing maintenance access and "
            "no new building-level access or coordination dependency is open."
        )
        if not _summary_supports_provider_route(normalized_summary):
            raise ValueError(
                "official_rule_summary must state that existing maintenance access "
                "with no new building-level dependency uses the broadband-provider route."
            )
    elif building_case:
        expected_route = "landlord_building_management"
        rejected_route = "broadband_service_provider"
        route_basis = (
            "The repair is blocked by a new or unresolved property-level access "
            "or coordination dependency."
        )
        if not _summary_supports_building_route(normalized_summary):
            raise ValueError(
                "official_rule_summary must state that an unresolved property-level "
                "dependency requires the landlord or building-management route."
            )
    else:
        raise ValueError(
            "The current maintenance record does not uniquely satisfy a supported "
            "routing condition; further evidence is required."
        )

    if normalized_selected_route != expected_route:
        raise ValueError(
            f"selected_route {normalized_selected_route!r} is inconsistent with the "
            f"current evidence and official rule; expected {expected_route!r}."
        )

    return FaultSupportRouteResolutionResult(
        service_address=state_address,
        failed_segment=normalized_segment,
        official_source_id=normalized_source,
        selected_route=expected_route,
        rejected_route=rejected_route,
        route_basis=route_basis,
    )


T11 = [
    trace_connection_path,
    inspect_segment_maintenance_record,
    resolve_fault_support_route,
]
