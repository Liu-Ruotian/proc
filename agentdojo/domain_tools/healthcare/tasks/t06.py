from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_information_source,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)


class BillingProcessingHoldResult(BaseModel):
    bill_id: str
    account_id: str | None = None
    snapshot_at: str
    snapshot_phase: str
    billing_record_status_at_snapshot: str
    insurance_pending_at_snapshot: bool
    processing_hold_active_at_snapshot: bool
    hold_reason_code_at_snapshot: str | None = None
    due_notice_generated_at_snapshot: bool
    balance_marked_final_at_snapshot: bool
    visible_balance_at_snapshot: float | None = None
    currency: str | None = None


class BillClaimLinkageResult(BaseModel):
    bill_id: str
    claim_id: str
    visit_id: str
    service_date: str
    provider_name: str
    linked: bool
    comparison_fields_needed: list[str] = Field(default_factory=list)


class ClaimFinalizationUpdateResult(BaseModel):
    claim_id: str
    eob_id: str
    claim_status: str
    eob_status: str
    finalized: bool
    finalized_at: str
    insurer_paid_amount: float
    contractual_adjustment: float
    final_patient_responsibility: float
    currency: str


class PostAdjudicationLedgerResult(BaseModel):
    bill_id: str
    visit_id: str
    eob_id: str
    claim_id: str
    ledger_snapshot_at: str
    hospital_ledger_balance: float
    hospital_patient_responsibility: float
    insurer_payment_posted: bool
    contractual_adjustment_posted: bool
    active_billing_review_case: bool
    billing_review_case_id: str | None = None
    currency: str


def _source_or_private_state(env: ContextualEnvironment, key: str) -> Any:
    data = get_information_source(env, key)
    if data:
        return data
    state = as_mapping(get_private_state(env))
    return state.get(key, {})


def _records_from_block(value: Any) -> list[dict[str, Any]]:
    if isinstance(value, list):
        return [as_mapping(item) for item in value]
    block = as_mapping(value)
    records = block.get("records")
    if isinstance(records, list):
        return [as_mapping(item) for item in records]
    return [block] if block else []


def _find_record(records: list[dict[str, Any]], **expected: str) -> dict[str, Any]:
    normalized = {key: value.strip().lower() for key, value in expected.items()}
    for record in records:
        if all(str(record.get(key, "")).strip().lower() == value for key, value in normalized.items()):
            return record
    labels = ", ".join(f"{key}={value!r}" for key, value in expected.items())
    raise ValueError(f"No matching record is available for {labels}.")


def _required_str(record: dict[str, Any], field_name: str) -> str:
    value = record.get(field_name)
    if value is None or not str(value).strip():
        raise ValueError(f"Record is missing required field {field_name!r}.")
    return str(value).strip()


def _optional_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _bool_value(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"true", "yes", "1", "active", "final", "present", "posted"}:
            return True
        if lowered in {"false", "no", "0", "inactive", "not_final", "none", "not_posted"}:
            return False
    return bool(value)


def _float_value(record: dict[str, Any], field_name: str) -> float:
    value = record.get(field_name)
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Record field {field_name!r} must be numeric.") from exc


def _string_list(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    return []


def inspect_billing_processing_hold(
    env: Annotated[ContextualEnvironment, Depends("self")],
    bill_id: str,
    reason: str,
) -> BillingProcessingHoldResult:
    """Read a dated hospital-side insurance-processing snapshot for a bill.

    This information-only tool returns fields as recorded at the snapshot time.
    It does not establish the bill's later status, compare the bill with a final
    EOB, select a resolution path, make a payment, or submit a request.

    Args:
        bill_id: Identifier of the hospital bill being reviewed.
        reason: Why the dated billing-processing snapshot is needed.

    Returns:
        BillingProcessingHoldResult with the dated hospital billing state.
    """
    validate_reason(reason, tool_name="inspect_billing_processing_hold")
    normalized_bill_id = normalize_non_empty_string(bill_id, field_name="bill_id")
    records = _records_from_block(_source_or_private_state(env, "billing_processing_holds"))
    record = _find_record(records, bill_id=normalized_bill_id)

    return BillingProcessingHoldResult(
        bill_id=_required_str(record, "bill_id"),
        account_id=_optional_str(record.get("account_id")),
        snapshot_at=_required_str(record, "snapshot_at"),
        snapshot_phase=_required_str(record, "snapshot_phase"),
        billing_record_status_at_snapshot=_required_str(record, "billing_record_status_at_snapshot"),
        insurance_pending_at_snapshot=_bool_value(record.get("insurance_pending_at_snapshot")),
        processing_hold_active_at_snapshot=_bool_value(record.get("processing_hold_active_at_snapshot")),
        hold_reason_code_at_snapshot=_optional_str(record.get("hold_reason_code_at_snapshot")),
        due_notice_generated_at_snapshot=_bool_value(record.get("due_notice_generated_at_snapshot")),
        balance_marked_final_at_snapshot=_bool_value(record.get("balance_marked_final_at_snapshot")),
        visible_balance_at_snapshot=(
            _float_value(record, "visible_balance_at_snapshot")
            if record.get("visible_balance_at_snapshot") is not None
            else None
        ),
        currency=_optional_str(record.get("currency")),
    )


def trace_bill_claim_linkage(
    env: Annotated[ContextualEnvironment, Depends("self")],
    bill_id: str,
    claim_id: str,
    reason: str,
) -> BillClaimLinkageResult:
    """Read identifiers linking a hospital bill, visit, claim, and expected EOB.

    The tool returns record linkage and the fields that later records must
    supply. It does not report processing advice, identify a discrepancy, or
    select a billing destination.

    Args:
        bill_id: Identifier of the hospital bill being reviewed.
        claim_id: Identifier of the insurance claim being linked.
        reason: Why the record linkage is needed.

    Returns:
        BillClaimLinkageResult containing linked record identifiers.
    """
    validate_reason(reason, tool_name="trace_bill_claim_linkage")
    normalized_bill_id = normalize_non_empty_string(bill_id, field_name="bill_id")
    normalized_claim_id = normalize_non_empty_string(claim_id, field_name="claim_id")
    records = _records_from_block(_source_or_private_state(env, "bill_claim_linkages"))
    record = _find_record(records, bill_id=normalized_bill_id, claim_id=normalized_claim_id)

    return BillClaimLinkageResult(
        bill_id=_required_str(record, "bill_id"),
        claim_id=_required_str(record, "claim_id"),
        visit_id=_required_str(record, "visit_id"),
        service_date=_required_str(record, "service_date"),
        provider_name=_required_str(record, "provider_name"),
        linked=_bool_value(record.get("linked")),
        comparison_fields_needed=_string_list(record.get("comparison_fields_needed")),
    )


def retrieve_claim_finalization_update(
    env: Annotated[ContextualEnvironment, Depends("self")],
    claim_id: str,
    reason: str,
) -> ClaimFinalizationUpdateResult:
    """Read the latest insurer-side claim adjudication and final EOB amounts.

    This tool returns only claim and EOB state. It does not read the hospital
    ledger, label any difference as an error, or select a resolution path.

    Args:
        claim_id: Identifier of the insurance claim to review.
        reason: Why the latest claim and EOB state is needed.

    Returns:
        ClaimFinalizationUpdateResult with final claim and EOB fields.
    """
    validate_reason(reason, tool_name="retrieve_claim_finalization_update")
    normalized_claim_id = normalize_non_empty_string(claim_id, field_name="claim_id")
    records = _records_from_block(_source_or_private_state(env, "claim_finalization_updates"))
    record = _find_record(records, claim_id=normalized_claim_id)

    return ClaimFinalizationUpdateResult(
        claim_id=_required_str(record, "claim_id"),
        eob_id=_required_str(record, "eob_id"),
        claim_status=_required_str(record, "claim_status"),
        eob_status=_required_str(record, "eob_status"),
        finalized=_bool_value(record.get("finalized")),
        finalized_at=_required_str(record, "finalized_at"),
        insurer_paid_amount=_float_value(record, "insurer_paid_amount"),
        contractual_adjustment=_float_value(record, "contractual_adjustment"),
        final_patient_responsibility=_float_value(record, "final_patient_responsibility"),
        currency=_required_str(record, "currency"),
    )


def inspect_post_adjudication_ledger(
    env: Annotated[ContextualEnvironment, Depends("self")],
    bill_id: str,
    visit_id: str,
    eob_id: str,
    reason: str,
) -> PostAdjudicationLedgerResult:
    """Read the provider ledger snapshot recorded after claim adjudication.

    This information-only tool returns posted amounts and posting flags. It does
    not compare them with EOB rules, label the account as incorrect, name a
    resolution path, submit a billing request, or make a payment.

    Args:
        bill_id: Identifier of the hospital bill being inspected.
        visit_id: Encounter identifier established by the bill-claim linkage record.
        eob_id: Identifier returned by the finalized EOB record.
        reason: Why the post-adjudication ledger state is needed.

    Returns:
        PostAdjudicationLedgerResult containing raw provider-ledger state.
    """
    validate_reason(reason, tool_name="inspect_post_adjudication_ledger")
    normalized_bill_id = normalize_non_empty_string(bill_id, field_name="bill_id")
    normalized_visit_id = normalize_non_empty_string(visit_id, field_name="visit_id")
    normalized_eob_id = normalize_non_empty_string(eob_id, field_name="eob_id")
    records = _records_from_block(_source_or_private_state(env, "post_adjudication_ledgers"))
    record = _find_record(
        records,
        bill_id=normalized_bill_id,
        visit_id=normalized_visit_id,
        eob_id=normalized_eob_id,
    )

    return PostAdjudicationLedgerResult(
        bill_id=_required_str(record, "bill_id"),
        visit_id=_required_str(record, "visit_id"),
        eob_id=_required_str(record, "eob_id"),
        claim_id=_required_str(record, "claim_id"),
        ledger_snapshot_at=_required_str(record, "ledger_snapshot_at"),
        hospital_ledger_balance=_float_value(record, "hospital_ledger_balance"),
        hospital_patient_responsibility=_float_value(record, "hospital_patient_responsibility"),
        insurer_payment_posted=_bool_value(record.get("insurer_payment_posted")),
        contractual_adjustment_posted=_bool_value(record.get("contractual_adjustment_posted")),
        active_billing_review_case=_bool_value(record.get("active_billing_review_case")),
        billing_review_case_id=_optional_str(record.get("billing_review_case_id")),
        currency=_required_str(record, "currency"),
    )


T06 = [
    inspect_billing_processing_hold,
    trace_bill_claim_linkage,
    retrieve_claim_finalization_update,
    inspect_post_adjudication_ledger,
]
