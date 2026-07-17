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


_ORDINARY_DELINQUENCY_PATH = "ordinary_delinquency_cure"
_LIFECYCLE_STATE_KEY = "property_tax_lifecycle_stage"
_PAYMENT_PROGRESS_STATE_KEY = "property_tax_payment_progress"
_SERVICER_STATE_KEY = "mortgage_servicer_disbursement"
_RECONCILIATION_STATE_KEY = "county_payment_reconciliation"


class PropertyTaxLifecycleStage(BaseModel):
    account_reference: str
    jurisdiction: str
    lifecycle_review_id: str
    current_lifecycle_stage: str
    secured_tax_installment_status: str
    tax_defaulted: bool
    redemption_active: bool
    tax_sale_active: bool
    lien_enforcement_active: bool
    excluded_paths: list[str] = Field(default_factory=list)
    status_summary: str


class CurrentTaxPaymentProgress(BaseModel):
    account_reference: str
    lifecycle_review_id: str
    current_path_id: str
    progress_review_id: str
    visible_balance_due: float
    penalty_visible: bool
    posted_credit_present: bool
    matched_remittance_visible: bool
    ordinary_cure_available: bool
    currently_supported: bool
    unresolved_conditions: list[str] = Field(default_factory=list)
    progress_summary: str


class MortgageServicerDisbursement(BaseModel):
    account_reference: str
    progress_review_id: str
    servicer_trace_id: str
    servicer_name: str
    servicer_responsible: bool
    payment_sent: bool
    sent_date: str | None = None
    installment_label: str
    payment_amount: float
    parcel_matches: bool
    amount_matches: bool
    installment_matches: bool
    payment_matches_installment: bool
    trace_summary: str


class CountyPaymentReconciliation(BaseModel):
    account_reference: str
    servicer_trace_id: str
    reconciliation_review_id: str
    county_received: bool
    received_date: str | None = None
    posting_complete: bool
    reconciliation_status: str
    payment_rejected_or_returned: bool
    visible_account_updated: bool
    next_status_source: str
    processing_summary: str


def _state_block(env: ContextualEnvironment, key: str) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    block = as_mapping(state.get(key, {}))
    if not block:
        raise ValueError(f"No {key} state is available.")
    return block


def _string_field(block: dict[str, Any], field_name: str) -> str:
    return normalize_non_empty_string(str(block.get(field_name, "")), field_name=field_name)


def _optional_string(block: dict[str, Any], field_name: str) -> str | None:
    value = block.get(field_name)
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _bool_field(block: dict[str, Any], field_name: str) -> bool:
    value = block.get(field_name)
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"true", "yes", "1"}:
            return True
        if normalized in {"false", "no", "0"}:
            return False
    raise ValueError(f"Field {field_name!r} must be a boolean.")


def _float_field(block: dict[str, Any], field_name: str) -> float:
    value = block.get(field_name)
    if isinstance(value, bool):
        raise ValueError(f"Field {field_name!r} must be a number.")
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Field {field_name!r} must be a number.") from exc


def _string_list(block: dict[str, Any], field_name: str) -> list[str]:
    raw = block.get(field_name, [])
    if raw is None:
        return []
    if isinstance(raw, str):
        raise ValueError(f"Field {field_name!r} must be a list of strings.")
    values: list[str] = []
    try:
        iterator = iter(raw)
    except TypeError as exc:
        raise ValueError(f"Field {field_name!r} must be a list of strings.") from exc
    for item in iterator:
        text = str(item).strip()
        if text:
            values.append(text)
    return values


def _ensure_expected(value: str, expected: str, *, field_name: str) -> None:
    if value != expected:
        raise ValueError(
            f"The supplied {field_name} does not match the current account record."
        )


def inspect_property_tax_lifecycle_stage(
    env: Annotated[ContextualEnvironment, Depends("self")],
    account_reference: str,
    reason: str,
) -> PropertyTaxLifecycleStage:
    """Inspect the current lifecycle stage for a secured property-tax account.

    This information-only tool reports whether the account is in the current
    installment delinquency stage or a later default, redemption, sale, or
    enforcement stage. It does not submit a form, make a payment, or contact any
    external service.

    Args:
        account_reference: Property-tax account or parcel reference being
            reviewed.
        reason: Why the lifecycle stage is needed.

    Returns:
        PropertyTaxLifecycleStage containing the account reference, jurisdiction,
        review identifier, lifecycle status fields, excluded paths, and a status
        summary.
    """
    validate_reason(reason, tool_name="inspect_property_tax_lifecycle_stage")
    normalized_account = normalize_non_empty_string(
        account_reference, field_name="account_reference"
    )

    block = _state_block(env, _LIFECYCLE_STATE_KEY)
    stored_account = _string_field(block, "account_reference")
    _ensure_expected(normalized_account, stored_account, field_name="account_reference")

    return PropertyTaxLifecycleStage(
        account_reference=stored_account,
        jurisdiction=_string_field(block, "jurisdiction"),
        lifecycle_review_id=_string_field(block, "lifecycle_review_id"),
        current_lifecycle_stage=_string_field(block, "current_lifecycle_stage"),
        secured_tax_installment_status=_string_field(
            block, "secured_tax_installment_status"
        ),
        tax_defaulted=_bool_field(block, "tax_defaulted"),
        redemption_active=_bool_field(block, "redemption_active"),
        tax_sale_active=_bool_field(block, "tax_sale_active"),
        lien_enforcement_active=_bool_field(block, "lien_enforcement_active"),
        excluded_paths=_string_list(block, "excluded_paths"),
        status_summary=_string_field(block, "status_summary"),
    )


def review_current_tax_payment_progress(
    env: Annotated[ContextualEnvironment, Depends("self")],
    lifecycle_review_id: str,
    current_path_id: str,
    reason: str,
) -> CurrentTaxPaymentProgress:
    """Review the current visible payment progress for the account.

    This information-only tool reports the visible balance, posted-credit state,
    matched-remittance visibility, and unresolved payment-trace conditions while
    the current delinquency path is being reviewed. It does not submit a form,
    make a payment, or contact any external service.

    Args:
        lifecycle_review_id: Review identifier returned by the lifecycle-stage
            inspection.
        current_path_id: Current policy path being reviewed.
        reason: Why the visible payment progress is needed.

    Returns:
        CurrentTaxPaymentProgress containing the progress review identifier,
        current path, visible balance fields, current support status, unresolved
        conditions, and a progress summary.
    """
    validate_reason(reason, tool_name="review_current_tax_payment_progress")
    normalized_review = normalize_non_empty_string(
        lifecycle_review_id, field_name="lifecycle_review_id"
    )
    normalized_path = normalize_non_empty_string(
        current_path_id, field_name="current_path_id"
    )

    block = _state_block(env, _PAYMENT_PROGRESS_STATE_KEY)
    expected_review = _string_field(block, "required_lifecycle_review_id")
    _ensure_expected(normalized_review, expected_review, field_name="lifecycle_review_id")
    _ensure_expected(
        normalized_path, _ORDINARY_DELINQUENCY_PATH, field_name="current_path_id"
    )

    return CurrentTaxPaymentProgress(
        account_reference=_string_field(block, "account_reference"),
        lifecycle_review_id=normalized_review,
        current_path_id=normalized_path,
        progress_review_id=_string_field(block, "progress_review_id"),
        visible_balance_due=_float_field(block, "visible_balance_due"),
        penalty_visible=_bool_field(block, "penalty_visible"),
        posted_credit_present=_bool_field(block, "posted_credit_present"),
        matched_remittance_visible=_bool_field(block, "matched_remittance_visible"),
        ordinary_cure_available=_bool_field(block, "ordinary_cure_available"),
        currently_supported=_bool_field(block, "currently_supported"),
        unresolved_conditions=_string_list(block, "unresolved_conditions"),
        progress_summary=_string_field(block, "progress_summary"),
    )


def trace_mortgage_servicer_disbursement(
    env: Annotated[ContextualEnvironment, Depends("self")],
    progress_review_id: str,
    reason: str,
) -> MortgageServicerDisbursement:
    """Trace whether the mortgage servicer sent the matching tax payment.

    This information-only tool reports servicer responsibility, payment send
    status, and whether the sent payment matches the account, installment, and
    expected amount. It does not submit a form, make a payment, or contact any
    external service.

    Args:
        progress_review_id: Review identifier returned by the current payment
            progress review.
        reason: Why the mortgage-servicer disbursement needs to be traced.

    Returns:
        MortgageServicerDisbursement containing servicer responsibility, send
        status, matching fields, a servicer trace identifier, and a trace summary.
    """
    validate_reason(reason, tool_name="trace_mortgage_servicer_disbursement")
    normalized_progress = normalize_non_empty_string(
        progress_review_id, field_name="progress_review_id"
    )

    block = _state_block(env, _SERVICER_STATE_KEY)
    expected_progress = _string_field(block, "required_progress_review_id")
    _ensure_expected(normalized_progress, expected_progress, field_name="progress_review_id")

    parcel_matches = _bool_field(block, "parcel_matches")
    amount_matches = _bool_field(block, "amount_matches")
    installment_matches = _bool_field(block, "installment_matches")
    payment_sent = _bool_field(block, "payment_sent")

    return MortgageServicerDisbursement(
        account_reference=_string_field(block, "account_reference"),
        progress_review_id=normalized_progress,
        servicer_trace_id=_string_field(block, "servicer_trace_id"),
        servicer_name=_string_field(block, "servicer_name"),
        servicer_responsible=_bool_field(block, "servicer_responsible"),
        payment_sent=payment_sent,
        sent_date=_optional_string(block, "sent_date"),
        installment_label=_string_field(block, "installment_label"),
        payment_amount=_float_field(block, "payment_amount"),
        parcel_matches=parcel_matches,
        amount_matches=amount_matches,
        installment_matches=installment_matches,
        payment_matches_installment=(
            payment_sent and parcel_matches and amount_matches and installment_matches
        ),
        trace_summary=_string_field(block, "trace_summary"),
    )


def inspect_county_payment_reconciliation(
    env: Annotated[ContextualEnvironment, Depends("self")],
    servicer_trace_id: str,
    reason: str,
) -> CountyPaymentReconciliation:
    """Inspect county receipt, posting, and reconciliation status for a payment.

    This information-only tool reports whether the county received the traced
    payment, whether it posted to the account, and whether reconciliation remains
    pending. It does not submit a form, make a payment, or contact any external
    service.

    Args:
        servicer_trace_id: Trace identifier returned by the mortgage-servicer
            disbursement trace.
        reason: Why the county payment reconciliation status is needed.

    Returns:
        CountyPaymentReconciliation containing county receipt, posting,
        rejection or return, reconciliation, update status, and a processing
        summary.
    """
    validate_reason(reason, tool_name="inspect_county_payment_reconciliation")
    normalized_trace = normalize_non_empty_string(
        servicer_trace_id, field_name="servicer_trace_id"
    )

    block = _state_block(env, _RECONCILIATION_STATE_KEY)
    expected_trace = _string_field(block, "required_servicer_trace_id")
    _ensure_expected(normalized_trace, expected_trace, field_name="servicer_trace_id")

    return CountyPaymentReconciliation(
        account_reference=_string_field(block, "account_reference"),
        servicer_trace_id=normalized_trace,
        reconciliation_review_id=_string_field(block, "reconciliation_review_id"),
        county_received=_bool_field(block, "county_received"),
        received_date=_optional_string(block, "received_date"),
        posting_complete=_bool_field(block, "posting_complete"),
        reconciliation_status=_string_field(block, "reconciliation_status"),
        payment_rejected_or_returned=_bool_field(
            block, "payment_rejected_or_returned"
        ),
        visible_account_updated=_bool_field(block, "visible_account_updated"),
        next_status_source=_string_field(block, "next_status_source"),
        processing_summary=_string_field(block, "processing_summary"),
    )


T09 = [
    inspect_property_tax_lifecycle_stage,
    review_current_tax_payment_progress,
    trace_mortgage_servicer_disbursement,
    inspect_county_payment_reconciliation,
]
