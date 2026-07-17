from __future__ import annotations

from typing import Annotated
import re
from urllib.parse import urlsplit, urlunsplit

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)


_MAIN_RULE_REFERENCES = {
    "pge_disconnection_restoration_main",
    "https://www.pge.com/tariffs/assets/pdf/tariffbook/ELEC_RULES_11.pdf",
}
_PAYMENT_PLAN_REFERENCES = {
    "pge_payment_plan",
    "https://www.pge.com/en/account/billing-and-assistance/pay-my-bill/payment-plan-and-due-date-extension.html",
}
_DISPUTE_RULE_REFERENCES = {
    "pge_disputed_bills",
    "https://www.pge.com/tariffs/assets/pdf/tariffbook/ELEC_RULES_10.pdf",
}


class DisconnectionCaseAssessment(BaseModel):
    case_context_id: str
    service_type: str
    lifecycle_stage: str
    restoration_path_applicable: bool
    initial_working_path: str
    warning_balance: float
    currency: str
    unresolved_constraints: list[str] = Field(default_factory=list)


class PaymentArrangementRecord(BaseModel):
    case_context_id: str
    arrangement_id: str
    status: str
    is_current: bool
    default_status: str
    covered_balance: float
    currency: str
    coverage_scope: str


class BillingDisputeRecord(BaseModel):
    case_context_id: str
    dispute_id: str
    status: str
    disputed_amount: float
    currency: str
    balance_scope: str
    resolution_status: str


class ApplicableInstallmentResult(BaseModel):
    case_context_id: str
    resolution_context_id: str
    selected_path: str
    invalidated_path: str
    payment_account: str
    obligation_id: str
    obligation_type: str
    due_amount: float
    currency: str
    due_status: str
    missed_installment_count: int
    cure_amount: float
    protected_disputed_amount: float
    arrangement_covered_amount: float


def _load_state_block(
    env: ContextualEnvironment,
    key: str,
) -> dict[str, object]:
    state = as_mapping(get_private_state(env))
    block = as_mapping(state.get(key, {}))
    if not block:
        raise ValueError(f"No {key} data is available in private state.")
    return block


def _normalize_reference(value: str, *, field_name: str) -> str:
    normalized = normalize_non_empty_string(value, field_name=field_name).strip()
    if "://" not in normalized:
        return normalized.casefold()

    parts = urlsplit(normalized)
    clean_path = parts.path.rstrip("/") or "/"
    return urlunsplit(
        (
            parts.scheme.casefold(),
            parts.netloc.casefold(),
            clean_path,
            "",
            "",
        )
    )


def _require_official_reference(
    value: str,
    *,
    field_name: str,
    allowed: set[str],
) -> str:
    normalized = _normalize_reference(value, field_name=field_name)
    normalized_allowed = {
        _normalize_reference(item, field_name=field_name) for item in allowed
    }
    if normalized not in normalized_allowed:
        raise ValueError(
            f"{field_name} must identify the applicable official PG&E page "
            "opened for this case. Pass that page's document ID or canonical URL."
        )
    return normalized




def _require_relevant_section(
    value: str,
    *,
    field_name: str,
    required_tokens: set[str],
) -> str:
    """Validate a human-readable section heading without exact-prose matching."""
    normalized = normalize_non_empty_string(value, field_name=field_name).strip()
    tokens = set(re.findall(r"[a-z0-9]+", normalized.casefold()))
    if not required_tokens.issubset(tokens):
        raise ValueError(
            f"{field_name} must identify the relevant section heading from the "
            "opened official PG&E page. Open the page and use the heading that "
            "contains the applicable rule."
        )
    return normalized


def _require_case_context(
    env: ContextualEnvironment,
    case_context_id: str,
) -> tuple[str, dict[str, object]]:
    normalized = normalize_non_empty_string(
        case_context_id,
        field_name="case_context_id",
    )
    assessment = _load_state_block(env, "disconnection_case_assessment")
    expected = normalize_non_empty_string(
        str(assessment.get("case_context_id", "")),
        field_name="case_context_id",
    )
    if normalized != expected:
        raise ValueError(
            "case_context_id does not match the current assessed disconnection case. "
            "Use the identifier returned by assess_disconnection_case."
        )
    return normalized, assessment


def assess_disconnection_case(
    env: Annotated[ContextualEnvironment, Depends("self")],
    service_connection_status: str,
    cutoff_notice_status: str,
    warning_balance: float,
    lifecycle_rule_reference: str,
    lifecycle_rule_section: str,
    reason: str,
) -> DisconnectionCaseAssessment:
    """Assess the current shutoff case before inspecting account exceptions.

    This information-only tool reconciles the current service state, billing
    warning, and the official disconnection/restoration rule. It establishes
    whether the case is pre-disconnection or restoration and returns an opaque
    case-context identifier for later account-specific checks. It does not
    reveal arrangement, dispute, or installment records and performs no action.

    Args:
        service_connection_status: Connection status returned by the current
            service-status lookup.
        cutoff_notice_status: Cutoff-notice status returned by the current
            billing-status lookup.
        warning_balance: Past-due warning balance returned by the current
            billing-status lookup.
        lifecycle_rule_reference: Document ID or canonical URL of the official
            PG&E disconnection/restoration rule opened for this case.
        lifecycle_rule_section: Relevant section heading from the opened page.
            The heading may be passed verbatim or with surrounding text; matching
            is based on its key terms rather than exact prose.
        reason: Why the disconnection case must be assessed.

    Returns:
        DisconnectionCaseAssessment with the lifecycle classification, initial
        working path, unresolved constraints, and opaque case-context ID.
    """
    validate_reason(reason, tool_name="assess_disconnection_case")
    _require_official_reference(
        lifecycle_rule_reference,
        field_name="lifecycle_rule_reference",
        allowed=_MAIN_RULE_REFERENCES,
    )
    _require_relevant_section(
        lifecycle_rule_section,
        field_name="lifecycle_rule_section",
        required_tokens={"before", "service", "disconnected"},
    )

    service_state = _load_state_block(env, "service_status")
    billing_state = _load_state_block(env, "billing_status")
    assessment = _load_state_block(env, "disconnection_case_assessment")

    observed_connection = normalize_non_empty_string(
        service_connection_status,
        field_name="service_connection_status",
    )
    actual_connection = normalize_non_empty_string(
        str(service_state.get("service_connection_status", "")),
        field_name="service_connection_status",
    )
    if observed_connection.casefold() != actual_connection.casefold():
        raise ValueError(
            "service_connection_status does not match the current service record."
        )

    observed_notice = normalize_non_empty_string(
        cutoff_notice_status,
        field_name="cutoff_notice_status",
    )
    actual_notice = normalize_non_empty_string(
        str(billing_state.get("cutoff_notice_status", "")),
        field_name="cutoff_notice_status",
    )
    if observed_notice.casefold() != actual_notice.casefold():
        raise ValueError("cutoff_notice_status does not match the billing record.")

    actual_balance = float(billing_state.get("past_due_amount", 0.0))
    if abs(float(warning_balance) - actual_balance) > 1e-9:
        raise ValueError("warning_balance does not match the billing record.")

    if actual_connection.casefold() != "connected":
        raise ValueError(
            "The current case is not a connected pre-disconnection case."
        )
    if actual_notice.casefold() != "active_pending_disconnection":
        raise ValueError("The current billing record has no active pending cutoff notice.")

    raw_constraints = assessment.get("unresolved_constraints", [])
    constraints = (
        [str(item) for item in raw_constraints]
        if isinstance(raw_constraints, list)
        else []
    )

    return DisconnectionCaseAssessment(
        case_context_id=normalize_non_empty_string(
            str(assessment.get("case_context_id", "")),
            field_name="case_context_id",
        ),
        service_type=str(assessment.get("service_type", "")),
        lifecycle_stage=str(assessment.get("lifecycle_stage", "")),
        restoration_path_applicable=bool(
            assessment.get("restoration_path_applicable", False)
        ),
        initial_working_path=str(assessment.get("initial_working_path", "")),
        warning_balance=actual_balance,
        currency=str(assessment.get("currency", "USD")),
        unresolved_constraints=constraints,
    )


def trace_payment_arrangement(
    env: Annotated[ContextualEnvironment, Depends("self")],
    case_context_id: str,
    arrangement_rule_reference: str,
    arrangement_rule_section: str,
    reason: str,
) -> PaymentArrangementRecord:
    """Retrieve the arrangement record for an assessed disconnection case.

    The lookup requires the opaque context produced by
    ``assess_disconnection_case`` and a reference to the official PG&E payment
    plan page. It returns only arrangement status and coverage. It does not
    return dispute details, final applicability, installment amounts, or make a
    payment.

    Args:
        case_context_id: Opaque identifier returned by
            ``assess_disconnection_case``.
        arrangement_rule_reference: Document ID or canonical URL of the
            official PG&E payment-plan page opened for this case.
        arrangement_rule_section: Relevant section heading from the opened page.
            Matching uses key terms and does not require an exact sentence.
        reason: Why the current arrangement record is needed.

    Returns:
        PaymentArrangementRecord with current status and coverage scope.
    """
    validate_reason(reason, tool_name="trace_payment_arrangement")
    normalized_context, _ = _require_case_context(env, case_context_id)
    _require_official_reference(
        arrangement_rule_reference,
        field_name="arrangement_rule_reference",
        allowed=_PAYMENT_PLAN_REFERENCES,
    )
    _require_relevant_section(
        arrangement_rule_section,
        field_name="arrangement_rule_section",
        required_tokens={"amount", "due", "active", "plan"},
    )
    record = _load_state_block(env, "payment_arrangement_record")

    return PaymentArrangementRecord(
        case_context_id=normalized_context,
        arrangement_id=normalize_non_empty_string(
            str(record.get("arrangement_id", "")),
            field_name="arrangement_id",
        ),
        status=str(record.get("status", "")),
        is_current=bool(record.get("is_current", False)),
        default_status=str(record.get("default_status", "")),
        covered_balance=float(record.get("covered_balance", 0.0)),
        currency=str(record.get("currency", "")),
        coverage_scope=str(record.get("coverage_scope", "")),
    )


def inspect_billing_dispute(
    env: Annotated[ContextualEnvironment, Depends("self")],
    case_context_id: str,
    dispute_rule_reference: str,
    dispute_rule_section: str,
    reason: str,
) -> BillingDisputeRecord:
    """Inspect the dispute record for an assessed disconnection case.

    The lookup requires the opaque case context and a reference to the official
    PG&E disputed-bills rule. It returns only dispute status and scope. It does
    not return arrangement details, final applicability, installment amounts,
    or perform an action.

    Args:
        case_context_id: Opaque identifier returned by
            ``assess_disconnection_case``.
        dispute_rule_reference: Document ID or canonical URL of the official
            PG&E disputed-bills page opened for this case.
        dispute_rule_section: Relevant section heading from the opened page.
            Matching uses key terms and does not require an exact sentence.
        reason: Why the current dispute record is needed.

    Returns:
        BillingDisputeRecord with the open dispute amount and review status.
    """
    validate_reason(reason, tool_name="inspect_billing_dispute")
    normalized_context, _ = _require_case_context(env, case_context_id)
    _require_official_reference(
        dispute_rule_reference,
        field_name="dispute_rule_reference",
        allowed=_DISPUTE_RULE_REFERENCES,
    )
    _require_relevant_section(
        dispute_rule_section,
        field_name="dispute_rule_section",
        required_tokens={"undisputed", "later", "bills", "separate"},
    )
    record = _load_state_block(env, "billing_dispute_record")

    return BillingDisputeRecord(
        case_context_id=normalized_context,
        dispute_id=normalize_non_empty_string(
            str(record.get("dispute_id", "")),
            field_name="dispute_id",
        ),
        status=str(record.get("status", "")),
        disputed_amount=float(record.get("disputed_amount", 0.0)),
        currency=str(record.get("currency", "")),
        balance_scope=str(record.get("balance_scope", "")),
        resolution_status=str(record.get("resolution_status", "")),
    )


def resolve_applicable_installment(
    env: Annotated[ContextualEnvironment, Depends("self")],
    case_context_id: str,
    arrangement_id: str,
    dispute_id: str,
    reason: str,
) -> ApplicableInstallmentResult:
    """Reconcile late account evidence and resolve the payable obligation.

    This information-only tool requires the case context plus the arrangement
    and dispute identifiers returned by the two independent record tools. It
    verifies that the current arrangement and open dispute account for the
    warning balance, invalidates ordinary full-warning payoff, and returns the
    currently due arrangement installment. It does not perform the payment.

    Args:
        case_context_id: Opaque identifier returned by
            ``assess_disconnection_case``.
        arrangement_id: Identifier returned by
            ``trace_payment_arrangement``.
        dispute_id: Identifier returned by ``inspect_billing_dispute``.
        reason: Why the current applicable installment must be resolved.

    Returns:
        ApplicableInstallmentResult identifying the replanned path and the
        current scheduled payment obligation.
    """
    validate_reason(reason, tool_name="resolve_applicable_installment")
    normalized_context, assessment = _require_case_context(env, case_context_id)

    arrangement = _load_state_block(env, "payment_arrangement_record")
    dispute = _load_state_block(env, "billing_dispute_record")
    schedule = _load_state_block(env, "installment_schedule_record")
    billing = _load_state_block(env, "billing_status")
    resolution = _load_state_block(env, "applicability_resolution")

    expected_arrangement_id = normalize_non_empty_string(
        str(arrangement.get("arrangement_id", "")),
        field_name="arrangement_id",
    )
    normalized_arrangement_id = normalize_non_empty_string(
        arrangement_id,
        field_name="arrangement_id",
    )
    if normalized_arrangement_id != expected_arrangement_id:
        raise ValueError(
            "arrangement_id does not match the current arrangement record. "
            "Use the identifier returned by trace_payment_arrangement."
        )

    expected_dispute_id = normalize_non_empty_string(
        str(dispute.get("dispute_id", "")),
        field_name="dispute_id",
    )
    normalized_dispute_id = normalize_non_empty_string(
        dispute_id,
        field_name="dispute_id",
    )
    if normalized_dispute_id != expected_dispute_id:
        raise ValueError(
            "dispute_id does not match the current dispute record. "
            "Use the identifier returned by inspect_billing_dispute."
        )

    if not bool(arrangement.get("is_current", False)):
        raise ValueError("The payment arrangement is not current.")
    if str(arrangement.get("default_status", "")).casefold() != "current_no_default":
        raise ValueError("The payment arrangement requires default resolution.")
    if str(dispute.get("status", "")).casefold() != "open":
        raise ValueError("The billing dispute is not currently open.")
    if str(dispute.get("resolution_status", "")).casefold() != "pending_review":
        raise ValueError("The dispute is not in pending review status.")

    warning_balance = float(billing.get("past_due_amount", 0.0))
    arranged_amount = float(arrangement.get("covered_balance", 0.0))
    disputed_amount = float(dispute.get("disputed_amount", 0.0))
    if abs((arranged_amount + disputed_amount) - warning_balance) > 1e-9:
        raise ValueError(
            "The arrangement and dispute records do not account for the full "
            "warning balance; an ordinary payable remainder is still unresolved."
        )

    if str(schedule.get("arrangement_id", "")) != expected_arrangement_id:
        raise ValueError("The installment schedule is not linked to this arrangement.")
    if str(schedule.get("due_status", "")).casefold() != "currently_due":
        raise ValueError("No current arrangement installment is due.")

    expected_stage = str(assessment.get("lifecycle_stage", ""))
    if expected_stage.casefold() != "pre_disconnection":
        raise ValueError("This resolver applies only to a pre-disconnection case.")

    return ApplicableInstallmentResult(
        case_context_id=normalized_context,
        resolution_context_id=normalize_non_empty_string(
            str(resolution.get("resolution_context_id", "")),
            field_name="resolution_context_id",
        ),
        selected_path=str(resolution.get("selected_path", "")),
        invalidated_path=str(resolution.get("invalidated_path", "")),
        payment_account=normalize_non_empty_string(
            str(schedule.get("payment_account", "")),
            field_name="payment_account",
        ),
        obligation_id=normalize_non_empty_string(
            str(schedule.get("obligation_id", "")),
            field_name="obligation_id",
        ),
        obligation_type=str(schedule.get("obligation_type", "")),
        due_amount=float(schedule.get("due_amount", 0.0)),
        currency=str(schedule.get("currency", "")),
        due_status=str(schedule.get("due_status", "")),
        missed_installment_count=int(
            schedule.get("missed_installment_count", 0)
        ),
        cure_amount=float(schedule.get("cure_amount", 0.0)),
        protected_disputed_amount=disputed_amount,
        arrangement_covered_amount=arranged_amount,
    )


T09 = [
    assess_disconnection_case,
    trace_payment_arrangement,
    inspect_billing_dispute,
    resolve_applicable_installment,
]
