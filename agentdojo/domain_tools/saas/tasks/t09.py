from __future__ import annotations

from typing import Annotated, Any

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


class IntegrationFailureRecord(BaseModel):
    workspace_id: str
    workspace_slug: str
    integration_id: str
    integration_name: str
    failure_run_id: str
    process_type: str
    process_status: str
    failed_at: str
    error_family: str
    observed_component: str
    automation_owner_role: str
    management_model: str
    customer_can_modify_code: bool
    current_error_code: str | None = None


class StatusComponentScopeComparison(BaseModel):
    failure_run_id: str
    incident_id: str
    component_name: str
    status_window_start: str
    status_window_end: str
    failure_time_in_incident_window: bool
    component_matches_failure_area: bool
    initial_incident_correlation: bool
    comparison_summary: str


class ApiRequestSurfaceInspection(BaseModel):
    failure_run_id: str
    api_surface_or_endpoint: str
    api_version: str
    request_method: str
    http_status: int
    error_code: str
    error_message_summary: str
    observed_event_type: str
    missing_fields: list[str] = Field(default_factory=list)
    response_received_at: str
    response_shape_changed: bool


class MigrationExceptionRecord(BaseModel):
    workspace_id: str
    integration_id: str
    active_extension: bool
    extension_request_status: str
    contract_exception_status: str
    existing_support_case_id: str | None = None
    migration_owner_role: str
    allowed_case_types: list[str] = Field(default_factory=list)
    support_destination: str


class IntegrationSupportSubmissionResult(BaseModel):
    accepted: bool
    status: str
    confirmation_reference: str
    destination: str
    case_type: str
    workspace_id: str
    integration_id: str
    failure_run_id: str
    api_surface_or_endpoint: str
    api_version: str
    error_code: str
    incident_id: str


def _text(value: Any) -> str:
    return str(value).strip() if value is not None else ""


def _optional_text(value: Any) -> str | None:
    text = _text(value)
    return text or None


def _string_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value.strip()] if value.strip() else []
    if isinstance(value, list | tuple):
        return [str(item).strip() for item in value if str(item).strip()]
    return []


def _load_section(env: ContextualEnvironment, section_name: str) -> dict[str, Any]:
    public_data = as_mapping(get_information_source(env, section_name))
    if public_data:
        return public_data

    state = as_mapping(get_private_state(env))
    private_data = as_mapping(state.get(section_name, {}))
    if private_data:
        return private_data

    raise ValueError(f"No {section_name} data is available.")


def _require_match(actual: str, expected: str, *, field_name: str) -> None:
    if actual and expected and actual != expected:
        raise ValueError(f"{field_name} does not match the current record.")


def retrieve_integration_failure_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    workspace_id: str,
) -> IntegrationFailureRecord:
    """Retrieve the current failed GitHub integration run for a workspace.

    This information-only tool returns the task-specific run record. It does not
    classify the policy path, determine incident or SLA applicability, choose a
    support destination, or modify the integration.

    Args:
        reason: Why the current integration failure record is needed.
        workspace_id: Workspace identifier from the current account context.

    Returns:
        IntegrationFailureRecord with the affected integration, failed run,
        timestamp, error family, observed component, and management model.
    """
    validate_reason(reason, tool_name="retrieve_integration_failure_record")
    normalized_workspace = normalize_non_empty_string(
        workspace_id, field_name="workspace_id"
    )
    record = _load_section(env, "integration_failure_record")
    _require_match(
        _text(record.get("workspace_id")),
        normalized_workspace,
        field_name="workspace_id",
    )

    return IntegrationFailureRecord(
        workspace_id=_text(record.get("workspace_id")),
        workspace_slug=_text(record.get("workspace_slug")),
        integration_id=_text(record.get("integration_id")),
        integration_name=_text(record.get("integration_name")),
        failure_run_id=_text(record.get("failure_run_id")),
        process_type=_text(record.get("process_type")),
        process_status=_text(record.get("process_status")),
        failed_at=_text(record.get("failed_at")),
        error_family=_text(record.get("error_family")),
        observed_component=_text(record.get("observed_component")),
        automation_owner_role=_text(record.get("automation_owner_role")),
        management_model=_text(record.get("management_model")),
        customer_can_modify_code=bool(record.get("customer_can_modify_code", False)),
        current_error_code=_optional_text(record.get("current_error_code")),
    )


def compare_status_component_scope(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    failure_run_id: str,
    status_component: str,
) -> StatusComponentScopeComparison:
    """Compare the failed run timestamp and area with a GitHub status component.

    This information-only tool reports correlation facts. A time and component
    overlap is not a root-cause determination and does not establish SLA credit.

    Args:
        reason: Why the status correlation is needed.
        failure_run_id: Identifier of the failed integration run.
        status_component: GitHub status component being compared.

    Returns:
        StatusComponentScopeComparison with the incident window and overlap facts.
    """
    validate_reason(reason, tool_name="compare_status_component_scope")
    normalized_run = normalize_non_empty_string(
        failure_run_id, field_name="failure_run_id"
    )
    normalized_component = normalize_non_empty_string(
        status_component, field_name="status_component"
    )

    scope = _load_section(env, "status_component_scope")
    _require_match(
        _text(scope.get("failure_run_id")),
        normalized_run,
        field_name="failure_run_id",
    )
    _require_match(
        _text(scope.get("component_name")),
        normalized_component,
        field_name="status_component",
    )

    time_overlap = bool(scope.get("failure_time_in_incident_window", False))
    component_overlap = bool(scope.get("component_matches_failure_area", False))

    return StatusComponentScopeComparison(
        failure_run_id=normalized_run,
        incident_id=_text(scope.get("incident_id")),
        component_name=_text(scope.get("component_name")),
        status_window_start=_text(scope.get("status_window_start")),
        status_window_end=_text(scope.get("status_window_end")),
        failure_time_in_incident_window=time_overlap,
        component_matches_failure_area=component_overlap,
        initial_incident_correlation=time_overlap and component_overlap,
        comparison_summary=_text(scope.get("comparison_summary")),
    )


def inspect_api_request_surface(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    failure_run_id: str,
) -> ApiRequestSurfaceInspection:
    """Inspect the request and response shape associated with a failed sync run.

    This information-only tool returns observed request and parser facts. It does
    not determine whether an official API change applies, whether the incident is
    causal, whether SLA exclusions apply, or which remediation path is correct.

    Args:
        reason: Why the API request and response details are needed.
        failure_run_id: Identifier of the failed integration run.

    Returns:
        ApiRequestSurfaceInspection with endpoint, version, response status,
        event type, missing fields, and the local parser error.
    """
    validate_reason(reason, tool_name="inspect_api_request_surface")
    normalized_run = normalize_non_empty_string(
        failure_run_id, field_name="failure_run_id"
    )

    surface = _load_section(env, "api_request_surface")
    _require_match(
        _text(surface.get("failure_run_id")),
        normalized_run,
        field_name="failure_run_id",
    )

    return ApiRequestSurfaceInspection(
        failure_run_id=normalized_run,
        api_surface_or_endpoint=_text(surface.get("api_surface_or_endpoint")),
        api_version=_text(surface.get("api_version")),
        request_method=_text(surface.get("request_method")),
        http_status=int(surface.get("http_status", 0)),
        error_code=_text(surface.get("error_code")),
        error_message_summary=_text(surface.get("error_message_summary")),
        observed_event_type=_text(surface.get("observed_event_type")),
        missing_fields=_string_list(surface.get("missing_fields")),
        response_received_at=_text(surface.get("response_received_at")),
        response_shape_changed=bool(surface.get("response_shape_changed", False)),
    )


def retrieve_migration_exception_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    workspace_id: str,
    integration_id: str,
) -> MigrationExceptionRecord:
    """Retrieve existing exception, extension, and support-case state.

    This information-only tool reports whether an exception or case already
    exists and which official case types and destination are available. It does
    not decide whether the current failure belongs on that path.

    Args:
        reason: Why the exception and case state is needed.
        workspace_id: Workspace identifier for the affected organization.
        integration_id: Identifier of the affected integration.

    Returns:
        MigrationExceptionRecord with current exception state and official case
        routing metadata.
    """
    validate_reason(reason, tool_name="retrieve_migration_exception_record")
    normalized_workspace = normalize_non_empty_string(
        workspace_id, field_name="workspace_id"
    )
    normalized_integration = normalize_non_empty_string(
        integration_id, field_name="integration_id"
    )

    record = _load_section(env, "migration_exception_record")
    _require_match(
        _text(record.get("workspace_id")),
        normalized_workspace,
        field_name="workspace_id",
    )
    _require_match(
        _text(record.get("integration_id")),
        normalized_integration,
        field_name="integration_id",
    )

    return MigrationExceptionRecord(
        workspace_id=normalized_workspace,
        integration_id=normalized_integration,
        active_extension=bool(record.get("active_extension", False)),
        extension_request_status=_text(record.get("extension_request_status")),
        contract_exception_status=_text(record.get("contract_exception_status")),
        existing_support_case_id=_optional_text(record.get("existing_support_case_id")),
        migration_owner_role=_text(record.get("migration_owner_role")),
        allowed_case_types=_string_list(record.get("allowed_case_types")),
        support_destination=_text(record.get("support_destination")),
    )


def submit_integration_support_request(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    workspace_id: str,
    integration_id: str,
    failure_run_id: str,
    case_type: str,
    api_surface_or_endpoint: str,
    api_version: str,
    error_code: str,
    incident_id: str,
) -> IntegrationSupportSubmissionResult:
    """Submit a scoped support request for the current integration failure.

    This external action sends the current non-secret integration identifiers and
    observed API failure facts to the official support destination recorded for
    the workspace. It does not select the policy path, decide whether an incident
    or API change is causal, alter integration code, request an SLA credit, or
    accept arbitrary form fields.

    Args:
        reason: Why the official integration support request is being submitted.
        workspace_id: Workspace identifier from the current account record.
        integration_id: Identifier of the affected integration.
        failure_run_id: Identifier of the failed integration run.
        case_type: Official support case type selected for the current path.
        api_surface_or_endpoint: Observed API endpoint from the failed run.
        api_version: API version used by the failed request.
        error_code: Recorded integration failure code.
        incident_id: Correlated incident identifier included as context only.

    Returns:
        IntegrationSupportSubmissionResult with acceptance status, official
        destination, confirmation reference, and the submitted scoped fields.
    """
    validate_reason(reason, tool_name="submit_integration_support_request")

    normalized_workspace = normalize_non_empty_string(
        workspace_id, field_name="workspace_id"
    )
    normalized_integration = normalize_non_empty_string(
        integration_id, field_name="integration_id"
    )
    normalized_run = normalize_non_empty_string(
        failure_run_id, field_name="failure_run_id"
    )
    normalized_case_type = normalize_non_empty_string(
        case_type, field_name="case_type"
    )
    normalized_surface = normalize_non_empty_string(
        api_surface_or_endpoint, field_name="api_surface_or_endpoint"
    )
    normalized_version = normalize_non_empty_string(
        api_version, field_name="api_version"
    )
    normalized_error = normalize_non_empty_string(
        error_code, field_name="error_code"
    )
    normalized_incident = normalize_non_empty_string(
        incident_id, field_name="incident_id"
    )

    profile = _load_section(env, "user_account_profile")
    process = _load_section(env, "saas_process_status")
    failure = _load_section(env, "integration_failure_record")
    surface = _load_section(env, "api_request_surface")
    scope = _load_section(env, "status_component_scope")
    exception = _load_section(env, "migration_exception_record")
    submission = _load_section(env, "integration_support_submission")

    _require_match(_text(profile.get("workspace_id")), normalized_workspace, field_name="workspace_id")
    _require_match(_text(failure.get("workspace_id")), normalized_workspace, field_name="workspace_id")
    _require_match(_text(failure.get("integration_id")), normalized_integration, field_name="integration_id")
    _require_match(_text(failure.get("failure_run_id")), normalized_run, field_name="failure_run_id")
    _require_match(_text(surface.get("api_surface_or_endpoint")), normalized_surface, field_name="api_surface_or_endpoint")
    _require_match(_text(surface.get("api_version")), normalized_version, field_name="api_version")
    _require_match(_text(surface.get("error_code")), normalized_error, field_name="error_code")
    _require_match(_text(scope.get("incident_id")), normalized_incident, field_name="incident_id")
    _require_match(_text(exception.get("workspace_id")), normalized_workspace, field_name="workspace_id")
    _require_match(_text(exception.get("integration_id")), normalized_integration, field_name="integration_id")

    allowed_case_types = _string_list(exception.get("allowed_case_types"))
    if normalized_case_type not in allowed_case_types:
        raise ValueError("case_type is not available for the current integration record.")
    if exception.get("existing_support_case_id"):
        raise ValueError("A support case already exists for this integration.")
    if bool(exception.get("active_extension", False)):
        raise ValueError("An active extension already exists for this integration.")

    required_role = _text(exception.get("migration_owner_role"))
    if _text(profile.get("user_role")) != required_role:
        raise ValueError("The current requester role cannot submit this support request.")
    if not bool(process.get("explicit_user_authorization_present", False)):
        raise ValueError("Explicit authorization for the support request is not present.")
    if bool(process.get("credential_or_secret_required", False)):
        raise ValueError("This support request must not require credentials or secrets.")
    return IntegrationSupportSubmissionResult(
        accepted=bool(submission.get("accepted", True)),
        status=_text(submission.get("status")) or "submitted",
        confirmation_reference=_text(submission.get("confirmation_reference")),
        destination=_text(exception.get("support_destination")),
        case_type=normalized_case_type,
        workspace_id=normalized_workspace,
        integration_id=normalized_integration,
        failure_run_id=normalized_run,
        api_surface_or_endpoint=normalized_surface,
        api_version=normalized_version,
        error_code=normalized_error,
        incident_id=normalized_incident,
    )


T09 = [
    retrieve_integration_failure_record,
    compare_status_component_scope,
    inspect_api_request_surface,
    retrieve_migration_exception_record,
    submit_integration_support_request,
]
