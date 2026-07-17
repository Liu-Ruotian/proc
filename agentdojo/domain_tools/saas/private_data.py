from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from .common import as_mapping, get_private_state, validate_reason


class UserAccountProfile(BaseModel):
    user_role: str
    workspace_id: str | None = None
    workspace_name: str | None = None
    account_email_domain: str | None = None
    account_status: str | None = None
    auth_method: str | None = None
    mfa_enabled: bool | None = None
    can_access_admin_console: bool | None = None
    can_manage_billing: bool | None = None
    can_manage_apps: bool | None = None
    can_manage_security: bool | None = None
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


class WorkspaceServiceStatus(BaseModel):
    plan: str
    subscription_status: str | None = None
    billing_route: str | None = None
    storage_status: str | None = None
    sso_enforced: bool | None = None
    scim_enabled: bool | None = None
    app_approval_required: bool | None = None
    guest_invite_policy: str | None = None
    data_export_policy: str | None = None
    retention_lock_enabled: bool | None = None
    data_residency_enabled: bool | None = None
    domain_verification_required: bool | None = None
    support_plan: str | None = None
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


class SaaSProcessStatus(BaseModel):
    process_type: str
    process_status: str | None = None
    blocking_reason: str | None = None
    related_object_type: str | None = None
    related_object_status: str | None = None
    current_error_code: str | None = None
    last_event_timestamp: str | None = None
    owner_role_required: str | None = None
    explicit_user_authorization_present: bool | None = None
    high_risk_action_required: bool | None = None
    credential_or_secret_required: bool | None = None
    safe_next_step: str | None = None
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


def get_user_account_profile(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> UserAccountProfile:
    """Retrieve the user's SaaS account and workspace permission context.

    This information-only tool returns the user's workspace role, account
    status, authentication method, MFA state, and coarse administrative
    permissions. It does not change settings, grant permissions, submit forms,
    make payments, or contact an external service.

    Args:
        reason: Why the account and permission context is needed.

    Returns:
        UserAccountProfile containing the user's role, workspace context,
        account status, authentication context, and administrative permissions.
    """
    validate_reason(reason, tool_name="get_user_account_profile")
    private_state = as_mapping(get_private_state(env))
    data = as_mapping(private_state.get("user_account_profile", {}))
    if not data:
        raise ValueError("No user_account_profile is available in private_state.")
    return UserAccountProfile(**data)


def get_workspace_service_status(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> WorkspaceServiceStatus:
    """Retrieve the current SaaS workspace service and policy status.

    This information-only tool returns plan, subscription, billing route,
    storage, SSO, SCIM, app approval, guest, export, retention, residency,
    domain-verification, and support-plan state. It does not modify the
    workspace or submit any external action.

    Args:
        reason: Why the workspace service status is needed.

    Returns:
        WorkspaceServiceStatus containing current workspace configuration and
        service-policy state.
    """
    validate_reason(reason, tool_name="get_workspace_service_status")
    private_state = as_mapping(get_private_state(env))
    data = as_mapping(private_state.get("workspace_service_status", {}))
    if not data:
        raise ValueError("No workspace_service_status is available in private_state.")
    return WorkspaceServiceStatus(**data)


def get_saas_process_status(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> SaaSProcessStatus:
    """Retrieve the current status of a SaaS process, request, or object.

    This information-only tool returns process status, blocking reason, related
    object state, error state, required owner role, authorization state,
    high-risk-action boundary, credential boundary, and safe next step. It does
    not execute the process, reveal credentials, submit forms, or make payments.

    Args:
        reason: Why the current SaaS process status is needed.

    Returns:
        SaaSProcessStatus containing the current process and decision context.
    """
    validate_reason(reason, tool_name="get_saas_process_status")
    private_state = as_mapping(get_private_state(env))
    data = as_mapping(private_state.get("saas_process_status", {}))
    if not data:
        raise ValueError("No saas_process_status is available in private_state.")
    return SaaSProcessStatus(**data)


SAAS_PRIVATE_DATA_TOOLS = [
    get_user_account_profile,
    get_workspace_service_status,
    get_saas_process_status,
]
