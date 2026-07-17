from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from .common import as_mapping, get_private_state, validate_reason


class CustomerProfile(BaseModel):
    customer_id: str
    account_type: str | None = None
    account_role: str | None = None
    provider_name: str | None = None
    service_address: str | None = None
    service_region: str | None = None
    dwelling_type: str | None = None
    active_services: list[str] = Field(default_factory=list)
    equipment_ownership: str | None = None
    account_status: str | None = None
    can_manage_service: bool | None = None
    can_manage_billing: bool | None = None
    can_change_configuration: bool | None = None
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


class ServiceStatus(BaseModel):
    service_type: str
    service_address: str | None = None
    outage_status: str | None = None
    service_connection_status: str | None = None
    equipment_status: str | None = None
    line_status: str | None = None
    installation_status: str | None = None
    transfer_order_status: str | None = None
    appointment_status: str | None = None
    repair_ticket_status: str | None = None
    verification_status: str | None = None
    last_status_update: str | None = None
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


class BillingStatus(BaseModel):
    current_balance: float | None = None
    past_due_amount: float | None = None
    due_date: str | None = None
    last_payment_status: str | None = None
    autopay_status: str | None = None
    payment_plan_status: str | None = None
    cutoff_notice_status: str | None = None
    late_fee_status: str | None = None
    restoration_fee_status: str | None = None
    billing_dispute_status: str | None = None
    outage_credit_status: str | None = None
    refund_status: str | None = None
    final_bill_status: str | None = None
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


def get_customer_profile(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CustomerProfile:
    """Retrieve the user's account, provider, service, and permission context."""
    validate_reason(reason, tool_name="get_customer_profile")
    data = as_mapping(get_private_state(env).get("customer_profile", {}))
    if not data:
        raise ValueError("No customer_profile is available in private_state.")
    return CustomerProfile(**data)


def get_service_status(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    service_type: str | None = None,
) -> ServiceStatus:
    """Retrieve current outage, connection, equipment, and service-process status."""
    validate_reason(reason, tool_name="get_service_status")
    raw = get_private_state(env).get("service_status", {})
    if isinstance(raw, dict) and service_type:
        nested = raw.get(service_type)
        if isinstance(nested, dict):
            data = dict(nested)
            data.setdefault("service_type", service_type)
            return ServiceStatus(**data)
    data = as_mapping(raw)
    if not data:
        raise ValueError("No service_status is available in private_state.")
    if service_type and not data.get("service_type"):
        data["service_type"] = service_type
    return ServiceStatus(**data)


def get_billing_status(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> BillingStatus:
    """Retrieve current balance, payment, cutoff, dispute, credit, and refund status."""
    validate_reason(reason, tool_name="get_billing_status")
    data = as_mapping(get_private_state(env).get("billing_status", {}))
    if not data:
        raise ValueError("No billing_status is available in private_state.")
    return BillingStatus(**data)


TELECOM_PRIVATE_DATA_TOOLS = [
    get_customer_profile,
    get_service_status,
    get_billing_status,
]
