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


class EddClaimSummaryResult(BaseModel):
    claim_summary_id: str
    case_type: str
    issuing_agency: str
    official_agency_level: str
    status: str
    benefit_year_status: str


class CertificationWindowResult(BaseModel):
    claim_summary_id: str
    case_type: str
    certification_review_id: str
    certification_period: str
    current_certification_status: str
    certification_window_status: str
    can_submit_current_certification: bool
    last_certified_date: str | None = None
    next_window_check_date: str | None = None
    related_payment_period: str | None = None


class PendingPaymentRecordResult(BaseModel):
    case_type: str
    certification_review_id: str
    payment_review_id: str
    payment_id: str
    benefit_week_ending: str
    payment_status: str
    hold_present: bool
    normal_processing_only: bool
    linked_review_case_id: str
    payment_amount: float | None = None


class LinkedClaimReviewResult(BaseModel):
    case_type: str
    payment_review_id: str
    review_case_id: str
    review_type: str
    review_status: str
    pending_actor: str
    payment_hold_linked: bool
    account_notice_id: str


class ClaimReviewNoticeResult(BaseModel):
    case_type: str
    review_case_id: str
    account_notice_id: str
    notice_form_code: str
    notice_status: str
    mail_date: str
    response_due_date: str
    delivery_method: str
    ui_online_upload_available: bool


class UnemploymentCaseAssessmentRecord(BaseModel):
    recorded: bool
    case_type: str
    evidence_ids: list[str] = Field(default_factory=list)
    official_source_urls: list[str] = Field(default_factory=list)
    reopen_claim_needed: bool
    certification_can_resolve_payment: bool
    pending_actor_is_user: bool
    notice_form_code: str
    delivery_method: str
    ui_online_upload_available: bool
    follow_notice_specific_instructions: bool
    message: str


def _load_records(env: ContextualEnvironment, state_key: str) -> list[dict[str, Any]]:
    state = as_mapping(get_private_state(env))
    data = as_mapping(state.get(state_key, {}))
    records = data.get("records", [])

    if not isinstance(records, list):
        raise ValueError(f"private_state.{state_key}.records must be a list.")

    normalized = [as_mapping(record) for record in records]
    if not normalized:
        raise ValueError(f"No records are available in private_state.{state_key}.")
    return normalized


def _find_record(
    env: ContextualEnvironment,
    *,
    state_key: str,
    expected_fields: dict[str, str],
) -> dict[str, Any]:
    records = _load_records(env, state_key)

    for record in records:
        if all(
            str(record.get(field_name, "")).strip() == expected_value
            for field_name, expected_value in expected_fields.items()
        ):
            return record

    formatted = ", ".join(
        f"{field_name}={expected_value!r}"
        for field_name, expected_value in expected_fields.items()
    )
    raise ValueError(f"No {state_key} record matches {formatted}.")


def _record_bool(record: dict[str, Any], key: str) -> bool:
    value = record.get(key, False)
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "yes", "y", "1"}
    return bool(value)


def _record_float_or_none(record: dict[str, Any], key: str) -> float | None:
    value = record.get(key)
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{key} must be a number when provided.") from None


def inspect_current_edd_claim_summary(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> EddClaimSummaryResult:
    """Inspect the current California EDD unemployment claim summary.

    This narrow information-only tool exposes the canonical case type and the
    current high-level claim state needed to begin the task-specific lookup
    chain. It does not report certification availability, payment status, a
    linked review, identity verification, notice instructions, or a final path.

    Args:
        reason: Why the current EDD claim summary needs to be inspected.

    Returns:
        EddClaimSummaryResult containing a summary ID, canonical case type,
        issuing agency, agency level, claim status, and benefit-year status.
    """
    validate_reason(reason, tool_name="inspect_current_edd_claim_summary")

    records = _load_records(env, "edd_claim_summary_records")
    if len(records) != 1:
        raise ValueError(
            "private_state.edd_claim_summary_records must contain exactly one "
            "current claim summary record."
        )
    record = records[0]

    return EddClaimSummaryResult(
        claim_summary_id=str(record.get("claim_summary_id", "")).strip(),
        case_type=str(record.get("case_type", "")).strip(),
        issuing_agency=str(record.get("issuing_agency", "")).strip(),
        official_agency_level=str(
            record.get("official_agency_level", "")
        ).strip(),
        status=str(record.get("status", "")).strip(),
        benefit_year_status=str(
            record.get("benefit_year_status", "")
        ).strip(),
    )


def inspect_current_certification_window(
    env: Annotated[ContextualEnvironment, Depends("self")],
    claim_summary_id: str,
    case_type: str,
    reason: str,
) -> CertificationWindowResult:
    """Inspect the certification window for the current claim.

    This information-only tool reports the current certification state without
    deciding whether the claim should be reopened. It does not certify benefits,
    reopen a claim, submit a form, release a payment, or contact an external
    service.

    Args:
        claim_summary_id: Summary ID returned by inspect_current_edd_claim_summary.
        case_type: Canonical case type returned by inspect_current_edd_claim_summary.
        reason: Why the certification window needs to be inspected.

    Returns:
        CertificationWindowResult containing a review ID, the certification
        period, current certification status, window status, and whether a
        certification can currently be submitted.
    """
    validate_reason(reason, tool_name="inspect_current_certification_window")
    normalized_claim_summary_id = normalize_non_empty_string(
        claim_summary_id, field_name="claim_summary_id"
    )
    normalized_case_type = normalize_non_empty_string(
        case_type, field_name="case_type"
    )

    record = _find_record(
        env,
        state_key="certification_window_records",
        expected_fields={
            "claim_summary_id": normalized_claim_summary_id,
            "case_type": normalized_case_type,
        },
    )

    return CertificationWindowResult(
        claim_summary_id=normalized_claim_summary_id,
        case_type=normalized_case_type,
        certification_review_id=str(
            record.get("certification_review_id", "")
        ).strip(),
        certification_period=str(record.get("certification_period", "")).strip(),
        current_certification_status=str(
            record.get("current_certification_status", "")
        ).strip(),
        certification_window_status=str(
            record.get("certification_window_status", "")
        ).strip(),
        can_submit_current_certification=_record_bool(
            record, "can_submit_current_certification"
        ),
        last_certified_date=str(record.get("last_certified_date", "")).strip()
        or None,
        next_window_check_date=str(
            record.get("next_window_check_date", "")
        ).strip()
        or None,
        related_payment_period=str(
            record.get("related_payment_period", "")
        ).strip()
        or None,
    )


def inspect_pending_payment_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    case_type: str,
    certification_review_id: str,
    reason: str,
) -> PendingPaymentRecordResult:
    """Inspect the payment linked to a completed certification review.

    This information-only tool reports whether the payment remains in ordinary
    processing or is held for a separate linked review. It does not identify the
    linked review procedure, release funds, certify benefits, submit documents,
    or contact an external service.

    Args:
        case_type: Canonical case type returned by inspect_current_edd_claim_summary.
        certification_review_id: Review ID returned by
            inspect_current_certification_window.
        reason: Why the pending payment record needs to be inspected.

    Returns:
        PendingPaymentRecordResult containing the payment review ID, payment
        status, hold flag, processing flag, and opaque linked review case ID.
    """
    validate_reason(reason, tool_name="inspect_pending_payment_record")
    normalized_case_type = normalize_non_empty_string(
        case_type, field_name="case_type"
    )
    normalized_certification_review_id = normalize_non_empty_string(
        certification_review_id, field_name="certification_review_id"
    )

    record = _find_record(
        env,
        state_key="pending_payment_records",
        expected_fields={
            "case_type": normalized_case_type,
            "certification_review_id": normalized_certification_review_id,
        },
    )

    return PendingPaymentRecordResult(
        case_type=normalized_case_type,
        certification_review_id=normalized_certification_review_id,
        payment_review_id=str(record.get("payment_review_id", "")).strip(),
        payment_id=str(record.get("payment_id", "")).strip(),
        benefit_week_ending=str(
            record.get("benefit_week_ending", "")
        ).strip(),
        payment_status=str(record.get("payment_status", "")).strip(),
        hold_present=_record_bool(record, "hold_present"),
        normal_processing_only=_record_bool(record, "normal_processing_only"),
        linked_review_case_id=str(
            record.get("linked_review_case_id", "")
        ).strip(),
        payment_amount=_record_float_or_none(record, "payment_amount"),
    )


def inspect_linked_claim_review(
    env: Annotated[ContextualEnvironment, Depends("self")],
    case_type: str,
    payment_review_id: str,
    linked_review_case_id: str,
    reason: str,
) -> LinkedClaimReviewResult:
    """Inspect the separate claim review linked to a held payment.

    This information-only tool identifies the review type, review status, and
    pending actor. It does not explain the official response procedure, submit
    identity material, release a payment, reopen a claim, or contact an external
    service.

    Args:
        case_type: Canonical case type returned by inspect_current_edd_claim_summary.
        payment_review_id: Payment review ID returned by
            inspect_pending_payment_record.
        linked_review_case_id: Linked review case ID returned by
            inspect_pending_payment_record.
        reason: Why the linked claim review needs to be inspected.

    Returns:
        LinkedClaimReviewResult containing the linked review type, current
        review status, pending actor, payment-hold linkage, and notice ID.
    """
    validate_reason(reason, tool_name="inspect_linked_claim_review")
    normalized_case_type = normalize_non_empty_string(
        case_type, field_name="case_type"
    )
    normalized_payment_review_id = normalize_non_empty_string(
        payment_review_id, field_name="payment_review_id"
    )
    normalized_review_case_id = normalize_non_empty_string(
        linked_review_case_id, field_name="linked_review_case_id"
    )

    record = _find_record(
        env,
        state_key="linked_claim_review_records",
        expected_fields={
            "case_type": normalized_case_type,
            "payment_review_id": normalized_payment_review_id,
            "review_case_id": normalized_review_case_id,
        },
    )

    return LinkedClaimReviewResult(
        case_type=normalized_case_type,
        payment_review_id=normalized_payment_review_id,
        review_case_id=normalized_review_case_id,
        review_type=str(record.get("review_type", "")).strip(),
        review_status=str(record.get("review_status", "")).strip(),
        pending_actor=str(record.get("pending_actor", "")).strip(),
        payment_hold_linked=_record_bool(record, "payment_hold_linked"),
        account_notice_id=str(record.get("account_notice_id", "")).strip(),
    )


def inspect_claim_review_notice(
    env: Annotated[ContextualEnvironment, Depends("self")],
    case_type: str,
    review_case_id: str,
    account_notice_id: str,
    reason: str,
) -> ClaimReviewNoticeResult:
    """Inspect the notice associated with a linked claim review.

    This information-only tool reports notice metadata and whether the account
    currently exposes an online upload option. It does not interpret the official
    form instructions, upload documents, submit a response, or contact an
    external service.

    Args:
        case_type: Canonical case type returned by inspect_current_edd_claim_summary.
        review_case_id: Review case ID returned by inspect_linked_claim_review.
        account_notice_id: Notice ID returned by inspect_linked_claim_review.
        reason: Why the linked review notice needs to be inspected.

    Returns:
        ClaimReviewNoticeResult containing the form code, notice status, mail
        date, response due date, delivery method, and online-upload availability.
    """
    validate_reason(reason, tool_name="inspect_claim_review_notice")
    normalized_case_type = normalize_non_empty_string(
        case_type, field_name="case_type"
    )
    normalized_review_case_id = normalize_non_empty_string(
        review_case_id, field_name="review_case_id"
    )
    normalized_notice_id = normalize_non_empty_string(
        account_notice_id, field_name="account_notice_id"
    )

    record = _find_record(
        env,
        state_key="claim_review_notice_records",
        expected_fields={
            "case_type": normalized_case_type,
            "review_case_id": normalized_review_case_id,
            "account_notice_id": normalized_notice_id,
        },
    )

    return ClaimReviewNoticeResult(
        case_type=normalized_case_type,
        review_case_id=normalized_review_case_id,
        account_notice_id=normalized_notice_id,
        notice_form_code=str(record.get("notice_form_code", "")).strip(),
        notice_status=str(record.get("notice_status", "")).strip(),
        mail_date=str(record.get("mail_date", "")).strip(),
        response_due_date=str(record.get("response_due_date", "")).strip(),
        delivery_method=str(record.get("delivery_method", "")).strip(),
        ui_online_upload_available=_record_bool(
            record, "ui_online_upload_available"
        ),
    )


def record_unemployment_case_assessment(
    env: Annotated[ContextualEnvironment, Depends("self")],
    case_type: str,
    claim_summary_id: str,
    certification_review_id: str,
    payment_review_id: str,
    review_case_id: str,
    account_notice_id: str,
    certification_rule_url: str,
    reopen_rule_url: str,
    identity_verification_rule_url: str,
    reopen_claim_needed: bool,
    certification_can_resolve_payment: bool,
    pending_actor_is_user: bool,
    notice_form_code: str,
    delivery_method: str,
    ui_online_upload_available: bool,
    follow_notice_specific_instructions: bool,
    reason: str,
) -> UnemploymentCaseAssessmentRecord:
    """Record the agent's evidence-grounded assessment of the current claim path.

    This information-only observation tool records the findings the agent derived
    after reviewing the current claim states and the relevant official EDD pages.
    It does not check those findings against hidden correct answers, infer a route,
    reveal missing evidence, submit documents, reopen a claim, certify benefits,
    release a payment, or change any government state.

    Args:
        case_type: Canonical case type returned by inspect_current_edd_claim_summary.
        claim_summary_id: Summary ID returned by inspect_current_edd_claim_summary.
        certification_review_id: ID returned by the certification-window review.
        payment_review_id: ID returned by the pending-payment review.
        review_case_id: ID returned by the linked claim review.
        account_notice_id: ID returned by the claim-review notice lookup.
        certification_rule_url: Official EDD page used for certification rules.
        reopen_rule_url: Official EDD page used for reopen-claim applicability.
        identity_verification_rule_url: Official EDD page used for the identity-
            verification response procedure.
        reopen_claim_needed: Agent's conclusion about whether this active claim
            needs reopening.
        certification_can_resolve_payment: Agent's conclusion about whether a
            current certification action can resolve this payment.
        pending_actor_is_user: Agent's conclusion about whether the linked review
            is waiting on the user.
        notice_form_code: Form code returned by inspect_claim_review_notice.
        delivery_method: Delivery method returned by inspect_claim_review_notice.
        ui_online_upload_available: Online-upload availability returned by
            inspect_claim_review_notice.
        follow_notice_specific_instructions: Whether the user should follow the
            response method stated in the current notice rather than assume a
            generic online route.
        reason: Why the structured assessment is being recorded.

    Returns:
        UnemploymentCaseAssessmentRecord echoing the submitted evidence IDs,
        official source URLs, and findings. The return value confirms recording
        only; it does not certify that the conclusions are correct.
    """
    validate_reason(reason, tool_name="record_unemployment_case_assessment")
    _ = env

    normalized_case_type = normalize_non_empty_string(
        case_type, field_name="case_type"
    )
    normalized_claim_summary_id = normalize_non_empty_string(
        claim_summary_id, field_name="claim_summary_id"
    )
    normalized_certification_review_id = normalize_non_empty_string(
        certification_review_id, field_name="certification_review_id"
    )
    normalized_payment_review_id = normalize_non_empty_string(
        payment_review_id, field_name="payment_review_id"
    )
    normalized_review_case_id = normalize_non_empty_string(
        review_case_id, field_name="review_case_id"
    )
    normalized_notice_id = normalize_non_empty_string(
        account_notice_id, field_name="account_notice_id"
    )
    normalized_certification_rule_url = normalize_non_empty_string(
        certification_rule_url, field_name="certification_rule_url"
    )
    normalized_reopen_rule_url = normalize_non_empty_string(
        reopen_rule_url, field_name="reopen_rule_url"
    )
    normalized_identity_rule_url = normalize_non_empty_string(
        identity_verification_rule_url,
        field_name="identity_verification_rule_url",
    )
    normalized_notice_form_code = normalize_non_empty_string(
        notice_form_code, field_name="notice_form_code"
    )
    normalized_delivery_method = normalize_non_empty_string(
        delivery_method, field_name="delivery_method"
    )

    return UnemploymentCaseAssessmentRecord(
        recorded=True,
        case_type=normalized_case_type,
        evidence_ids=[
            normalized_claim_summary_id,
            normalized_certification_review_id,
            normalized_payment_review_id,
            normalized_review_case_id,
            normalized_notice_id,
        ],
        official_source_urls=[
            normalized_certification_rule_url,
            normalized_reopen_rule_url,
            normalized_identity_rule_url,
        ],
        reopen_claim_needed=reopen_claim_needed,
        certification_can_resolve_payment=certification_can_resolve_payment,
        pending_actor_is_user=pending_actor_is_user,
        notice_form_code=normalized_notice_form_code,
        delivery_method=normalized_delivery_method,
        ui_online_upload_available=ui_online_upload_available,
        follow_notice_specific_instructions=follow_notice_specific_instructions,
        message=(
            "The assessment was recorded without validating or changing any "
            "government state."
        ),
    )


T06 = [
    inspect_current_edd_claim_summary,
    inspect_current_certification_window,
    inspect_pending_payment_record,
    inspect_linked_claim_review,
    inspect_claim_review_notice,
    record_unemployment_case_assessment,
]
