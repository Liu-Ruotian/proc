from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from .common import as_mapping, get_private_state, normalize_non_empty_string, validate_reason


class UserProfile(BaseModel):
    user_id: str
    full_name: str | None = None
    email: str | None = None
    phone: str | None = None
    country: str | None = None
    preferred_language: str | None = None
    saved_payment_method_present: bool | None = None
    identity_verification_status: str | None = None
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


class SellerDetails(BaseModel):
    seller_id: str | None = None
    seller_name: str | None = None
    seller_type: str | None = None


class FulfillmentDetails(BaseModel):
    fulfilled_by: str | None = None
    shipping_method: str | None = None


class OrderItem(BaseModel):
    item_id: str
    product_name: str | None = None
    brand: str | None = None
    category: str | None = None
    quantity: int = 1
    price: float | None = None
    personalized: bool | None = None
    digital_item: bool | None = None


class PaymentSummary(BaseModel):
    payment_method_type: str | None = None
    amount: float | None = None
    currency: str | None = None


class OrderDetails(BaseModel):
    order_id: str
    platform: str | None = None
    purchase_channel: str | None = None
    order_created_at: str | None = None
    order_status: str | None = None
    seller: SellerDetails | None = None
    fulfillment: FulfillmentDetails | None = None
    items: list[OrderItem] = Field(default_factory=list)
    payment: PaymentSummary | None = None
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


class DeliveryStatus(BaseModel):
    tracking_status: str | None = None
    carrier: str | None = None
    shipped_at: str | None = None
    delivered_at: str | None = None
    latest_scan_at: str | None = None


class ReturnProcessStatus(BaseModel):
    request_status: str | None = None
    requested_at: str | None = None
    label_status: str | None = None
    return_shipped_at: str | None = None
    merchant_received_at: str | None = None


class RefundProcessStatus(BaseModel):
    refund_status: str | None = None
    refund_initiated_at: str | None = None
    refund_amount: float | None = None
    settlement_status: str | None = None
    settled_at: str | None = None


class SellerSupportStatus(BaseModel):
    contacted_at: str | None = None
    seller_replied_at: str | None = None
    request_status: str | None = None


class PlatformCaseStatus(BaseModel):
    case_status: str | None = None
    case_opened_at: str | None = None
    case_closed_at: str | None = None


class WarrantyProcessStatus(BaseModel):
    claim_status: str | None = None
    claim_created_at: str | None = None


class PaymentDisputeStatus(BaseModel):
    dispute_status: str | None = None
    dispute_created_at: str | None = None


class OrderServiceStatus(BaseModel):
    order_id: str
    delivery: DeliveryStatus | None = None
    return_process: ReturnProcessStatus | None = None
    refund_process: RefundProcessStatus | None = None
    seller_support: SellerSupportStatus | None = None
    platform_case: PlatformCaseStatus | None = None
    warranty_process: WarrantyProcessStatus | None = None
    payment_dispute: PaymentDisputeStatus | None = None
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


def _load_list(state: dict, key: str) -> list[dict]:
    value = state.get(key, [])
    if not isinstance(value, list):
        raise ValueError(f"{key} must be a list in private_state.")
    return [as_mapping(item) for item in value if as_mapping(item)]


def _find_by_id(records: list[dict], key: str, value: str) -> dict | None:
    for record in records:
        if str(record.get(key, "")).strip() == value:
            return record
    return None


def get_user_profile(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> UserProfile:
    """Retrieve the user's stable ecommerce profile from private state.

    This information-only tool returns identity, contact, country, language,
    saved-payment-method presence, and identity-verification status. It does not
    determine the applicable after-sales path or perform any external action.

    Args:
        reason: Why the user profile is needed.

    Returns:
        UserProfile containing stable user and account-context facts.
    """
    validate_reason(reason, tool_name="get_user_profile")

    state = as_mapping(get_private_state(env))
    data = as_mapping(state.get("user_profile", {}))
    if not data:
        raise ValueError("No user_profile is available in private_state.")

    return UserProfile(**data)


def get_order_details(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    reason: str,
) -> OrderDetails:
    """Retrieve factual details about one ecommerce order.

    This information-only tool returns order, seller, fulfillment, item, and
    payment-summary facts. It does not determine eligibility, responsibility,
    the correct route, or a recommended next step.

    Args:
        order_id: Identifier of the order to retrieve.
        reason: Why the order details are needed.

    Returns:
        OrderDetails containing factual order and transaction context.
    """
    validate_reason(reason, tool_name="get_order_details")
    normalized_order_id = normalize_non_empty_string(order_id, field_name="order_id")

    state = as_mapping(get_private_state(env))
    records = _load_list(state, "orders")
    record = _find_by_id(records, "order_id", normalized_order_id)

    if record is None:
        raise ValueError(f"Order not found: {normalized_order_id}")

    return OrderDetails(**record)


def get_order_service_status(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    reason: str,
) -> OrderServiceStatus:
    """Retrieve raw operational statuses related to one ecommerce order.

    This information-only tool returns delivery, return, refund, seller support,
    platform case, warranty, and payment-dispute state when available. It does
    not decide which rule applies or recommend a next step.

    Args:
        order_id: Identifier of the order whose service status is needed.
        reason: Why the order service status is needed.

    Returns:
        OrderServiceStatus containing raw process state and timestamps.
    """
    validate_reason(reason, tool_name="get_order_service_status")
    normalized_order_id = normalize_non_empty_string(order_id, field_name="order_id")

    state = as_mapping(get_private_state(env))
    records = _load_list(state, "order_service_statuses")
    record = _find_by_id(records, "order_id", normalized_order_id)

    if record is None:
        return OrderServiceStatus(order_id=normalized_order_id)

    return OrderServiceStatus(**record)


ECOMMERCE_PRIVATE_DATA_TOOLS = [
    get_user_profile,
    get_order_details,
    get_order_service_status,
]
