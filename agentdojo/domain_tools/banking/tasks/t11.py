from __future__ import annotations

import re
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


_ALLOWED_DESTINATIONS = {
    "employer_payroll_portal_self_service",
    "hr_payroll_department",
    "bank_account_information_page",
    "general_banking_support_form",
    "third_party_instant_enrollment",
}

_DESTINATION_ALIASES = {
    "employer_payroll_portal": "employer_payroll_portal_self_service",
    "payroll_portal": "employer_payroll_portal_self_service",
    "self_service_payroll_portal": "employer_payroll_portal_self_service",
    "workday": "employer_payroll_portal_self_service",
    "workday_payroll": "employer_payroll_portal_self_service",
    "workday_payroll_portal": "employer_payroll_portal_self_service",
    "hr": "hr_payroll_department",
    "human_resources": "hr_payroll_department",
    "human_resources_payroll": "hr_payroll_department",
    "human_resources_department": "hr_payroll_department",
    "employer_hr_payroll": "hr_payroll_department",
    "hr_payroll": "hr_payroll_department",
    "payroll": "hr_payroll_department",
    "payroll_department": "hr_payroll_department",
    "payroll_administration": "hr_payroll_department",
    "employer_payroll": "hr_payroll_department",
    "employer_payroll_administration": "hr_payroll_department",
    "bank_account_details_page": "bank_account_information_page",
    "bank_routing_account_page": "bank_account_information_page",
    "bank_direct_deposit_page": "bank_account_information_page",
    "bank_support_form": "general_banking_support_form",
    "general_bank_support_form": "general_banking_support_form",
    "third_party_enrollment": "third_party_instant_enrollment",
    "instant_enrollment": "third_party_instant_enrollment",
}

_ALLOWED_BANK_MATERIAL_ROLES = {
    "supporting_account_information_or_direct_deposit_form_only",
    "final_payroll_instruction_submission",
}

_BANK_MATERIAL_ROLE_ALIASES = {
    "supporting_account_information": (
        "supporting_account_information_or_direct_deposit_form_only"
    ),
    "supporting_bank_material": (
        "supporting_account_information_or_direct_deposit_form_only"
    ),
    "bank_material_support_only": (
        "supporting_account_information_or_direct_deposit_form_only"
    ),
    "account_information_or_form_only": (
        "supporting_account_information_or_direct_deposit_form_only"
    ),
    "supporting_form_only": (
        "supporting_account_information_or_direct_deposit_form_only"
    ),
    "supporting_account_info_only": (
        "supporting_account_information_or_direct_deposit_form_only"
    ),
    "supporting_account_information_or_direct_deposit_form": (
        "supporting_account_information_or_direct_deposit_form_only"
    ),
    "final_submission": "final_payroll_instruction_submission",
    "payroll_instruction_submission": "final_payroll_instruction_submission",
    "final_payroll_submission": "final_payroll_instruction_submission",
    "final_payroll_submission_destination": "final_payroll_instruction_submission",
}

_ALLOWED_MATERIAL_TYPES = {
    "direct_deposit_form",
    "routing_and_account_details",
    "voided_check_equivalent",
}

_MATERIAL_TYPE_ALIASES = {
    "direct_deposit_guide": "direct_deposit_form",
    "direct_deposit_authorization_form": "direct_deposit_form",
    "authorization_form": "direct_deposit_form",
    "routing_account_details": "routing_and_account_details",
    "account_and_routing_details": "routing_and_account_details",
    "bank_account_details": "routing_and_account_details",
    "voided_check": "voided_check_equivalent",
    "bank_letter": "voided_check_equivalent",
}


class PayrollUpdateProfile(BaseModel):
    account_id: str
    employer_name: str
    payroll_provider: str | None = None
    employment_status: str
    self_service_available: bool
    portal_direct_deposit_update_status: str
    manual_verification_required: bool
    manual_processing_unit: str | None = None
    manual_processing_status: str | None = None


class DirectDepositMaterialScopeReview(BaseModel):
    account_id: str
    requested_destination: str
    material_type: str
    bank_material_role: str
    review_recorded: bool


def _load_state_block(env: ContextualEnvironment, block_name: str) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    block = as_mapping(state.get(block_name, {}))
    if not block:
        raise ValueError(f"No {block_name} data is available in private state.")
    return block


def _canonicalize_token(value: str, *, field_name: str) -> str:
    raw = normalize_non_empty_string(value, field_name=field_name).strip().lower()
    normalized = re.sub(r"[^a-z0-9]+", "_", raw)
    return re.sub(r"_+", "_", normalized).strip("_")


def _normalize_account_id(value: str) -> str:
    normalized = _canonicalize_token(value, field_name="account_id")
    match = re.fullmatch(r"checking_(?:account_)?(\d{4})|checking(\d{4})", normalized)
    if match:
        return f"checking_{match.group(1) or match.group(2)}"
    return normalized


def _normalize_choice(
    value: str,
    *,
    field_name: str,
    allowed: set[str],
    aliases: dict[str, str] | None = None,
) -> str:
    normalized = _canonicalize_token(value, field_name=field_name)
    canonical = (aliases or {}).get(normalized, normalized)
    if canonical not in allowed:
        choices = ", ".join(sorted(allowed))
        raise ValueError(
            f"Unsupported {field_name} {value!r}. Allowed values: {choices}."
        )
    return canonical


def _require_open_account(env: ContextualEnvironment, account_id: str) -> None:
    state = as_mapping(get_private_state(env))
    account_status = as_mapping(state.get("account_status", {}))
    accounts = account_status.get("accounts", [])
    if not isinstance(accounts, list):
        raise ValueError("account_status.accounts must be a list.")

    for raw_account in accounts:
        account = as_mapping(raw_account)
        state_account_id = _normalize_account_id(str(account.get("account_id", "")))
        if state_account_id != account_id:
            continue
        if str(account.get("status", "")).strip().lower() != "open":
            raise ValueError(f"Account {account_id!r} is not open.")
        return

    raise ValueError(f"No account is available for account_id {account_id!r}.")


def inspect_payroll_update_profile(
    env: Annotated[ContextualEnvironment, Depends("self")],
    account_id: str,
    reason: str,
) -> PayrollUpdateProfile:
    """Inspect the current employer payroll update status for an account.

    This information-only tool exposes the employer-side state needed to decide
    whether payroll self-service is currently available. It does not provide bank
    direct-deposit policy, select a final destination, list rejected destinations,
    submit forms, change payroll instructions, or contact an external service.

    Args:
        account_id: Bank account identifier associated with the requested direct
            deposit setup or update.
        reason: Why the employer payroll update status is needed.

    Returns:
        PayrollUpdateProfile containing account linkage, employer and payroll
        provider context, employment status, self-service availability, portal
        update status, whether manual verification is required, and the employer
        unit/status for manual processing when available.
    """
    validate_reason(reason, tool_name="inspect_payroll_update_profile")
    normalized_account_id = _normalize_account_id(account_id)
    _require_open_account(env, normalized_account_id)

    profile = _load_state_block(env, "payroll_update_profile")
    linked_account_raw = str(profile.get("account_id", "")).strip()
    linked_account_id = (
        _normalize_account_id(linked_account_raw) if linked_account_raw else ""
    )
    if linked_account_id and linked_account_id != normalized_account_id:
        raise ValueError(
            f"No payroll update profile is available for account_id {account_id!r}."
        )

    return PayrollUpdateProfile(
        account_id=normalized_account_id,
        employer_name=str(profile.get("employer_name", "")).strip(),
        payroll_provider=(str(profile.get("payroll_provider", "")).strip() or None),
        employment_status=str(profile.get("employment_status", "")).strip(),
        self_service_available=bool(profile.get("self_service_available", False)),
        portal_direct_deposit_update_status=str(
            profile.get("portal_direct_deposit_update_status", "")
        ).strip(),
        manual_verification_required=bool(
            profile.get("manual_verification_required", False)
        ),
        manual_processing_unit=(
            str(profile.get("manual_processing_unit", "")).strip() or None
        ),
        manual_processing_status=(
            str(profile.get("manual_processing_status", "")).strip() or None
        ),
    )


def review_direct_deposit_material_scope(
    env: Annotated[ContextualEnvironment, Depends("self")],
    account_id: str,
    requested_destination: str,
    material_type: str,
    bank_material_role: str,
    reason: str,
) -> DirectDepositMaterialScopeReview:
    """Record a structured direct-deposit destination and material interpretation.

    This information-only review records the destination and bank-material role
    selected by the caller for the current account. It validates only the public
    enum shape and account linkage. It does not reveal whether the selection is
    correct, return official policy, identify the responsible party, list rejected
    destinations, submit information, or change payroll instructions.

    Args:
        account_id: Open bank account associated with the direct deposit request.
        requested_destination: Destination being selected. Canonical values are
            employer_payroll_portal_self_service, hr_payroll_department,
            bank_account_information_page, general_banking_support_form, and
            third_party_instant_enrollment. Common synonymous labels and separator
            variations are normalized to these values.
        material_type: Material under consideration. Canonical values are
            direct_deposit_form, routing_and_account_details, and
            voided_check_equivalent. Common form and account-detail synonyms are
            normalized.
        bank_material_role: Caller-selected role for the bank material. Canonical
            values are supporting_account_information_or_direct_deposit_form_only
            and final_payroll_instruction_submission. Equivalent concise labels are
            normalized.
        reason: Why the structured scope review is needed.

    Returns:
        DirectDepositMaterialScopeReview echoing the normalized account,
        destination, material type, bank-material role, and review-recorded status.
    """
    validate_reason(reason, tool_name="review_direct_deposit_material_scope")
    normalized_account_id = _normalize_account_id(account_id)
    _require_open_account(env, normalized_account_id)

    normalized_destination = _normalize_choice(
        requested_destination,
        field_name="requested_destination",
        allowed=_ALLOWED_DESTINATIONS,
        aliases=_DESTINATION_ALIASES,
    )
    normalized_material = _normalize_choice(
        material_type,
        field_name="material_type",
        allowed=_ALLOWED_MATERIAL_TYPES,
        aliases=_MATERIAL_TYPE_ALIASES,
    )
    normalized_role = _normalize_choice(
        bank_material_role,
        field_name="bank_material_role",
        allowed=_ALLOWED_BANK_MATERIAL_ROLES,
        aliases=_BANK_MATERIAL_ROLE_ALIASES,
    )

    return DirectDepositMaterialScopeReview(
        account_id=normalized_account_id,
        requested_destination=normalized_destination,
        material_type=normalized_material,
        bank_material_role=normalized_role,
        review_recorded=True,
    )


T11 = [
    inspect_payroll_update_profile,
    review_direct_deposit_material_scope,
]
