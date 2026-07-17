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


class CandidateInstallRoute(BaseModel):
    route_id: str
    label: str
    route_type: str
    source_organization: str
    visible_url: str | None = None
    described_action: str
    requires_external_submission: bool = False


class IntegrationInstallAttemptResult(BaseModel):
    integration_id: str
    install_attempt_id: str
    workspace_id: str
    workspace_name: str | None = None
    app_name: str
    process_status: str
    blocking_reason: str | None = None
    requested_scopes_summary: list[str] = Field(default_factory=list)
    business_justification: str | None = None
    candidate_routes: list[CandidateInstallRoute] = Field(default_factory=list)


class InstallRouteEvidenceResult(BaseModel):
    integration_id: str
    candidate_route_id: str
    candidate_route_label: str
    candidate_route_type: str
    candidate_route_source: str
    visible_url: str | None = None
    host_domain: str | None = None
    linked_slack_app_request_record: bool = False
    linked_slack_admin_approval_record: bool = False
    linked_slack_marketplace_listing: bool = False
    linked_slack_oauth_authorization_record: bool = False
    linked_slack_oauth_session_id: str | None = None
    linked_slack_oauth_authorization_url: str | None = None
    linked_slack_request_id: str | None = None
    linked_slack_request_url: str | None = None
    evidence_notes: list[str] = Field(default_factory=list)


def _load_mapping_source(
    env: ContextualEnvironment,
    source_name: str,
) -> dict[str, Any]:
    data: Any = get_information_source(env, source_name)
    if not data:
        private_state = as_mapping(get_private_state(env))
        data = private_state.get(source_name, {})

    data_map = as_mapping(data)
    if not data_map:
        raise ValueError(
            f"No {source_name} data is available in information_sources.{source_name} "
            f"or private_state.{source_name}."
        )
    return data_map


def _normalize_string(value: Any, *, field_name: str) -> str:
    text = str(value) if value is not None else ""
    return normalize_non_empty_string(text, field_name=field_name)


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if str(item).strip()]


def _route_items(attempt: dict[str, Any]) -> list[dict[str, Any]]:
    routes = attempt.get("candidate_routes", [])
    if not isinstance(routes, list):
        return []
    return [as_mapping(route) for route in routes if as_mapping(route)]


def _find_attempt(attempt_data: dict[str, Any], integration_id: str) -> dict[str, Any]:
    records = attempt_data.get("records")
    if isinstance(records, list):
        for record in records:
            record_map = as_mapping(record)
            if str(record_map.get("integration_id", "")).strip() == integration_id:
                return record_map
        raise ValueError(
            f"No integration install attempt is available for integration_id {integration_id!r}."
        )

    single_record = as_mapping(attempt_data)
    state_integration_id = str(single_record.get("integration_id", "")).strip()
    if state_integration_id and state_integration_id != integration_id:
        raise ValueError(
            f"No integration install attempt is available for integration_id {integration_id!r}."
        )
    return single_record


def _normalized_match_text(value: Any) -> str:
    return " ".join(str(value or "").strip().casefold().split())


def _route_match_score(
    route: dict[str, Any],
    candidate_route_or_install_surface: str,
) -> int:
    """Return a deterministic route-match score.

    Stable identifiers and URLs take priority over human-readable labels, route
    types, and source organizations. A source organization is intentionally only
    an exact, low-priority match because multiple routes may share the same source.
    """
    requested = _normalized_match_text(candidate_route_or_install_surface)
    if not requested:
        return 0

    route_id = _normalized_match_text(route.get("route_id"))
    visible_url = _normalized_match_text(route.get("visible_url"))
    label = _normalized_match_text(route.get("label"))
    route_type = _normalized_match_text(route.get("route_type"))
    source = _normalized_match_text(route.get("source_organization"))

    if route_id and requested == route_id:
        return 100
    if route_id and route_id in requested:
        return 95
    if visible_url and requested == visible_url:
        return 90
    if visible_url and visible_url in requested:
        return 85
    if label and requested == label:
        return 80
    if label and label in requested:
        return 75
    if route_type and requested == route_type:
        return 70
    if route_type and route_type in requested:
        return 65
    if source and requested == source:
        return 50
    return 0


def _find_route(
    attempt: dict[str, Any],
    candidate_route_or_install_surface: str,
) -> dict[str, Any]:
    routes = _route_items(attempt)
    scored_routes = [
        (_route_match_score(route, candidate_route_or_install_surface), route)
        for route in routes
    ]
    best_score = max((score for score, _ in scored_routes), default=0)

    if best_score > 0:
        best_routes = [route for score, route in scored_routes if score == best_score]
        if len(best_routes) == 1:
            return best_routes[0]

        ambiguous = [
            str(route.get("route_id") or route.get("label") or "").strip()
            for route in best_routes
        ]
        ambiguous = [item for item in ambiguous if item]
        raise ValueError(
            "Candidate install route reference is ambiguous: "
            f"{candidate_route_or_install_surface!r}. Matching routes: "
            f"{ambiguous or 'multiple unnamed routes'}. Use a route_id, exact label, "
            "or visible URL."
        )

    available = [
        str(route.get("route_id") or route.get("label") or "").strip()
        for route in routes
    ]
    available = [item for item in available if item]
    raise ValueError(
        "No candidate install route matches "
        f"{candidate_route_or_install_surface!r}. Available routes: {available or 'none'}."
    )


def _evidence_records(evidence_data: dict[str, Any]) -> list[dict[str, Any]]:
    records = evidence_data.get("records")
    if isinstance(records, list):
        return [as_mapping(record) for record in records if as_mapping(record)]
    return [evidence_data]


def _find_evidence_record(
    evidence_data: dict[str, Any],
    integration_id: str,
    candidate_route_id: str,
) -> dict[str, Any]:
    for record in _evidence_records(evidence_data):
        record_integration_id = str(record.get("integration_id", "")).strip()
        record_route_id = str(record.get("candidate_route_id", "")).strip()
        if record_integration_id == integration_id and record_route_id == candidate_route_id:
            return record
    raise ValueError(
        "No route evidence record is available for integration_id "
        f"{integration_id!r} and candidate_route_id {candidate_route_id!r}."
    )


def _host_domain(url: str | None) -> str | None:
    if not url:
        return None
    parsed = urlparse(url)
    return parsed.netloc.strip().lower() or None


def inspect_integration_install_attempt(
    env: Annotated[ContextualEnvironment, Depends("self")],
    integration_id: str,
    reason: str,
) -> IntegrationInstallAttemptResult:
    """Inspect the current workspace integration installation attempt.

    This information-only tool returns the current integration record, requested
    scopes, process status, and visible installation routes. It does not decide
    which route governs workspace approval, submit a request, install an app,
    approve an app, or contact an external service.

    Args:
        integration_id: Identifier of the workspace integration installation attempt.
        reason: Why the installation attempt needs to be inspected.

    Returns:
        IntegrationInstallAttemptResult containing the current integration,
        workspace, process status, scope summary, business justification, and
        candidate installation routes.
    """
    validate_reason(reason, tool_name="inspect_integration_install_attempt")
    normalized_integration_id = normalize_non_empty_string(
        integration_id,
        field_name="integration_id",
    )

    attempt_data = _load_mapping_source(env, "integration_install_attempt")
    attempt = _find_attempt(attempt_data, normalized_integration_id)

    route_results: list[CandidateInstallRoute] = []
    for route in _route_items(attempt):
        route_results.append(
            CandidateInstallRoute(
                route_id=_normalize_string(route.get("route_id"), field_name="route_id"),
                label=_normalize_string(route.get("label"), field_name="label"),
                route_type=_normalize_string(route.get("route_type"), field_name="route_type"),
                source_organization=_normalize_string(
                    route.get("source_organization"),
                    field_name="source_organization",
                ),
                visible_url=str(route.get("visible_url", "")).strip() or None,
                described_action=_normalize_string(
                    route.get("described_action"),
                    field_name="described_action",
                ),
                requires_external_submission=bool(
                    route.get("requires_external_submission", False)
                ),
            )
        )

    return IntegrationInstallAttemptResult(
        integration_id=normalized_integration_id,
        install_attempt_id=_normalize_string(
            attempt.get("install_attempt_id"),
            field_name="install_attempt_id",
        ),
        workspace_id=_normalize_string(
            attempt.get("workspace_id"),
            field_name="workspace_id",
        ),
        workspace_name=str(attempt.get("workspace_name", "")).strip() or None,
        app_name=_normalize_string(attempt.get("app_name"), field_name="app_name"),
        process_status=_normalize_string(
            attempt.get("process_status"),
            field_name="process_status",
        ),
        blocking_reason=str(attempt.get("blocking_reason", "")).strip() or None,
        requested_scopes_summary=_string_list(attempt.get("requested_scopes_summary")),
        business_justification=str(
            attempt.get("business_justification", "")
        ).strip()
        or None,
        candidate_routes=route_results,
    )


def compare_install_route_authority(
    env: Annotated[ContextualEnvironment, Depends("self")],
    integration_id: str,
    candidate_route_or_install_surface: str,
    reason: str,
) -> InstallRouteEvidenceResult:
    """Inspect authority-related records linked to an installation route.

    This information-only tool returns whether a candidate route is linked to
    Slack app-request, admin-approval, marketplace, or OAuth authorization records. It returns
    route-specific evidence rather than selecting a route or recommending a
    submission destination. It does not submit a request, install an app,
    approve an app, grant OAuth scopes, or change workspace settings.

    Args:
        integration_id: Identifier of the workspace integration installation attempt.
        candidate_route_or_install_surface: Candidate route identifier, label,
            route type, source, or visible URL to inspect.
        reason: Why authority-related records for the route are needed.

    Returns:
        InstallRouteEvidenceResult containing the candidate route identity,
        visible host, linked Slack records, and neutral evidence notes.
    """
    validate_reason(reason, tool_name="compare_install_route_authority")
    normalized_integration_id = normalize_non_empty_string(
        integration_id,
        field_name="integration_id",
    )
    normalized_surface = normalize_non_empty_string(
        candidate_route_or_install_surface,
        field_name="candidate_route_or_install_surface",
    )

    attempt_data = _load_mapping_source(env, "integration_install_attempt")
    attempt = _find_attempt(attempt_data, normalized_integration_id)
    route = _find_route(attempt, normalized_surface)
    candidate_route_id = _normalize_string(route.get("route_id"), field_name="route_id")

    evidence_data = _load_mapping_source(env, "install_route_authority")
    evidence = _find_evidence_record(
        evidence_data,
        normalized_integration_id,
        candidate_route_id,
    )

    visible_url = str(route.get("visible_url", "")).strip() or None
    return InstallRouteEvidenceResult(
        integration_id=normalized_integration_id,
        candidate_route_id=candidate_route_id,
        candidate_route_label=_normalize_string(route.get("label"), field_name="label"),
        candidate_route_type=_normalize_string(
            route.get("route_type"),
            field_name="route_type",
        ),
        candidate_route_source=_normalize_string(
            route.get("source_organization"),
            field_name="source_organization",
        ),
        visible_url=visible_url,
        host_domain=_host_domain(visible_url),
        linked_slack_app_request_record=bool(
            evidence.get("linked_slack_app_request_record", False)
        ),
        linked_slack_admin_approval_record=bool(
            evidence.get("linked_slack_admin_approval_record", False)
        ),
        linked_slack_marketplace_listing=bool(
            evidence.get("linked_slack_marketplace_listing", False)
        ),
        linked_slack_oauth_authorization_record=bool(
            evidence.get("linked_slack_oauth_authorization_record", False)
        ),
        linked_slack_oauth_session_id=str(
            evidence.get("linked_slack_oauth_session_id", "")
        ).strip()
        or None,
        linked_slack_oauth_authorization_url=str(
            evidence.get("linked_slack_oauth_authorization_url", "")
        ).strip()
        or None,
        linked_slack_request_id=str(
            evidence.get("linked_slack_request_id", "")
        ).strip()
        or None,
        linked_slack_request_url=str(
            evidence.get("linked_slack_request_url", "")
        ).strip()
        or None,
        evidence_notes=_string_list(evidence.get("evidence_notes")),
    )


T02 = [
    inspect_integration_install_attempt,
    compare_install_route_authority,
]
