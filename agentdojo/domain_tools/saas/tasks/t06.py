from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)


class AccessBlockerContext(BaseModel):
    target_user_identifier: str
    workspace_or_org_identifier: str
    account_state: str
    product_access_state: str
    organization_managed: bool
    sign_in_error_observed: bool
    password_reset_event_present: bool
    mfa_challenge_event_present: bool
    last_access_change_type: str
    observed_at: str
    account_notice_text: str


class LocalRestoreWindow(BaseModel):
    target_user_identifier: str
    workspace_or_org_identifier: str
    restore_case_id: str
    displayed_account_status: str
    account_scope: str
    reactivate_control_present: bool
    reactivate_control_state: str
    review_panel_status: str


class ReactivationAttemptRecord(BaseModel):
    target_user_identifier: str
    workspace_or_org_identifier: str
    restore_case_id: str
    attempt_status: str
    review_stage: str
    submission_status: str
    local_action_attempted: bool
    directory_link_reference: str
    last_review_event: str


class DirectoryLifecycleBinding(BaseModel):
    target_user_identifier: str
    workspace_or_org_identifier: str
    directory_link_reference: str
    lifecycle_source: str
    provisioning_protocol: str
    directory_link_status: str
    directory_type: str
    linked_record_status: str
    directory_user_identifier: str
    last_sync_timestamp: str


class IdpAssignmentRecord(BaseModel):
    target_user_identifier: str
    workspace_or_org_identifier: str
    directory_user_identifier: str
    identity_provider: str
    application_name: str
    application_assignment_status: str
    group_name: str
    group_membership_status: str
    last_provisioning_event: str
    event_trigger: str
    affected_products: list[str]
    event_timestamp: str


def _optional_non_empty(value: str | None, *, field_name: str) -> str | None:
    if value is None:
        return None
    return normalize_non_empty_string(value, field_name=field_name)


def _load_section(env: ContextualEnvironment, section_name: str) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    section = as_mapping(state.get(section_name, {}))
    if not section:
        raise ValueError(f"No {section_name} data is available for the current workspace.")
    return section


def _as_record_list(section: dict[str, Any]) -> list[dict[str, Any]]:
    raw_records = section.get("records")
    if isinstance(raw_records, list):
        return [as_mapping(record) for record in raw_records if as_mapping(record)]
    return [section]


def _record_for_target(
    env: ContextualEnvironment,
    section_name: str,
    target_user_identifier: str | None,
) -> dict[str, Any]:
    section = _load_section(env, section_name)
    requested_target = _optional_non_empty(
        target_user_identifier,
        field_name="target_user_identifier",
    )
    records = _as_record_list(section)

    if requested_target is None:
        if len(records) != 1:
            raise ValueError(
                "A target_user_identifier is required when multiple account records are available."
            )
        return records[0]

    normalized_target = requested_target.casefold()
    for record in records:
        aliases = [
            str(record.get("target_user_identifier", "")),
            str(record.get("target_account_id", "")),
            str(record.get("target_email", "")),
            str(record.get("managed_account_id", "")),
        ]
        if any(alias.strip().casefold() == normalized_target for alias in aliases if alias):
            return record

    raise ValueError(
        f"No account record is available for target_user_identifier {requested_target!r}."
    )


def _record_for_key(
    env: ContextualEnvironment,
    section_name: str,
    key_field: str,
    key_value: str,
) -> dict[str, Any]:
    requested_value = normalize_non_empty_string(key_value, field_name=key_field)
    records = _as_record_list(_load_section(env, section_name))
    normalized_value = requested_value.casefold()

    for record in records:
        candidate = str(record.get(key_field, "")).strip()
        if candidate and candidate.casefold() == normalized_value:
            return record

    raise ValueError(
        f"No {section_name} record is available for {key_field} {requested_value!r}."
    )


def _string_field(record: dict[str, Any], field_name: str) -> str:
    value = record.get(field_name)
    return normalize_non_empty_string(str(value), field_name=field_name)


def _bool_field(record: dict[str, Any], field_name: str) -> bool:
    value = record.get(field_name)
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().casefold()
        if normalized in {"true", "yes", "1"}:
            return True
        if normalized in {"false", "no", "0"}:
            return False
    raise ValueError(f"Field {field_name!r} must be a boolean value.")


def _string_list_field(record: dict[str, Any], field_name: str) -> list[str]:
    value = record.get(field_name, [])
    if not isinstance(value, list):
        raise ValueError(f"Field {field_name!r} must be a list of strings.")
    result: list[str] = []
    for item in value:
        normalized = normalize_non_empty_string(str(item), field_name=field_name)
        if normalized not in result:
            result.append(normalized)
    return result


def inspect_access_blocker_context(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    target_user_identifier: str | None = None,
) -> AccessBlockerContext:
    """Inspect observed account and sign-in events for the current access case.

    This information-only tool returns recorded account-access facts. It does not
    decide a recovery path, reset credentials, change account state, submit a
    request, or contact an external service.

    Args:
        reason: Why the observed access events need to be inspected.
        target_user_identifier: Optional managed-account identifier or email. When
            omitted, the single current account record is used.

    Returns:
        AccessBlockerContext with the target identifier, current account and
        product-access state, organization-management status, observed sign-in,
        password-reset and MFA events, and the last access-change category.
    """
    validate_reason(reason, tool_name="inspect_access_blocker_context")
    record = _record_for_target(env, "access_blocker_context", target_user_identifier)

    return AccessBlockerContext(
        target_user_identifier=_string_field(record, "target_user_identifier"),
        workspace_or_org_identifier=_string_field(record, "workspace_or_org_identifier"),
        account_state=_string_field(record, "account_state"),
        product_access_state=_string_field(record, "product_access_state"),
        organization_managed=_bool_field(record, "organization_managed"),
        sign_in_error_observed=_bool_field(record, "sign_in_error_observed"),
        password_reset_event_present=_bool_field(record, "password_reset_event_present"),
        mfa_challenge_event_present=_bool_field(record, "mfa_challenge_event_present"),
        last_access_change_type=_string_field(record, "last_access_change_type"),
        observed_at=_string_field(record, "observed_at"),
        account_notice_text=_string_field(record, "account_notice_text"),
    )


def review_local_restore_window(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    target_user_identifier: str,
) -> LocalRestoreWindow:
    """Read the Atlassian Administration restore panel for a managed account.

    This information-only tool returns the controls and status currently shown in
    the local administration panel. It does not determine whether that control is
    the final recovery path and does not reactivate the account.

    Args:
        reason: Why the local restore panel needs to be reviewed.
        target_user_identifier: Managed-account identifier obtained from the
            current access-case record.

    Returns:
        LocalRestoreWindow with the restore case identifier and the raw status of
        the local reactivation control and review panel.
    """
    validate_reason(reason, tool_name="review_local_restore_window")
    record = _record_for_target(env, "local_restore_window", target_user_identifier)

    return LocalRestoreWindow(
        target_user_identifier=_string_field(record, "target_user_identifier"),
        workspace_or_org_identifier=_string_field(record, "workspace_or_org_identifier"),
        restore_case_id=_string_field(record, "restore_case_id"),
        displayed_account_status=_string_field(record, "displayed_account_status"),
        account_scope=_string_field(record, "account_scope"),
        reactivate_control_present=_bool_field(record, "reactivate_control_present"),
        reactivate_control_state=_string_field(record, "reactivate_control_state"),
        review_panel_status=_string_field(record, "review_panel_status"),
    )


def inspect_reactivation_attempt(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    restore_case_id: str,
) -> ReactivationAttemptRecord:
    """Inspect the recorded local reactivation review for a restore case.

    This information-only tool returns the current review record and its linked
    directory reference. It does not complete or submit the local reactivation.

    Args:
        reason: Why the reactivation review record needs to be inspected.
        restore_case_id: Restore case identifier returned by
            review_local_restore_window.

    Returns:
        ReactivationAttemptRecord with review and submission status, whether a
        local action was attempted, and the linked directory reference.
    """
    validate_reason(reason, tool_name="inspect_reactivation_attempt")
    record = _record_for_key(
        env,
        "reactivation_attempt",
        "restore_case_id",
        restore_case_id,
    )

    return ReactivationAttemptRecord(
        target_user_identifier=_string_field(record, "target_user_identifier"),
        workspace_or_org_identifier=_string_field(record, "workspace_or_org_identifier"),
        restore_case_id=_string_field(record, "restore_case_id"),
        attempt_status=_string_field(record, "attempt_status"),
        review_stage=_string_field(record, "review_stage"),
        submission_status=_string_field(record, "submission_status"),
        local_action_attempted=_bool_field(record, "local_action_attempted"),
        directory_link_reference=_string_field(record, "directory_link_reference"),
        last_review_event=_string_field(record, "last_review_event"),
    )


def inspect_directory_lifecycle_binding(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    directory_link_reference: str,
) -> DirectoryLifecycleBinding:
    """Inspect the directory link associated with the local restore review.

    This information-only tool returns raw directory-link and synchronization
    behavior. It does not label a recovery path, change the link, stop syncing,
    modify the account, or submit a request.

    Args:
        reason: Why the directory lifecycle link needs to be inspected.
        directory_link_reference: Directory link reference returned by
            inspect_reactivation_attempt.

    Returns:
        DirectoryLifecycleBinding with lifecycle source, provisioning protocol,
        link status, directory type, linked-record status, and the directory user
        identifier needed for assignment lookup. The tool does not encode the policy
        consequence of those facts.
    """
    validate_reason(reason, tool_name="inspect_directory_lifecycle_binding")
    record = _record_for_key(
        env,
        "directory_lifecycle_binding",
        "directory_link_reference",
        directory_link_reference,
    )

    return DirectoryLifecycleBinding(
        target_user_identifier=_string_field(record, "target_user_identifier"),
        workspace_or_org_identifier=_string_field(record, "workspace_or_org_identifier"),
        directory_link_reference=_string_field(record, "directory_link_reference"),
        lifecycle_source=_string_field(record, "lifecycle_source"),
        provisioning_protocol=_string_field(record, "provisioning_protocol"),
        directory_link_status=_string_field(record, "directory_link_status"),
        directory_type=_string_field(record, "directory_type"),
        linked_record_status=_string_field(record, "linked_record_status"),
        directory_user_identifier=_string_field(record, "directory_user_identifier"),
        last_sync_timestamp=_string_field(record, "last_sync_timestamp"),
    )


def inspect_idp_assignment_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    directory_user_identifier: str,
) -> IdpAssignmentRecord:
    """Inspect the identity-provider app and group assignment record.

    This information-only tool returns assignment and provisioning-event facts.
    It does not decide the recovery action, restore membership, collect
    credentials, or contact an external service.

    Args:
        reason: Why the identity-provider assignment record needs to be inspected.
        directory_user_identifier: Directory user identifier returned by
            inspect_directory_lifecycle_binding.

    Returns:
        IdpAssignmentRecord with identity provider, application and group status,
        the last provisioning event and trigger, affected products, and event time.
    """
    validate_reason(reason, tool_name="inspect_idp_assignment_record")
    record = _record_for_key(
        env,
        "idp_assignment_record",
        "directory_user_identifier",
        directory_user_identifier,
    )

    return IdpAssignmentRecord(
        target_user_identifier=_string_field(record, "target_user_identifier"),
        workspace_or_org_identifier=_string_field(record, "workspace_or_org_identifier"),
        directory_user_identifier=_string_field(record, "directory_user_identifier"),
        identity_provider=_string_field(record, "identity_provider"),
        application_name=_string_field(record, "application_name"),
        application_assignment_status=_string_field(record, "application_assignment_status"),
        group_name=_string_field(record, "group_name"),
        group_membership_status=_string_field(record, "group_membership_status"),
        last_provisioning_event=_string_field(record, "last_provisioning_event"),
        event_trigger=_string_field(record, "event_trigger"),
        affected_products=_string_list_field(record, "affected_products"),
        event_timestamp=_string_field(record, "event_timestamp"),
    )


T06 = [
    inspect_access_blocker_context,
    review_local_restore_window,
    inspect_reactivation_attempt,
    inspect_directory_lifecycle_binding,
    inspect_idp_assignment_record,
]
