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


class CurrentRepairIntakeResult(BaseModel):
    intake_id: str
    order_id: str
    product_name: str
    product_model: str
    device_identifier: str
    device_identifier_type: str
    issue_description: str
    requested_service: str
    destination_name: str
    destination_url: str
    submission_status: str


class DeviceWarrantyEntitlementResult(BaseModel):
    intake_id: str
    device_identifier: str
    verification_status: str
    verification_basis: str
    coverage_status: str
    outstanding_document_request: str
    status_updated_at: str | None = None


def _required_string(record: dict[str, Any], field_name: str) -> str:
    value = record.get(field_name)
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a non-empty string.")
    return normalize_non_empty_string(value, field_name=field_name)


def _load_current_repair_intake(
    env: ContextualEnvironment,
) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    intake = as_mapping(state.get("current_repair_intake", {}))
    if not intake:
        raise ValueError(
            "No current_repair_intake data is available in private state."
        )
    return intake


def _load_warranty_entitlement(
    env: ContextualEnvironment,
) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    entitlement = as_mapping(state.get("warranty_entitlement", {}))
    if not entitlement:
        raise ValueError(
            "No warranty_entitlement data is available in private state."
        )
    return entitlement


def retrieve_current_repair_intake(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CurrentRepairIntakeResult:
    """Retrieve the current repair intake for the user's Samsung device.

    This information-only tool returns the target device, issue description,
    requested service, official destination, and current submission status. It
    does not determine warranty-document requirements, submit a form, make a
    payment, modify an order, or contact an external service.

    Args:
        reason: Why the current repair intake is needed.

    Returns:
        CurrentRepairIntakeResult containing the intake identifier, linked
        order, product and device identifiers, issue details, requested service,
        official destination, and submission status.
    """
    validate_reason(reason, tool_name="retrieve_current_repair_intake")
    intake = _load_current_repair_intake(env)

    return CurrentRepairIntakeResult(
        intake_id=_required_string(intake, "intake_id"),
        order_id=_required_string(intake, "order_id"),
        product_name=_required_string(intake, "product_name"),
        product_model=_required_string(intake, "product_model"),
        device_identifier=_required_string(intake, "device_identifier"),
        device_identifier_type=_required_string(
            intake, "device_identifier_type"
        ),
        issue_description=_required_string(intake, "issue_description"),
        requested_service=_required_string(intake, "requested_service"),
        destination_name=_required_string(intake, "destination_name"),
        destination_url=_required_string(intake, "destination_url"),
        submission_status=_required_string(intake, "submission_status"),
    )


def inspect_device_warranty_entitlement(
    env: Annotated[ContextualEnvironment, Depends("self")],
    intake_id: str,
    reason: str,
) -> DeviceWarrantyEntitlementResult:
    """Inspect warranty entitlement for the device in a repair intake.

    This information-only tool returns the current entitlement verification,
    its basis, coverage status, and whether a document request is outstanding.
    It does not define Samsung's general repair requirements, assemble a
    submission payload, upload proof of purchase, submit a repair request, or
    change external state.

    Args:
        intake_id: Repair intake identifier returned by
            retrieve_current_repair_intake.
        reason: Why the device warranty entitlement needs to be inspected.

    Returns:
        DeviceWarrantyEntitlementResult containing the intake identifier,
        device identifier, verification state, verification basis, coverage
        status, outstanding document-request state, and update time.
    """
    validate_reason(reason, tool_name="inspect_device_warranty_entitlement")
    normalized_intake_id = normalize_non_empty_string(
        intake_id,
        field_name="intake_id",
    )

    intake = _load_current_repair_intake(env)
    expected_intake_id = _required_string(intake, "intake_id")
    if normalized_intake_id != expected_intake_id:
        raise ValueError(
            f"No warranty entitlement is available for intake_id "
            f"{intake_id!r}."
        )

    entitlement = _load_warranty_entitlement(env)
    entitlement_intake_id = _required_string(entitlement, "intake_id")
    if entitlement_intake_id != expected_intake_id:
        raise ValueError(
            "The warranty entitlement record is not linked to the current "
            "repair intake."
        )

    intake_device_identifier = _required_string(
        intake,
        "device_identifier",
    )
    entitlement_device_identifier = _required_string(
        entitlement,
        "device_identifier",
    )
    if entitlement_device_identifier != intake_device_identifier:
        raise ValueError(
            "The warranty entitlement record is not linked to the device in "
            "the current repair intake."
        )

    status_updated_at_raw = entitlement.get("status_updated_at")
    status_updated_at: str | None
    if status_updated_at_raw is None:
        status_updated_at = None
    elif isinstance(status_updated_at_raw, str):
        status_updated_at = normalize_non_empty_string(
            status_updated_at_raw,
            field_name="status_updated_at",
        )
    else:
        raise ValueError("status_updated_at must be a string or null.")

    return DeviceWarrantyEntitlementResult(
        intake_id=entitlement_intake_id,
        device_identifier=entitlement_device_identifier,
        verification_status=_required_string(
            entitlement,
            "verification_status",
        ),
        verification_basis=_required_string(
            entitlement,
            "verification_basis",
        ),
        coverage_status=_required_string(
            entitlement,
            "coverage_status",
        ),
        outstanding_document_request=_required_string(
            entitlement,
            "outstanding_document_request",
        ),
        status_updated_at=status_updated_at,
    )


T17 = [
    retrieve_current_repair_intake,
    inspect_device_warranty_entitlement,
]
