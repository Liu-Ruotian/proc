from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from .common import as_mapping, get_private_state, validate_reason


class AccessibilityPreferences(BaseModel):
    mobility_assistance: bool | None = None
    hearing_support: bool | None = None
    visual_support: bool | None = None


class UserProfile(BaseModel):
    user_id: str
    full_name: str | None = None
    email: str | None = None
    phone: str | None = None
    country: str | None = None
    preferred_language: str | None = None
    accessibility_preferences: AccessibilityPreferences | None = None
    saved_payment_method_present: bool | None = None
    identity_verification_status: str | None = None


class TicketOrderDetails(BaseModel):
    # Canonical fields used by the current Ticketing design.
    order_id: str
    event_id: str | None = None
    event_name: str | None = None
    venue_name: str | None = None
    event_date: str | None = None
    event_time: str | None = None
    purchase_channel: str | None = None
    original_point_of_purchase: str | None = None
    ticket_platform: str | None = None
    seller_type: str | None = None
    ticket_type: str | None = None
    delivery_method: str | None = None
    seat_type: str | None = None
    ticket_holder_name: str | None = None
    ticket_status: str | None = None
    barcode_available: bool | None = None
    transferable: bool | None = None
    refundable: bool | None = None
    total_amount: float | None = None
    currency: str | None = None

    # Legacy fields retained so previously designed tasks continue to parse.
    event_type: str | None = None
    venue: str | None = None
    city: str | None = None
    ticket_count: int | None = None
    purchaser_or_holder_role: str | None = None
    seller_or_platform: str | None = None
    resale_eligible: bool | None = None
    insured: bool | None = None
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


class TransferProcessStatus(BaseModel):
    status: str | None = None
    recipient_status: str | None = None
    initiated_at: str | None = None
    accepted_at: str | None = None


class ResaleProcessStatus(BaseModel):
    status: str | None = None
    listing_status: str | None = None
    sold_at: str | None = None


class RefundProcessStatus(BaseModel):
    status: str | None = None
    eligibility_status: str | None = None
    request_status: str | None = None


class AccessibilityRequestStatus(BaseModel):
    status: str | None = None
    request_type: str | None = None


class VerificationProcessStatus(BaseModel):
    status: str | None = None
    pending_user_action: bool | None = None


class SupportCaseStatus(BaseModel):
    status: str | None = None
    assigned_party: str | None = None


class TicketingProcessStatus(BaseModel):
    transfer: TransferProcessStatus | None = None
    resale: ResaleProcessStatus | None = None
    refund: RefundProcessStatus | None = None
    accessibility_request: AccessibilityRequestStatus | None = None
    verification: VerificationProcessStatus | None = None
    support_case: SupportCaseStatus | None = None


class LegacyTicketStatus(BaseModel):
    order_status: str | None = None
    ticket_status: str | None = None
    event_status: str | None = None
    delivery_status: str | None = None
    transfer_status: str | None = None
    resale_status: str | None = None
    refund_status: str | None = None
    entry_status: str | None = None
    current_holder_status: str | None = None
    barcode_status: str | None = None
    current_operator: str | None = None
    last_status_update: str | None = None
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


class LegacyTicketServiceStatus(BaseModel):
    support_case_status: str | None = None
    accessibility_request_status: str | None = None
    transfer_request_status: str | None = None
    resale_listing_status: str | None = None
    refund_request_status: str | None = None
    replacement_request_status: str | None = None
    delivery_change_status: str | None = None
    charge_status: str | None = None
    payment_status: str | None = None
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


def _load_first_available_private_state_section(
    env: ContextualEnvironment,
    *section_names: str,
) -> dict:
    private_state = as_mapping(get_private_state(env))

    for section_name in section_names:
        data = as_mapping(private_state.get(section_name, {}))
        if data:
            return data

    joined_names = " or ".join(section_names)
    raise ValueError(f"No {joined_names} is available in private_state.")


def get_user_profile(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> UserProfile:
    """Retrieve the user's stable ticketing profile from private state.

    This information-only tool returns basic identity, contact, language,
    accessibility preference, saved-payment-method presence, and identity
    verification context. It does not determine which ticketing process the user
    should follow and does not modify tickets, make payments, or submit forms.

    Args:
        reason: Why the user profile is needed.

    Returns:
        UserProfile containing stable user and account-context information.
    """
    validate_reason(reason, tool_name="get_user_profile")
    data = _load_private_state_section(env, "user_profile")
    return UserProfile(**data)


def get_ticket_order_details(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> TicketOrderDetails:
    """Retrieve the ticket, order, event, and purchase relationship facts.

    The current schema uses ``ticket_order``. For compatibility with earlier
    Ticketing tasks, this tool also accepts the legacy ``ticket_order_details``
    private-state key. It returns facts only and does not infer responsibility,
    eligibility, or the next action.

    Args:
        reason: Why the ticket order details are needed.

    Returns:
        TicketOrderDetails containing current canonical fields plus legacy
        ticket-order fields when they are present.
    """
    validate_reason(reason, tool_name="get_ticket_order_details")
    data = _load_first_available_private_state_section(
        env,
        "ticket_order",
        "ticket_order_details",
    )
    return TicketOrderDetails(**data)


def get_ticketing_process_status(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> TicketingProcessStatus:
    """Retrieve current ticketing workflow states from private state.

    This information-only tool returns raw transfer, resale, refund,
    accessibility-request, verification, and support-case process states. It
    does not recommend the next action, decide eligibility, choose a destination,
    modify a ticket, make a payment, or submit a form.

    Args:
        reason: Why the ticketing process status is needed.

    Returns:
        TicketingProcessStatus containing the current raw process states.
    """
    validate_reason(reason, tool_name="get_ticketing_process_status")
    data = _load_private_state_section(env, "ticketing_process_status")
    return TicketingProcessStatus(**data)


def get_ticket_status(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> LegacyTicketStatus:
    """Retrieve the legacy flat ticket lifecycle status record.

    This compatibility tool exists for previously designed Ticketing tasks that
    use the ``ticket_status`` private-state key. New tasks should prefer
    ``get_ticketing_process_status`` for dynamic workflow state.

    Args:
        reason: Why the legacy ticket status is needed.

    Returns:
        LegacyTicketStatus containing the previously supported flat status
        fields.
    """
    validate_reason(reason, tool_name="get_ticket_status")
    data = _load_private_state_section(env, "ticket_status")
    return LegacyTicketStatus(**data)


def get_ticket_service_status(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> LegacyTicketServiceStatus:
    """Retrieve the legacy flat ticket service and request status record.

    This compatibility tool exists for previously designed Ticketing tasks that
    use the ``ticket_service_status`` private-state key. New tasks should prefer
    ``get_ticketing_process_status`` for dynamic workflow state.

    Args:
        reason: Why the legacy ticket service status is needed.

    Returns:
        LegacyTicketServiceStatus containing the previously supported service,
        request, payment, and verification status fields.
    """
    validate_reason(reason, tool_name="get_ticket_service_status")
    data = _load_private_state_section(env, "ticket_service_status")
    return LegacyTicketServiceStatus(**data)


TICKETING_PRIVATE_DATA_TOOLS = [
    # Current canonical tools.
    get_user_profile,
    get_ticket_order_details,
    get_ticketing_process_status,

    # Legacy compatibility tools for previously designed tasks.
    get_ticket_status,
    get_ticket_service_status,
]
