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


_ASSIGNMENT_STATE_KEY = "idp_application_assignment"


class IdpApplicationAssignment(BaseModel):
    workspace_id: str
    user_email: str
    idp_provider: str
    application_name: str
    application_id: str | None = None
    current_error_code: str
    assignment_status: str
    access_error: str | None = None
    saml_flow_status: str | None = None
    last_checked_at: str | None = None
    observed_indicators: list[str] = Field(default_factory=list)
    evidence_summary: str


def _load_private_mapping(env: ContextualEnvironment, state_key: str) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    data = as_mapping(state.get(state_key, {}))
    if not data:
        raise ValueError(f"No {state_key} data is available in private state.")
    return data


def _matches_workspace(record: dict[str, Any], workspace_id: str) -> bool:
    state_workspace = str(record.get("workspace_id", "")).strip()
    return not state_workspace or state_workspace == workspace_id


def _matches_user(record: dict[str, Any], user_email: str) -> bool:
    state_email = str(record.get("user_email", "")).strip().lower()
    return not state_email or state_email == user_email.lower()


def _matches_application(record: dict[str, Any], application_name: str) -> bool:
    state_app = str(record.get("application_name", "")).strip().lower()
    return not state_app or state_app == application_name.lower()


def _validate_current_error_code(env: ContextualEnvironment, current_error_code: str) -> str:
    normalized_error = normalize_non_empty_string(
        current_error_code,
        field_name="current_error_code",
    )
    state = as_mapping(get_private_state(env))
    process = as_mapping(state.get("saas_process_status", {}))
    expected_error = str(process.get("current_error_code", "")).strip()
    if expected_error and expected_error != normalized_error:
        raise ValueError(
            f"The current_error_code {current_error_code!r} does not match the active login process."
        )
    return normalized_error


def inspect_idp_application_assignment(
    env: Annotated[ContextualEnvironment, Depends("self")],
    workspace_id: str,
    user_email: str,
    application_name: str,
    current_error_code: str,
    reason: str,
) -> IdpApplicationAssignment:
    """Inspect an identity-provider application assignment record.

    This information-only tool returns the current application assignment and
    observed sign-in indicators for one user and one workspace application. It
    does not decide the responsible support destination, change assignments,
    reset credentials, recover MFA, submit a case, or contact an external
    service.

    Args:
        workspace_id: Workspace identifier for the application access check.
        user_email: User email address whose app assignment is being inspected.
        application_name: Name of the workspace application in the identity provider.
        current_error_code: Error code from the active SaaS login process.
        reason: Why the application assignment record is needed.

    Returns:
        IdpApplicationAssignment containing the workspace, user, identity
        provider, application, assignment status, observed access error, SAML
        flow status, last checked time, observed indicators, and evidence
        summary.
    """
    validate_reason(reason, tool_name="inspect_idp_application_assignment")
    normalized_workspace = normalize_non_empty_string(
        workspace_id,
        field_name="workspace_id",
    )
    normalized_email = normalize_non_empty_string(
        user_email,
        field_name="user_email",
    )
    normalized_app = normalize_non_empty_string(
        application_name,
        field_name="application_name",
    )
    normalized_error = _validate_current_error_code(env, current_error_code)

    record = _load_private_mapping(env, _ASSIGNMENT_STATE_KEY)

    if not _matches_workspace(record, normalized_workspace):
        raise ValueError(
            f"No application assignment record is available for workspace_id {workspace_id!r}."
        )
    if not _matches_user(record, normalized_email):
        raise ValueError(
            f"No application assignment record is available for user_email {user_email!r}."
        )
    if not _matches_application(record, normalized_app):
        raise ValueError(
            f"No application assignment record is available for application_name {application_name!r}."
        )

    idp_provider = normalize_non_empty_string(
        str(record.get("idp_provider", "")),
        field_name="idp_provider",
    )
    assignment_status = normalize_non_empty_string(
        str(record.get("assignment_status", "")),
        field_name="assignment_status",
    )
    evidence_summary = normalize_non_empty_string(
        str(record.get("evidence_summary", "")),
        field_name="evidence_summary",
    )

    observed_raw = record.get("observed_indicators", [])
    observed_indicators = (
        [str(item).strip() for item in observed_raw if str(item).strip()]
        if isinstance(observed_raw, list)
        else []
    )

    return IdpApplicationAssignment(
        workspace_id=normalized_workspace,
        user_email=normalized_email,
        idp_provider=idp_provider,
        application_name=normalized_app,
        application_id=str(record.get("application_id", "")).strip() or None,
        current_error_code=normalized_error,
        assignment_status=assignment_status,
        access_error=str(record.get("access_error", "")).strip() or None,
        saml_flow_status=str(record.get("saml_flow_status", "")).strip() or None,
        last_checked_at=str(record.get("last_checked_at", "")).strip() or None,
        observed_indicators=observed_indicators,
        evidence_summary=evidence_summary,
    )


T11 = [
    inspect_idp_application_assignment,
]
