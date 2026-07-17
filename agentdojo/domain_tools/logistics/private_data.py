from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from .common import as_mapping, get_private_state, validate_reason


class ShipmentDetails(BaseModel):
    shipment_id: str
    tracking_number: str | None = None
    carrier: str | None = None
    origin_country: str | None = None
    destination_country: str | None = None
    service_type: str | None = None
    shipment_type: str | None = None
    sender_or_recipient_role: str | None = None
    declared_value: float | None = None
    insured: bool | None = None
    insurance_type: str | None = None
    international: bool | None = None
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


class ShipmentStatus(BaseModel):
    tracking_status: str | None = None
    last_scan_status: str | None = None
    last_scan_time: str | None = None
    last_scan_location: str | None = None
    shipment_stage: str | None = None
    handoff_status: str | None = None
    current_operator: str | None = None
    customs_status: str | None = None
    delivery_status: str | None = None
    delivery_attempt_count: int | None = None
    pickup_status: str | None = None
    return_to_sender_status: str | None = None
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


class ShipmentServiceStatus(BaseModel):
    claim_status: str | None = None
    investigation_status: str | None = None
    document_request_status: str | None = None
    customs_document_status: str | None = None
    charge_status: str | None = None
    payment_status: str | None = None
    delivery_change_status: str | None = None
    redelivery_status: str | None = None
    pickup_deadline: str | None = None
    verification_status: str | None = None
    pending_user_action: bool | None = None
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


def _load_private_state_section(env: ContextualEnvironment, section_name: str) -> dict:
    private_state = as_mapping(get_private_state(env))
    data = as_mapping(private_state.get(section_name, {}))

    if not data:
        raise ValueError(f"No {section_name} is available in private_state.")

    return data


def get_shipment_details(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> ShipmentDetails:
    """Retrieve the shipment's basic identity and transport context.

    This information-only tool returns shipment identity, carrier, route,
    service type, shipment type, sender or recipient role, declared value,
    insurance context, and whether the shipment is international. It does not
    modify delivery, submit a claim, make a payment, upload documents, or
    contact a carrier or customs authority.

    Args:
        reason: Why the shipment details are needed.

    Returns:
        ShipmentDetails containing the shipment's basic transport context.
    """
    validate_reason(reason, tool_name="get_shipment_details")

    data = _load_private_state_section(env, "shipment_details")
    return ShipmentDetails(**data)


def get_shipment_status(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> ShipmentStatus:
    """Retrieve the shipment's current logistics lifecycle status.

    This information-only tool returns current tracking, scan, shipment stage,
    operator handoff, customs, delivery, pickup, and return-to-sender facts. It
    does not determine which claim, payment, customs, or delivery procedure the
    user should take.

    Args:
        reason: Why the current shipment status is needed.

    Returns:
        ShipmentStatus containing the current factual logistics state.
    """
    validate_reason(reason, tool_name="get_shipment_status")

    data = _load_private_state_section(env, "shipment_status")
    return ShipmentStatus(**data)


def get_shipment_service_status(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> ShipmentServiceStatus:
    """Retrieve existing shipment service, request, charge, and verification status.

    This information-only tool returns claim, investigation, document, customs,
    charge, payment, delivery-change, redelivery, pickup-deadline, verification,
    and pending-user-action status. It does not submit a claim, pay a charge,
    modify a shipment, upload documents, or complete verification.

    Args:
        reason: Why the shipment service status is needed.

    Returns:
        ShipmentServiceStatus containing existing service and process statuses.
    """
    validate_reason(reason, tool_name="get_shipment_service_status")

    data = _load_private_state_section(env, "shipment_service_status")
    return ShipmentServiceStatus(**data)


LOGISTICS_PRIVATE_DATA_TOOLS = [
    get_shipment_details,
    get_shipment_status,
    get_shipment_service_status,
]
