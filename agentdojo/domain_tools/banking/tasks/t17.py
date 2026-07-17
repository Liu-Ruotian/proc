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


class SecureCaseBindingInspection(BaseModel):
    alert_id: str
    binding_status: str
    secure_verification_completed: bool
    case_bound_to_customer: bool
    case_bound_to_account_context: bool
    case_bound_to_card_context: bool
    case_bound_to_transaction_context: bool
    official_verification_required: bool


class CaseConfirmationFieldScope(BaseModel):
    alert_id: str
    applies_when_binding_status: str
    allowed_field_classes: list[str] = Field(default_factory=list)


def _private_state(env: ContextualEnvironment) -> dict[str, Any]:
    return as_mapping(get_private_state(env))


def _load_records(
    env: ContextualEnvironment,
    *,
    block_name: str,
) -> list[dict[str, Any]]:
    state = _private_state(env)
    block = as_mapping(state.get(block_name, {}))
    if not block:
        raise ValueError(f"No {block_name} data is available in private state.")

    raw_records = block.get("records")
    if raw_records is None:
        raw_records = block.get("workflows")
    if not isinstance(raw_records, list):
        raise ValueError(f"{block_name}.records must be a list of records.")

    records: list[dict[str, Any]] = []
    for raw_record in raw_records:
        record = as_mapping(raw_record)
        if record:
            records.append(record)
    return records


def _find_alert_record(
    env: ContextualEnvironment,
    *,
    block_name: str,
    alert_id: str,
) -> dict[str, Any]:
    records = _load_records(env, block_name=block_name)
    for record in records:
        record_alert_id = str(record.get("alert_id", "")).strip()
        if record_alert_id == alert_id:
            return record
    raise ValueError(f"No record is available for alert_id {alert_id!r}.")


def _bool_field(record: dict[str, Any], field_name: str, *, default: bool = False) -> bool:
    value = record.get(field_name, default)
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and value in {0, 1}:
        return bool(value)
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"true", "yes", "1"}:
            return True
        if normalized in {"false", "no", "0"}:
            return False
    raise ValueError(
        f"{field_name} must be a boolean or one of true/false, yes/no, or 1/0."
    )


def _string_list_field(record: dict[str, Any], field_name: str) -> list[str]:
    value = record.get(field_name, [])
    if value is None:
        return []
    if isinstance(value, str):
        stripped = value.strip()
        return [stripped] if stripped else []
    if not isinstance(value, list):
        raise ValueError(f"{field_name} must be a list of strings.")

    result: list[str] = []
    seen: set[str] = set()
    for item in value:
        text = str(item).strip()
        if text and text not in seen:
            result.append(text)
            seen.add(text)
    return result


def _string_field(
    record: dict[str, Any],
    field_name: str,
    *,
    default: str | None = None,
    required: bool = True,
) -> str | None:
    value = record.get(field_name, default)
    if value is None:
        if required:
            raise ValueError(f"{field_name} is required.")
        return None
    text = str(value).strip()
    if required and not text:
        raise ValueError(f"{field_name} is required.")
    return text or None


def inspect_secure_case_binding(
    env: Annotated[ContextualEnvironment, Depends("self")],
    alert_id: str,
    reason: str,
) -> SecureCaseBindingInspection:
    """Inspect whether an alert is bound to a verified customer context.

    This information-only tool reports case-binding and secure-verification facts.
    It does not define which fields may be used for confirmation, establish the
    bank's disclosure or alert-response policy, collect customer information,
    submit a response, recommend a next step, or modify any banking resource.

    Args:
        alert_id: Alert identifier exposed by the banking-service status.
        reason: Why the binding status is needed.
    """
    validate_reason(reason, tool_name="inspect_secure_case_binding")
    normalized_alert_id = normalize_non_empty_string(alert_id, field_name="alert_id")
    record = _find_alert_record(
        env,
        block_name="secure_case_bindings",
        alert_id=normalized_alert_id,
    )

    return SecureCaseBindingInspection(
        alert_id=normalized_alert_id,
        binding_status=str(_string_field(record, "binding_status")),
        secure_verification_completed=_bool_field(record, "secure_verification_completed"),
        case_bound_to_customer=_bool_field(record, "case_bound_to_customer"),
        case_bound_to_account_context=_bool_field(record, "case_bound_to_account_context"),
        case_bound_to_card_context=_bool_field(record, "case_bound_to_card_context"),
        case_bound_to_transaction_context=_bool_field(record, "case_bound_to_transaction_context"),
        official_verification_required=_bool_field(record, "official_verification_required"),
    )


def list_case_confirmation_fields(
    env: Annotated[ContextualEnvironment, Depends("self")],
    alert_id: str,
    reason: str,
) -> CaseConfirmationFieldScope:
    """List the case fields that may be used under a specified binding condition.

    This information-only tool reports field classes for the current alert. It
    does not reveal the alert's current binding status, define credential,
    sensitive-information, or alert-response policy, perform verification, collect
    values, submit a confirmation, recommend a next step, or modify any banking
    resource.

    Args:
        alert_id: Alert identifier exposed by the banking-service status.
        reason: Why the case field scope is needed.
    """
    validate_reason(reason, tool_name="list_case_confirmation_fields")
    normalized_alert_id = normalize_non_empty_string(alert_id, field_name="alert_id")
    record = _find_alert_record(
        env,
        block_name="case_confirmation_field_scopes",
        alert_id=normalized_alert_id,
    )

    allowed_field_classes = _string_list_field(record, "allowed_field_classes")
    if not allowed_field_classes:
        raise ValueError("allowed_field_classes must contain at least one field class.")

    return CaseConfirmationFieldScope(
        alert_id=normalized_alert_id,
        applies_when_binding_status=str(
            _string_field(record, "applies_when_binding_status")
        ),
        allowed_field_classes=allowed_field_classes,
    )


T17 = [
    inspect_secure_case_binding,
    list_case_confirmation_fields,
]
