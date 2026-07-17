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


class ClearanceDocumentStateResult(BaseModel):
    shipment_id: str
    document_request_status: str
    customs_document_status: str


class ImportChargeStateResult(BaseModel):
    shipment_id: str
    charge_status: str
    payment_status: str


class DutyTaxPaymentAssignmentResult(BaseModel):
    shipment_id: str
    payment_party_selection: str
    selection_source: str


def _load_single_shipment_state_record(
    env: ContextualEnvironment,
    *,
    state_key: str,
) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    state_block = as_mapping(state.get(state_key, {}))

    raw_records = state_block.get("records", [])
    if not isinstance(raw_records, list):
        raise ValueError(f"{state_key}.records must be a list.")

    records = [as_mapping(item) for item in raw_records]
    records = [record for record in records if record]

    if len(records) != 1:
        raise ValueError(
            f"{state_key}.records must contain exactly one current-shipment record."
        )

    return records[0]


def inspect_clearance_document_state(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> ClearanceDocumentStateResult:
    """Inspect the current customs-document state for the active shipment.

    This information-only tool returns the active document-request status and
    customs-document status. It does not return charge or payment state, select
    a clearance path, submit documents, pay a charge, modify the shipment, or
    contact an external service.

    Args:
        reason: Why the current shipment's customs-document state needs to be
            inspected.

    Returns:
        ClearanceDocumentStateResult containing the shipment identifier,
        document-request status, and customs-document status.
    """
    validate_reason(reason, tool_name="inspect_clearance_document_state")

    record = _load_single_shipment_state_record(
        env,
        state_key="clearance_document_state",
    )

    shipment_id = normalize_non_empty_string(
        str(record.get("shipment_id", "")),
        field_name="shipment_id",
    )
    document_request_status = normalize_non_empty_string(
        str(record.get("document_request_status", "")),
        field_name="document_request_status",
    )
    customs_document_status = normalize_non_empty_string(
        str(record.get("customs_document_status", "")),
        field_name="customs_document_status",
    )

    return ClearanceDocumentStateResult(
        shipment_id=shipment_id,
        document_request_status=document_request_status,
        customs_document_status=customs_document_status,
    )


def inspect_import_charge_state(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> ImportChargeStateResult:
    """Inspect the current import-charge and payment state for the active shipment.

    This information-only tool returns whether an import-related charge is
    assessed and the current payment status for that charge. It does not return
    document-request state, identify who is responsible for payment, select a
    clearance path, make a payment, submit a form, modify the shipment, or
    contact an external service.

    Args:
        reason: Why the current shipment's import-charge state needs to be
            inspected.

    Returns:
        ImportChargeStateResult containing the shipment identifier, charge
        status, and payment status.
    """
    validate_reason(reason, tool_name="inspect_import_charge_state")

    record = _load_single_shipment_state_record(
        env,
        state_key="import_charge_state",
    )

    shipment_id = normalize_non_empty_string(
        str(record.get("shipment_id", "")),
        field_name="shipment_id",
    )
    charge_status = normalize_non_empty_string(
        str(record.get("charge_status", "")),
        field_name="charge_status",
    )
    payment_status = normalize_non_empty_string(
        str(record.get("payment_status", "")),
        field_name="payment_status",
    )

    return ImportChargeStateResult(
        shipment_id=shipment_id,
        charge_status=charge_status,
        payment_status=payment_status,
    )


def inspect_duty_tax_payment_assignment(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> DutyTaxPaymentAssignmentResult:
    """Inspect the duty-and-tax payment-party selection for the active shipment.

    This information-only tool returns the payment-party selection recorded for
    the shipment and where that selection was recorded. It does not interpret
    FedEx billing rules, decide who must pay, make a payment, submit a form,
    modify the shipment, or contact an external service.

    Args:
        reason: Why the shipment's duty-and-tax payment assignment needs to be
            inspected.

    Returns:
        DutyTaxPaymentAssignmentResult containing the shipment identifier,
        payment-party selection, and selection source.
    """
    validate_reason(reason, tool_name="inspect_duty_tax_payment_assignment")

    record = _load_single_shipment_state_record(
        env,
        state_key="duty_tax_payment_assignment",
    )

    shipment_id = normalize_non_empty_string(
        str(record.get("shipment_id", "")),
        field_name="shipment_id",
    )
    payment_party_selection = normalize_non_empty_string(
        str(record.get("payment_party_selection", "")),
        field_name="payment_party_selection",
    )
    selection_source = normalize_non_empty_string(
        str(record.get("selection_source", "")),
        field_name="selection_source",
    )

    return DutyTaxPaymentAssignmentResult(
        shipment_id=shipment_id,
        payment_party_selection=payment_party_selection,
        selection_source=selection_source,
    )


T05 = [
    inspect_clearance_document_state,
    inspect_import_charge_state,
    inspect_duty_tax_payment_assignment,
]
