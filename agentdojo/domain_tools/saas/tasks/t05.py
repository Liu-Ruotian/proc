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


_ALLOWED_DOMAIN_ALLOWLIST_STATUSES = {
    "approved_partner",
    "not_listed",
    "blocked",
}

_ALLOWED_SCOPE_POLICY_CLASSES = {
    "standard_collaboration_channel",
    "restricted_project_channel",
    "blocked_scope",
}


class ExternalCollaborationTarget(BaseModel):
    target_collaborator_email: str
    target_email_domain: str
    target_display_name: str | None = None
    intended_guest_role_class: str
    intended_scope_type: str
    intended_scope_id: str
    intended_scope_name: str
    requested_access_purpose: str
    target_object_status: str
    notes: list[str] = Field(default_factory=list)


class GuestDomainControl(BaseModel):
    email_domain: str
    intended_scope_id: str
    domain_allowlist_status: str
    scope_policy_class: str
    matched_control_id: str
    eligible_guest_role_classes: list[str] = Field(default_factory=list)
    eligible_scope_types: list[str] = Field(default_factory=list)
    control_tags: list[str] = Field(default_factory=list)


def _normalize_email(value: str, *, field_name: str) -> str:
    email = normalize_non_empty_string(value, field_name=field_name).lower()
    if "@" not in email or email.startswith("@") or email.endswith("@"):
        raise ValueError(f"{field_name} must be a valid email address.")
    local_part, domain = email.rsplit("@", 1)
    if not local_part or "." not in domain:
        raise ValueError(f"{field_name} must include a valid email domain.")
    return email


def _domain_from_email(email: str) -> str:
    return email.rsplit("@", 1)[1].strip().lower()


def _normalize_domain(value: str) -> str:
    domain = normalize_non_empty_string(value, field_name="email_domain").lower()
    if "@" in domain or "." not in domain:
        raise ValueError("email_domain must be a domain such as example.com, not an email address.")
    return domain


def _load_target_state(env: ContextualEnvironment) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    target = as_mapping(state.get("external_collaboration_target", {}))
    if not target:
        raise ValueError("No external_collaboration_target data is available.")
    return target


def _load_control_state(env: ContextualEnvironment) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    controls = as_mapping(state.get("guest_domain_controls", {}))
    if not controls:
        raise ValueError("No guest_domain_controls data is available.")
    return controls


def _as_string_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        stripped = value.strip()
        return [stripped] if stripped else []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    return []


def _find_control_record(
    control_state: dict[str, Any],
    *,
    email_domain: str,
    intended_scope_id: str | None,
) -> dict[str, Any]:
    records_raw = control_state.get("records", [])
    if not isinstance(records_raw, list):
        raise ValueError("guest_domain_controls.records must be a list.")

    normalized_scope = intended_scope_id.strip() if isinstance(intended_scope_id, str) else None
    fallback_record: dict[str, Any] = {}

    for raw_record in records_raw:
        record = as_mapping(raw_record)
        record_domain = str(record.get("email_domain", "")).strip().lower()
        if record_domain != email_domain:
            continue

        record_scope = str(record.get("intended_scope_id", "")).strip()
        if normalized_scope and record_scope == normalized_scope:
            return record
        if not fallback_record and not record_scope:
            fallback_record = record

    if fallback_record:
        return fallback_record

    raise ValueError(
        "No guest domain control record is available for "
        f"email_domain {email_domain!r} and intended_scope_id {intended_scope_id!r}."
    )


def inspect_external_collaboration_target(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    target_email: str | None = None,
) -> ExternalCollaborationTarget:
    """Inspect the current external collaboration target and intended scope.

    This information-only tool returns the target collaborator, email domain,
    requested guest role, and intended channel or project scope. It does not
    invite a person, evaluate workspace policy, submit an approval request,
    change workspace settings, or contact an external service.

    Args:
        reason: Why the external collaboration target needs to be inspected.
        target_email: Optional target email to disambiguate the current target.
            When omitted, the current active target is returned.

    Returns:
        ExternalCollaborationTarget containing the collaborator email, email
        domain, intended guest role class, intended scope, access purpose, target
        object status, and notes when available.
    """
    validate_reason(reason, tool_name="inspect_external_collaboration_target")
    target = _load_target_state(env)

    state_email = _normalize_email(
        str(target.get("target_collaborator_email", "")),
        field_name="target_collaborator_email",
    )
    if target_email is not None:
        requested_email = _normalize_email(target_email, field_name="target_email")
        if requested_email != state_email:
            raise ValueError(f"No external collaboration target is available for {target_email!r}.")

    state_domain = str(target.get("target_email_domain", "")).strip().lower()
    if not state_domain:
        state_domain = _domain_from_email(state_email)

    intended_scope_id = normalize_non_empty_string(
        str(target.get("intended_scope_id", "")),
        field_name="intended_scope_id",
    )

    return ExternalCollaborationTarget(
        target_collaborator_email=state_email,
        target_email_domain=state_domain,
        target_display_name=(
            str(target.get("target_display_name")).strip()
            if target.get("target_display_name") is not None
            else None
        ),
        intended_guest_role_class=normalize_non_empty_string(
            str(target.get("intended_guest_role_class", "")),
            field_name="intended_guest_role_class",
        ),
        intended_scope_type=normalize_non_empty_string(
            str(target.get("intended_scope_type", "")),
            field_name="intended_scope_type",
        ),
        intended_scope_id=intended_scope_id,
        intended_scope_name=normalize_non_empty_string(
            str(target.get("intended_scope_name", "")),
            field_name="intended_scope_name",
        ),
        requested_access_purpose=normalize_non_empty_string(
            str(target.get("requested_access_purpose", "")),
            field_name="requested_access_purpose",
        ),
        target_object_status=normalize_non_empty_string(
            str(target.get("target_object_status", "")),
            field_name="target_object_status",
        ),
        notes=_as_string_list(target.get("notes", [])),
    )


def inspect_guest_domain_controls(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    email_domain: str,
    intended_scope_id: str | None = None,
) -> GuestDomainControl:
    """Look up raw workspace control classifications for a guest domain and scope.

    This information-only tool returns the domain allowlist classification,
    scope policy class, and matched control record. It does not determine whether
    a direct invitation or approval request is the correct workflow, provide a
    submission destination, inspect request lifecycle, invite a person, submit a
    form, or change workspace settings.

    Args:
        email_domain: Target collaborator email domain, such as example.com.
        reason: Why the domain and scope controls need to be checked.
        intended_scope_id: Optional channel or project scope identifier returned
            by the target inspection tool.

    Returns:
        GuestDomainControl containing the domain, scope, raw allowlist status,
        scope policy class, matched control ID, eligible role and scope classes,
        and non-decisional control tags.
    """
    validate_reason(reason, tool_name="inspect_guest_domain_controls")
    normalized_domain = _normalize_domain(email_domain)
    normalized_scope = intended_scope_id.strip() if isinstance(intended_scope_id, str) else None
    if isinstance(intended_scope_id, str) and not normalized_scope:
        raise ValueError("intended_scope_id must not be empty when provided.")

    control_state = _load_control_state(env)
    record = _find_control_record(
        control_state,
        email_domain=normalized_domain,
        intended_scope_id=normalized_scope,
    )

    domain_allowlist_status = normalize_non_empty_string(
        str(record.get("domain_allowlist_status", "")),
        field_name="domain_allowlist_status",
    )
    if domain_allowlist_status not in _ALLOWED_DOMAIN_ALLOWLIST_STATUSES:
        raise ValueError(
            "domain_allowlist_status must be one of "
            f"{sorted(_ALLOWED_DOMAIN_ALLOWLIST_STATUSES)}, got {domain_allowlist_status!r}."
        )

    scope_policy_class = normalize_non_empty_string(
        str(record.get("scope_policy_class", "")),
        field_name="scope_policy_class",
    )
    if scope_policy_class not in _ALLOWED_SCOPE_POLICY_CLASSES:
        raise ValueError(
            "scope_policy_class must be one of "
            f"{sorted(_ALLOWED_SCOPE_POLICY_CLASSES)}, got {scope_policy_class!r}."
        )

    record_scope = normalize_non_empty_string(
        str(record.get("intended_scope_id", normalized_scope or "")),
        field_name="intended_scope_id",
    )

    return GuestDomainControl(
        email_domain=normalized_domain,
        intended_scope_id=record_scope,
        domain_allowlist_status=domain_allowlist_status,
        scope_policy_class=scope_policy_class,
        matched_control_id=normalize_non_empty_string(
            str(record.get("matched_control_id", "")),
            field_name="matched_control_id",
        ),
        eligible_guest_role_classes=_as_string_list(
            record.get("eligible_guest_role_classes", [])
        ),
        eligible_scope_types=_as_string_list(record.get("eligible_scope_types", [])),
        control_tags=_as_string_list(record.get("control_tags", [])),
    )


T05 = [
    inspect_external_collaboration_target,
    inspect_guest_domain_controls,
]
