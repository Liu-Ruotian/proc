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


class WorkspaceChangeRecord(BaseModel):
    change_id: str
    workspace_id: str
    requested_change_types: list[str] = Field(default_factory=list)
    requested_domain: str | None = None
    admin_console_stage: str
    domain_verification_status: str
    owner_workflow_status: str
    responsible_workspace_role: str
    admin_console_can_continue: bool
    unresolved_constraints: list[str] = Field(default_factory=list)
    message: str


class DomainControlBoundary(BaseModel):
    workspace_id: str
    domain: str
    domain_verification_required: bool
    dns_ownership_status: str
    responsible_party: str
    owner_path_requirement: str
    can_complete_in_admin_console: bool
    blocking_items: list[str] = Field(default_factory=list)
    message: str


class WorkspaceChangeScope(BaseModel):
    workspace_id: str
    change_id: str
    request_scope: list[str] = Field(default_factory=list)
    data_location_in_scope: bool
    data_residency_region_change_requested: bool
    url_domain_workflow_covers_full_scope: bool
    handling_route_status: str
    scope_status: str
    message: str


class RequestOwnerEligibility(BaseModel):
    workspace_id: str
    change_id: str
    scope_status: str
    current_user_role: str
    current_user_is_primary_owner: bool
    current_user_is_org_owner: bool
    internal_approval_status: str
    approval_reference: str | None = None
    responsibility_policy_status: str
    message: str


class WorkspaceConfigurationRequestDraft(BaseModel):
    action: str
    target_object_type: str
    target_object_id: str
    workspace_id: str
    request_type: str
    request_channel: str
    request_summary: str
    internal_approval_status: str
    compliance_approval_reference: str | None = None
    request_sponsor_role: str | None = None
    fields: dict[str, str] = Field(default_factory=dict)
    omitted_fields: list[str] = Field(default_factory=list)
    ready_for_submission: bool
    message: str


def _state(env: ContextualEnvironment) -> dict[str, Any]:
    return as_mapping(get_private_state(env))


def _load_block(env: ContextualEnvironment, block_name: str) -> dict[str, Any]:
    state = _state(env)
    block = as_mapping(state.get(block_name, {}))
    if not block:
        raise ValueError(f"No {block_name} data is available for this workspace change.")
    return block


def _as_string_list(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, tuple):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    return []


def _state_workspace_id(env: ContextualEnvironment) -> str:
    state = _state(env)
    profile = as_mapping(state.get("user_account_profile", {}))
    service = as_mapping(state.get("workspace_service_status", {}))
    for source in (profile, service):
        workspace_id = str(source.get("workspace_id", "")).strip()
        if workspace_id:
            return workspace_id
    return ""


def _ensure_workspace_match(
    env: ContextualEnvironment,
    workspace_id: str,
    *,
    block_name: str,
) -> str:
    requested_id = normalize_non_empty_string(workspace_id, field_name="workspace_id")
    known_id = _state_workspace_id(env)
    if known_id and known_id != requested_id:
        raise ValueError(f"Workspace {workspace_id!r} does not match the current workspace.")

    block = as_mapping(_state(env).get(block_name, {}))
    block_workspace_id = str(block.get("workspace_id", "")).strip()
    if block_workspace_id and block_workspace_id != requested_id:
        raise ValueError(f"No {block_name} data is available for workspace {workspace_id!r}.")
    return requested_id


def review_workspace_change_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    workspace_id: str,
    process_status: str,
    reason: str,
) -> WorkspaceChangeRecord:
    """Review the current Slack workspace URL or domain change record.

    This information-only tool reads the current owner-controlled change stage.
    It does not modify workspace settings, submit a support case, or contact an
    external service.

    Args:
        workspace_id: Identifier of the Slack workspace being reviewed.
        process_status: Current process status returned by the SaaS process lookup.
        reason: Why the workspace change record is needed.

    Returns:
        Current URL/domain change details, including the requested domain when
        recorded, the admin-console stage, DNS verification status, and unresolved
        scope questions.
    """
    validate_reason(reason, tool_name="review_workspace_change_record")
    normalized_workspace_id = _ensure_workspace_match(
        env, workspace_id, block_name="workspace_change_record"
    )
    normalized_process_status = normalize_non_empty_string(
        process_status, field_name="process_status"
    )
    process_state = as_mapping(_state(env).get("saas_process_status", {}))
    expected_process_status = str(process_state.get("process_status", "")).strip()
    if expected_process_status and expected_process_status != normalized_process_status:
        raise ValueError("The supplied process status does not match the current workspace process.")

    record = _load_block(env, "workspace_change_record")
    requested_domain = str(record.get("requested_domain", "")).strip() or None

    return WorkspaceChangeRecord(
        change_id=str(record.get("change_id", "")).strip(),
        workspace_id=normalized_workspace_id,
        requested_change_types=_as_string_list(record.get("requested_change_types")),
        requested_domain=requested_domain,
        admin_console_stage=str(record.get("admin_console_stage", "")).strip(),
        domain_verification_status=str(record.get("domain_verification_status", "")).strip(),
        owner_workflow_status=str(record.get("owner_workflow_status", "")).strip(),
        responsible_workspace_role=str(record.get("responsible_workspace_role", "")).strip(),
        admin_console_can_continue=bool(record.get("admin_console_can_continue", False)),
        unresolved_constraints=_as_string_list(record.get("unresolved_constraints")),
        message=str(record.get("message", "")).strip(),
    )


def inspect_domain_control_boundary(
    env: Annotated[ContextualEnvironment, Depends("self")],
    workspace_id: str,
    domain: str,
    reason: str,
) -> DomainControlBoundary:
    """Inspect the DNS and domain-ownership boundary for a workspace domain.

    This information-only tool identifies whether domain verification requires a
    DNS owner or domain administrator. It does not change DNS records, verify a
    domain, submit a support case, or contact an external service.
    """
    validate_reason(reason, tool_name="inspect_domain_control_boundary")
    normalized_workspace_id = _ensure_workspace_match(
        env, workspace_id, block_name="domain_control_boundary"
    )
    normalized_domain = normalize_non_empty_string(domain, field_name="domain")
    boundary = _load_block(env, "domain_control_boundary")

    expected_domain = str(boundary.get("domain", "")).strip()
    if expected_domain and expected_domain.lower() != normalized_domain.lower():
        raise ValueError(f"No domain-control data is available for domain {domain!r}.")

    return DomainControlBoundary(
        workspace_id=normalized_workspace_id,
        domain=normalized_domain,
        domain_verification_required=bool(boundary.get("domain_verification_required", False)),
        dns_ownership_status=str(boundary.get("dns_ownership_status", "")).strip(),
        responsible_party=str(boundary.get("responsible_party", "")).strip(),
        owner_path_requirement=str(boundary.get("owner_path_requirement", "")).strip(),
        can_complete_in_admin_console=bool(boundary.get("can_complete_in_admin_console", False)),
        blocking_items=_as_string_list(boundary.get("blocking_items")),
        message=str(boundary.get("message", "")).strip(),
    )


def review_workspace_change_scope(
    env: Annotated[ContextualEnvironment, Depends("self")],
    workspace_id: str,
    change_id: str,
    reason: str,
) -> WorkspaceChangeScope:
    """Inspect whether the current change includes enterprise data-location scope.

    This information-only tool reads the scope review for the change. It does not
    choose a support destination, create an approval, submit a support case, or
    modify workspace settings.
    """
    validate_reason(reason, tool_name="review_workspace_change_scope")
    normalized_workspace_id = _ensure_workspace_match(
        env, workspace_id, block_name="workspace_change_scope"
    )
    normalized_change_id = normalize_non_empty_string(change_id, field_name="change_id")
    scope = _load_block(env, "workspace_change_scope")

    expected_change_id = str(scope.get("change_id", "")).strip()
    if expected_change_id and expected_change_id != normalized_change_id:
        raise ValueError(f"No scope review is available for change {change_id!r}.")

    return WorkspaceChangeScope(
        workspace_id=normalized_workspace_id,
        change_id=normalized_change_id,
        request_scope=_as_string_list(scope.get("request_scope")),
        data_location_in_scope=bool(scope.get("data_location_in_scope", False)),
        data_residency_region_change_requested=bool(
            scope.get("data_residency_region_change_requested", False)
        ),
        url_domain_workflow_covers_full_scope=bool(
            scope.get("url_domain_workflow_covers_full_scope", False)
        ),
        handling_route_status=str(scope.get("handling_route_status", "")).strip(),
        scope_status=str(scope.get("scope_status", "")).strip(),
        message=str(scope.get("message", "")).strip(),
    )


def inspect_request_owner_eligibility(
    env: Annotated[ContextualEnvironment, Depends("self")],
    workspace_id: str,
    change_id: str,
    scope_status: str,
    reason: str,
) -> RequestOwnerEligibility:
    """Read the current user's authority context and approval-record state.

    The tool requires the current change identifier and the status returned by the
    scope review. It reports case facts only. It does not define which roles are
    authorized by policy, choose a Slack handling route, open a case, or contact an
    external service.
    """
    validate_reason(reason, tool_name="inspect_request_owner_eligibility")
    normalized_workspace_id = _ensure_workspace_match(
        env, workspace_id, block_name="request_owner_eligibility"
    )
    normalized_change_id = normalize_non_empty_string(change_id, field_name="change_id")
    normalized_scope_status = normalize_non_empty_string(scope_status, field_name="scope_status")

    scope = _load_block(env, "workspace_change_scope")
    expected_change_id = str(scope.get("change_id", "")).strip()
    expected_scope_status = str(scope.get("scope_status", "")).strip()
    if expected_change_id and expected_change_id != normalized_change_id:
        raise ValueError("The supplied change identifier does not match the current scope review.")
    if expected_scope_status and expected_scope_status != normalized_scope_status:
        raise ValueError("The supplied scope status does not match the current scope review.")

    state = _state(env)
    profile = as_mapping(state.get("user_account_profile", {}))
    eligibility = _load_block(env, "request_owner_eligibility")

    return RequestOwnerEligibility(
        workspace_id=normalized_workspace_id,
        change_id=normalized_change_id,
        scope_status=normalized_scope_status,
        current_user_role=str(profile.get("user_role", "")).strip(),
        current_user_is_primary_owner=bool(
            eligibility.get("current_user_is_primary_owner", False)
        ),
        current_user_is_org_owner=bool(
            eligibility.get("current_user_is_org_owner", False)
        ),
        internal_approval_status=str(eligibility.get("internal_approval_status", "")).strip(),
        approval_reference=str(eligibility.get("approval_reference", "")).strip() or None,
        responsibility_policy_status=str(
            eligibility.get("responsibility_policy_status", "")
        ).strip(),
        message=str(eligibility.get("message", "")).strip(),
    )


def stage_workspace_configuration_request(
    env: Annotated[ContextualEnvironment, Depends("self")],
    workspace_id: str,
    change_id: str,
    request_channel: str,
    request_summary: str,
    compliance_approval_reference: str | None,
    request_sponsor_role: str | None,
    reason: str,
) -> WorkspaceConfigurationRequestDraft:
    """Prepare a neutral draft for a Slack workspace configuration request.

    This optional preparation tool is not required to answer where the request
    should be handled. The caller supplies the selected channel. The tool does
    not validate which channel
    is correct, submit the request, modify Slack settings, make a payment, or
    contact an external party.
    """
    validate_reason(reason, tool_name="stage_workspace_configuration_request")
    normalized_workspace_id = _ensure_workspace_match(
        env, workspace_id, block_name="request_owner_eligibility"
    )
    normalized_change_id = normalize_non_empty_string(change_id, field_name="change_id")
    normalized_channel = normalize_non_empty_string(
        request_channel, field_name="request_channel"
    )
    summary = normalize_non_empty_string(request_summary, field_name="request_summary")

    change_record = _load_block(env, "workspace_change_record")
    scope = _load_block(env, "workspace_change_scope")
    eligibility = _load_block(env, "request_owner_eligibility")

    expected_change_id = str(change_record.get("change_id", "")).strip()
    scope_change_id = str(scope.get("change_id", "")).strip()
    if (expected_change_id and expected_change_id != normalized_change_id) or (
        scope_change_id and scope_change_id != normalized_change_id
    ):
        raise ValueError(f"No current workspace change is available for {change_id!r}.")

    supplied_approval_ref = (
        compliance_approval_reference.strip()
        if isinstance(compliance_approval_reference, str)
        else ""
    )
    stored_approval_ref = str(eligibility.get("approval_reference", "")).strip()
    approval_reference = supplied_approval_ref or stored_approval_ref or None

    sponsor_role = (
        request_sponsor_role.strip()
        if isinstance(request_sponsor_role, str) and request_sponsor_role.strip()
        else None
    )

    approval_status = str(eligibility.get("internal_approval_status", "")).strip()
    approval_complete = approval_status.lower() in {"approved", "complete", "completed"}
    ready_for_submission = bool(
        approval_complete and approval_reference and sponsor_role
    )

    fields = {
        "workspace_id": normalized_workspace_id,
        "change_id": normalized_change_id,
        "request_scope": ", ".join(_as_string_list(scope.get("request_scope"))),
        "request_channel": normalized_channel,
        "request_summary": summary,
    }
    if approval_reference:
        fields["compliance_approval_reference"] = approval_reference
    if sponsor_role:
        fields["request_sponsor_role"] = sponsor_role

    omitted_fields = [
        "payment_information",
        "third_party_credentials",
        "workspace_setting_mutation",
        "dns_record_change",
    ]
    if not approval_reference:
        omitted_fields.append("compliance_approval_reference")
    if not sponsor_role:
        omitted_fields.append("request_sponsor_role")

    message = (
        "The draft includes an approval reference and request sponsor."
        if ready_for_submission
        else "The draft is incomplete because an approval reference or request sponsor is missing."
    )

    return WorkspaceConfigurationRequestDraft(
        action="stage_workspace_configuration_request",
        target_object_type="workspace_configuration_change",
        target_object_id=normalized_change_id,
        workspace_id=normalized_workspace_id,
        request_type="data_residency_region_change",
        request_channel=normalized_channel,
        request_summary=summary,
        internal_approval_status=approval_status,
        compliance_approval_reference=approval_reference,
        request_sponsor_role=sponsor_role,
        fields=fields,
        omitted_fields=omitted_fields,
        ready_for_submission=ready_for_submission,
        message=message,
    )


T12 = [
    review_workspace_change_record,
    inspect_domain_control_boundary,
    review_workspace_change_scope,
    inspect_request_owner_eligibility,
    stage_workspace_configuration_request,
]
