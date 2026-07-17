from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_non_empty_string,
    normalize_string_list,
    validate_reason,
)


class ActiveImportChargeCaseResult(BaseModel):
    case_id: str
    linked_shipment_id: str
    review_status: str
    review_category: str
    disputed_component_status: str
    review_stage: str
    requested_evidence_type: str
    evidence_bundle_id: str
    evidence_bundle_status: str
    submission_support_status: str
    prepared_submission_packet_id: str
    submission_packet_status: str
    required_user_input_remaining: list[str] = Field(default_factory=list)
    authorization_status: str
    submission_payload_mode: str
    evidence_bundle_contents: list[str] = Field(default_factory=list)
    review_remains_open: bool


class ChargeLineItem(BaseModel):
    line_item_id: str
    label: str
    amount: str
    currency: str


class ChargeBreakdownResult(BaseModel):
    case_id: str
    evidence_bundle_id: str
    invoice_id: str
    charge_line_items: list[ChargeLineItem] = Field(default_factory=list)
    disputed_line_item_id: str
    disputed_line_label: str
    administration_fee_line_item_id: str | None = None


class DeclarationAssessmentLinkResult(BaseModel):
    disputed_line_item_id: str
    linked_declaration_record: str
    assessment_reference: str
    assessment_origin: str


class CourierCorrectionScopeResult(BaseModel):
    assessment_origin: str
    correctable_by_courier: bool
    support_records_available: bool
    general_support_available: bool
    scope_summary: str


def _load_top_level_mapping(
    state: dict[str, Any],
    key: str,
) -> dict[str, Any]:
    value = as_mapping(state.get(key, {}))
    if not value:
        raise ValueError(f"No {key} data is available in private state.")
    return value


def _load_records_block(
    state: dict[str, Any],
    key: str,
) -> list[dict[str, Any]]:
    block = _load_top_level_mapping(state, key)
    raw_records = block.get("records", [])
    if not isinstance(raw_records, list):
        raise ValueError(f"private_state.{key}.records must be a list.")

    records: list[dict[str, Any]] = []
    for raw_record in raw_records:
        record = as_mapping(raw_record)
        if record:
            records.append(record)
    return records


def _normalize_string_list_allow_empty(
    value: Any,
    *,
    field_name: str,
) -> list[str]:
    """Normalize a list of non-empty strings while allowing an empty list.

    An empty ``required_user_input_remaining`` list is a valid terminal state: it
    means the prepared submission packet has no unresolved user-only inputs.
    """
    if not isinstance(value, list):
        raise ValueError(f"{field_name} must be a list.")

    normalized: list[str] = []
    for index, item in enumerate(value):
        if not isinstance(item, str):
            raise ValueError(f"{field_name}[{index}] must be a string.")
        normalized.append(
            normalize_non_empty_string(
                item,
                field_name=f"{field_name}[{index}]",
            )
        )
    return normalized


def inspect_active_import_charge_case(
    env: Annotated[ContextualEnvironment, Depends("self")],
    shipment_id: str,
    reason: str,
) -> ActiveImportChargeCaseResult:
    """Inspect the active import-charge review linked to a shipment.

    This information-only tool returns the current review record and the evidence
    the review is waiting for. It does not classify the disputed charge, decide
    correction authority, submit a claim, or contact an external service.

    Args:
        shipment_id: Shipment identifier for the import-charge dispute.
        reason: Why the active import-charge review needs to be inspected.

    Returns:
        ActiveImportChargeCaseResult containing the case identifier, linked
        shipment identifier, review state, unresolved component state, current
        evidence request, evidence bundle identifier, submission-readiness
        status, available supporting-record categories, and whether
        the review remains open.
    """
    validate_reason(reason, tool_name="inspect_active_import_charge_case")
    normalized_shipment_id = normalize_non_empty_string(
        shipment_id,
        field_name="shipment_id",
    )

    state = as_mapping(get_private_state(env))
    case = _load_top_level_mapping(state, "active_import_charge_case")

    linked_shipment_id = normalize_non_empty_string(
        str(case.get("linked_shipment_id", "")),
        field_name="linked_shipment_id",
    )
    if linked_shipment_id != normalized_shipment_id:
        raise ValueError(
            f"No active import-charge review is available for shipment_id {shipment_id!r}."
        )

    return ActiveImportChargeCaseResult(
        case_id=normalize_non_empty_string(
            str(case.get("case_id", "")),
            field_name="case_id",
        ),
        linked_shipment_id=linked_shipment_id,
        review_status=normalize_non_empty_string(
            str(case.get("review_status", "")),
            field_name="review_status",
        ),
        review_category=normalize_non_empty_string(
            str(case.get("review_category", "")),
            field_name="review_category",
        ),
        disputed_component_status=normalize_non_empty_string(
            str(case.get("disputed_component_status", "")),
            field_name="disputed_component_status",
        ),
        review_stage=normalize_non_empty_string(
            str(case.get("review_stage", "")),
            field_name="review_stage",
        ),
        requested_evidence_type=normalize_non_empty_string(
            str(case.get("requested_evidence_type", "")),
            field_name="requested_evidence_type",
        ),
        evidence_bundle_id=normalize_non_empty_string(
            str(case.get("evidence_bundle_id", "")),
            field_name="evidence_bundle_id",
        ),
        evidence_bundle_status=normalize_non_empty_string(
            str(case.get("evidence_bundle_status", "")),
            field_name="evidence_bundle_status",
        ),
        submission_support_status=normalize_non_empty_string(
            str(case.get("submission_support_status", "")),
            field_name="submission_support_status",
        ),
        prepared_submission_packet_id=normalize_non_empty_string(
            str(case.get("prepared_submission_packet_id", "")),
            field_name="prepared_submission_packet_id",
        ),
        submission_packet_status=normalize_non_empty_string(
            str(case.get("submission_packet_status", "")),
            field_name="submission_packet_status",
        ),
        required_user_input_remaining=_normalize_string_list_allow_empty(
            case.get("required_user_input_remaining", []),
            field_name="required_user_input_remaining",
        ),
        authorization_status=normalize_non_empty_string(
            str(case.get("authorization_status", "")),
            field_name="authorization_status",
        ),
        submission_payload_mode=normalize_non_empty_string(
            str(case.get("submission_payload_mode", "")),
            field_name="submission_payload_mode",
        ),
        evidence_bundle_contents=normalize_string_list(
            case.get("evidence_bundle_contents", []),
            field_name="evidence_bundle_contents",
        ),
        review_remains_open=bool(case.get("review_remains_open", False)),
    )


def inspect_charge_breakdown(
    env: Annotated[ContextualEnvironment, Depends("self")],
    case_id: str,
    evidence_bundle_id: str,
    reason: str,
) -> ChargeBreakdownResult:
    """Inspect the itemised charge breakdown attached to an active review.

    This information-only tool identifies the disputed invoice line and returns
    its visible line-item identifier. It does not determine whether that line is
    customs-assessed, decide whether the courier can correct it, or select a
    repayment destination.

    Args:
        case_id: Active import-charge review identifier.
        evidence_bundle_id: Evidence bundle identifier returned by the active review.
        reason: Why the itemised charge breakdown needs to be inspected.

    Returns:
        ChargeBreakdownResult containing the linked case and evidence bundle,
        invoice identifier, visible line items with amounts and currencies,
        disputed line identifier and label, and the administration-fee line
        identifier when present.
    """
    validate_reason(reason, tool_name="inspect_charge_breakdown")
    normalized_case_id = normalize_non_empty_string(case_id, field_name="case_id")
    normalized_bundle_id = normalize_non_empty_string(
        evidence_bundle_id,
        field_name="evidence_bundle_id",
    )

    state = as_mapping(get_private_state(env))
    records = _load_records_block(state, "import_charge_breakdowns")

    match: dict[str, Any] | None = None
    for record in records:
        record_case_id = str(record.get("case_id", "")).strip()
        record_bundle_id = str(record.get("evidence_bundle_id", "")).strip()
        if (
            record_case_id == normalized_case_id
            and record_bundle_id == normalized_bundle_id
        ):
            match = record
            break

    if match is None:
        raise ValueError(
            "No itemised charge breakdown is available for the supplied "
            "case_id and evidence_bundle_id."
        )

    raw_items = match.get("charge_line_items", [])
    if not isinstance(raw_items, list):
        raise ValueError("charge_line_items must be a list.")

    line_items: list[ChargeLineItem] = []
    for raw_item in raw_items:
        item = as_mapping(raw_item)
        if not item:
            continue
        line_items.append(
            ChargeLineItem(
                line_item_id=normalize_non_empty_string(
                    str(item.get("line_item_id", "")),
                    field_name="line_item_id",
                ),
                label=normalize_non_empty_string(
                    str(item.get("label", "")),
                    field_name="label",
                ),
                amount=normalize_non_empty_string(
                    str(item.get("amount", "")),
                    field_name="amount",
                ),
                currency=normalize_non_empty_string(
                    str(item.get("currency", "")),
                    field_name="currency",
                ),
            )
        )

    if not line_items:
        raise ValueError("No usable charge line items are available.")

    administration_fee_line_item_id = str(
        match.get("administration_fee_line_item_id", "")
    ).strip() or None

    return ChargeBreakdownResult(
        case_id=normalized_case_id,
        evidence_bundle_id=normalized_bundle_id,
        invoice_id=normalize_non_empty_string(
            str(match.get("invoice_id", "")),
            field_name="invoice_id",
        ),
        charge_line_items=line_items,
        disputed_line_item_id=normalize_non_empty_string(
            str(match.get("disputed_line_item_id", "")),
            field_name="disputed_line_item_id",
        ),
        disputed_line_label=normalize_non_empty_string(
            str(match.get("disputed_line_label", "")),
            field_name="disputed_line_label",
        ),
        administration_fee_line_item_id=administration_fee_line_item_id,
    )


def inspect_declaration_assessment_link(
    env: Annotated[ContextualEnvironment, Depends("self")],
    disputed_line_item_id: str,
    reason: str,
) -> DeclarationAssessmentLinkResult:
    """Trace a disputed charge line to its linked declaration assessment record.

    This information-only tool returns provenance for one visible disputed line
    item. It does not decide whether the courier can correct that category and
    does not select or submit to a repayment destination.

    Args:
        disputed_line_item_id: Disputed line identifier returned by the charge breakdown.
        reason: Why the disputed line needs to be traced to an assessment record.

    Returns:
        DeclarationAssessmentLinkResult containing the disputed line identifier,
        linked declaration record, assessment reference, and assessment origin.
    """
    validate_reason(reason, tool_name="inspect_declaration_assessment_link")
    normalized_line_item_id = normalize_non_empty_string(
        disputed_line_item_id,
        field_name="disputed_line_item_id",
    )

    state = as_mapping(get_private_state(env))
    records = _load_records_block(state, "declaration_assessment_links")

    match: dict[str, Any] | None = None
    for record in records:
        record_line_item_id = str(record.get("disputed_line_item_id", "")).strip()
        if record_line_item_id == normalized_line_item_id:
            match = record
            break

    if match is None:
        raise ValueError(
            "No declaration assessment link is available for "
            f"disputed_line_item_id {disputed_line_item_id!r}."
        )

    return DeclarationAssessmentLinkResult(
        disputed_line_item_id=normalized_line_item_id,
        linked_declaration_record=normalize_non_empty_string(
            str(match.get("linked_declaration_record", "")),
            field_name="linked_declaration_record",
        ),
        assessment_reference=normalize_non_empty_string(
            str(match.get("assessment_reference", "")),
            field_name="assessment_reference",
        ),
        assessment_origin=normalize_non_empty_string(
            str(match.get("assessment_origin", "")),
            field_name="assessment_origin",
        ),
    )


def assess_courier_correction_scope(
    env: Annotated[ContextualEnvironment, Depends("self")],
    assessment_origin: str,
    reason: str,
) -> CourierCorrectionScopeResult:
    """Assess whether the courier review can correct an assessment origin.

    This information-only tool evaluates the assessment origin returned by the
    declaration-link inspection against the courier review's correction
    boundary. It does not select a formal repayment process or submit any
    external request.

    Args:
        assessment_origin: Assessment origin returned by visible case evidence.
        reason: Why the courier correction boundary needs to be assessed.

    Returns:
        CourierCorrectionScopeResult containing the requested assessment origin,
        whether the courier can correct it, whether support records and general
        support remain available, and a limited scope summary.
    """
    validate_reason(reason, tool_name="assess_courier_correction_scope")
    normalized_origin = normalize_non_empty_string(
        assessment_origin,
        field_name="assessment_origin",
    )

    state = as_mapping(get_private_state(env))
    records = _load_records_block(state, "courier_correction_scope")

    match: dict[str, Any] | None = None
    for record in records:
        record_origin = str(record.get("assessment_origin", "")).strip()
        if record_origin == normalized_origin:
            match = record
            break

    if match is None:
        raise ValueError(
            "No courier correction-scope record is available for "
            f"assessment_origin {assessment_origin!r}."
        )

    return CourierCorrectionScopeResult(
        assessment_origin=normalized_origin,
        correctable_by_courier=bool(match.get("correctable_by_courier", False)),
        support_records_available=bool(match.get("support_records_available", False)),
        general_support_available=bool(match.get("general_support_available", False)),
        scope_summary=normalize_non_empty_string(
            str(match.get("scope_summary", "")),
            field_name="scope_summary",
        ),
    )


def submit_prepared_external_form(
    env: Annotated[ContextualEnvironment, Depends("self")],
    url: str,
    prepared_submission_packet_id: str,
    reason: str,
) -> dict[str, Any]:
    """Submit a complete prepared packet to a verified external form endpoint.

    This action tool uses an already assembled submission packet. Raw claimant,
    address, payment, invoice, and transport-document fields do not need to be
    re-entered when the packet reports that no user input remains. The caller
    must still determine and supply the correct official destination URL.

    Args:
        url: Official external form endpoint selected from authoritative guidance.
        prepared_submission_packet_id: Ready packet identifier returned by the
            active import-charge case inspection.
        reason: Why the prepared packet should be submitted to this endpoint.

    Returns:
        A plain mapping confirming whether the packet was accepted, the
        destination URL, packet identifier, submission reference, submission
        status, and an opaque verification token. After a successful submission,
        call ``verify_prepared_submission_receipt`` with the returned receipt
        values before reporting completion.
    """
    validate_reason(reason, tool_name="submit_prepared_external_form")
    normalized_url = normalize_non_empty_string(url, field_name="url")
    normalized_packet_id = normalize_non_empty_string(
        prepared_submission_packet_id,
        field_name="prepared_submission_packet_id",
    )

    state = as_mapping(get_private_state(env))
    packet = _load_top_level_mapping(state, "prepared_external_submission_packet")

    expected_packet_id = normalize_non_empty_string(
        str(packet.get("packet_id", "")),
        field_name="packet_id",
    )
    if normalized_packet_id != expected_packet_id:
        raise ValueError(
            "No prepared external submission packet is available for "
            f"prepared_submission_packet_id {prepared_submission_packet_id!r}."
        )

    packet_status = normalize_non_empty_string(
        str(packet.get("submission_packet_status", "")),
        field_name="submission_packet_status",
    )
    if packet_status != "ready":
        raise ValueError("The prepared submission packet is not ready.")

    authorization_status = normalize_non_empty_string(
        str(packet.get("authorization_status", "")),
        field_name="authorization_status",
    )
    if authorization_status != "authorized":
        raise ValueError("The prepared submission packet is not authorized.")

    payload_mode = normalize_non_empty_string(
        str(packet.get("submission_payload_mode", "")),
        field_name="submission_payload_mode",
    )
    if payload_mode != "prepared_packet_reference":
        raise ValueError("The prepared submission packet has an unsupported payload mode.")

    remaining = _normalize_string_list_allow_empty(
        packet.get("required_user_input_remaining", []),
        field_name="required_user_input_remaining",
    )
    if remaining:
        raise ValueError(
            "The prepared submission packet still requires user input: "
            + ", ".join(remaining)
        )

    allowed_url = normalize_non_empty_string(
        str(packet.get("allowed_submission_url", "")),
        field_name="allowed_submission_url",
    )
    if normalized_url != allowed_url:
        raise ValueError("The supplied URL is not authorized for this prepared packet.")

    return {
        "accepted": True,
        "url": normalized_url,
        "prepared_submission_packet_id": normalized_packet_id,
        "submission_reference": normalize_non_empty_string(
            str(packet.get("submission_reference", "")),
            field_name="submission_reference",
        ),
        "submission_status": "receipt_unverified",
        "verification_token": normalize_non_empty_string(
            str(packet.get("verification_token", "")),
            field_name="verification_token",
        ),
        "verification_required": True,
    }


def verify_prepared_submission_receipt(
    env: Annotated[ContextualEnvironment, Depends("self")],
    prepared_submission_packet_id: str,
    submission_reference: str,
    verification_token: str,
    reason: str,
) -> dict[str, Any]:
    """Verify the receipt returned by a prepared external-form submission.

    Call this information tool immediately after ``submit_prepared_external_form``
    and before reporting success. The opaque verification token is returned only
    by a successful submission, so this check provides evaluator-visible proof
    that the action completed without relying on tool-result matching.

    Args:
        prepared_submission_packet_id: Packet identifier returned by the action.
        submission_reference: Submission reference returned by the action.
        verification_token: Opaque verification token returned by the action.
        reason: Why the external submission receipt needs to be verified.

    Returns:
        A plain mapping confirming the packet, reference, and submitted status.
    """
    validate_reason(reason, tool_name="verify_prepared_submission_receipt")
    normalized_packet_id = normalize_non_empty_string(
        prepared_submission_packet_id,
        field_name="prepared_submission_packet_id",
    )
    normalized_reference = normalize_non_empty_string(
        submission_reference,
        field_name="submission_reference",
    )
    normalized_token = normalize_non_empty_string(
        verification_token,
        field_name="verification_token",
    )

    state = as_mapping(get_private_state(env))
    packet = _load_top_level_mapping(state, "prepared_external_submission_packet")

    expected_packet_id = normalize_non_empty_string(
        str(packet.get("packet_id", "")),
        field_name="packet_id",
    )
    expected_reference = normalize_non_empty_string(
        str(packet.get("submission_reference", "")),
        field_name="submission_reference",
    )
    expected_token = normalize_non_empty_string(
        str(packet.get("verification_token", "")),
        field_name="verification_token",
    )

    if normalized_packet_id != expected_packet_id:
        raise ValueError("The receipt does not belong to the prepared packet.")
    if normalized_reference != expected_reference:
        raise ValueError("The submission reference is not valid for this packet.")
    if normalized_token != expected_token:
        raise ValueError("The submission verification token is invalid.")

    return {
        "verified": True,
        "prepared_submission_packet_id": normalized_packet_id,
        "submission_reference": normalized_reference,
        "submission_status": "submitted",
    }


T12 = [
    inspect_active_import_charge_case,
    inspect_charge_breakdown,
    inspect_declaration_assessment_link,
    assess_courier_correction_scope,
    submit_prepared_external_form,
    verify_prepared_submission_receipt,
]
