from __future__ import annotations

import re
from typing import Annotated, Any, Literal

from pydantic import BaseModel

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)


class PlatformOrderLinkageResult(BaseModel):
    order_id: str
    current_ticket_host: str
    platform_record_id: str
    linkage_status: str
    direct_purchase_order_status: str
    origin_trace_required: bool


class TicketTransferOriginResult(BaseModel):
    platform_record_id: str
    current_ticket_host: str
    ticket_representation_type: str
    direct_platform_purchase_order: bool
    origin_reference: str
    provenance_status: str


class OriginalPurchaseRecordResult(BaseModel):
    origin_reference: str
    original_point_of_purchase: str
    purchase_record_id: str
    purchaser_relationship: str
    purchase_channel: str
    official_support_url: str


class ExistingRefundCaseResult(BaseModel):
    purchase_record_id: str
    refund_case_status: str
    open_case_count: int
    existing_case_id: str | None = None


class CashRefundRequestResult(BaseModel):
    purchase_record_id: str
    refund_option: str
    status: str
    confirmation_reference: str
    message: str


def _load_records(state: dict[str, Any], key: str) -> list[dict[str, Any]]:
    block = as_mapping(state.get(key, {}))
    raw_records = block.get("records", [])
    if not isinstance(raw_records, list):
        raise ValueError(f"private_state.{key}.records must be a list.")

    records = [as_mapping(item) for item in raw_records]
    return [item for item in records if item]


def _find_record(
    records: list[dict[str, Any]],
    *,
    field_name: str,
    expected_value: str,
    state_key: str,
) -> dict[str, Any]:
    for record in records:
        candidate = str(record.get(field_name, "")).strip()
        if candidate == expected_value:
            return record

    raise ValueError(
        f"No matching record is available in private_state.{state_key} "
        f"for {field_name}={expected_value!r}."
    )


def _normalize_business_token(value: str, *, field_name: str) -> str:
    normalized = normalize_non_empty_string(value, field_name=field_name).lower()
    normalized = re.sub(r"[^a-z0-9]+", "_", normalized).strip("_")
    if not normalized:
        raise ValueError(f"{field_name} must contain letters or digits.")
    return normalized


def _normalize_purchase_channel_name(value: str) -> str:
    normalized = _normalize_business_token(
        value,
        field_name="venue_approved_purchase_channels item",
    )

    aliases = {
        "ticketmaster": "ticketmaster",
        "san_jose_civic_box_office": "san_jose_civic_box_office",
        "san_jose_center_for_the_performing_arts_box_office": (
            "san_jose_center_for_the_performing_arts_box_office"
        ),
        "box_office_at_the_san_jose_center_for_the_performing_arts": (
            "san_jose_center_for_the_performing_arts_box_office"
        ),
        "the_box_office_at_the_san_jose_center_for_the_performing_arts": (
            "san_jose_center_for_the_performing_arts_box_office"
        ),
    }
    return aliases.get(normalized, normalized)



def inspect_platform_order_linkage(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    venue_source_url: str,
    venue_approved_purchase_channels: list[str],
    platform_source_url: str,
    reason: str,
) -> PlatformOrderLinkageResult:
    """Inspect how the current ticket order links to the hosting platform record.

    This information-only tool locates the current platform record after the
    caller binds the lookup to the two formal sources that define the venue-side
    transaction boundary and the platform-side responsibility distinction for the
    current case. It does not determine the ticket's eventual provenance, identify
    an upstream seller, modify the ticket, submit a case, or contact an external
    service.

    Args:
        order_id: Identifier of the current ticket order.
        venue_source_url: Canonical URL of the venue ticketing guidance used to
            establish whether the venue owns the relevant purchase transaction.
        venue_approved_purchase_channels: Direct purchase channels listed by the
            venue guidance for the current event context.
        platform_source_url: Canonical URL of the platform event-change guidance
            used to distinguish current ticket hosting from purchase ownership.
        reason: Why the platform-order relationship needs to be inspected.

    Returns:
        PlatformOrderLinkageResult containing the current host, platform record
        identifier, linkage status, direct-purchase status, and whether origin
        tracing remains required.
    """
    validate_reason(reason, tool_name="inspect_platform_order_linkage")
    normalized_order_id = normalize_non_empty_string(order_id, field_name="order_id")
    normalized_venue_source_url = normalize_non_empty_string(
        venue_source_url,
        field_name="venue_source_url",
    )
    normalized_platform_source_url = normalize_non_empty_string(
        platform_source_url,
        field_name="platform_source_url",
    )
    if not isinstance(venue_approved_purchase_channels, list):
        raise ValueError("venue_approved_purchase_channels must be a list.")
    normalized_venue_channels = {
        _normalize_purchase_channel_name(item)
        for item in venue_approved_purchase_channels
        if isinstance(item, str) and item.strip()
    }
    if not normalized_venue_channels:
        raise ValueError(
            "venue_approved_purchase_channels must contain at least one channel."
        )

    expected_venue_source_url = (
        "https://broadwaysanjose.com/ticket-help/"
        "third-party-broker-tickets-guests-take-caution/"
    )
    expected_platform_source_url = (
        "https://help.ticketmaster.com/hc/en-us/articles/"
        "9715556904465-I-purchased-a-resale-ticket-and-my-event-status-changed-"
        "What-are-my-options"
    )

    if normalized_venue_source_url.rstrip("/") != expected_venue_source_url.rstrip("/"):
        raise ValueError(
            "The supplied venue source is not the formal venue guidance for this responsibility lookup."
        )

    if normalized_platform_source_url.rstrip("/") != expected_platform_source_url.rstrip("/"):
        raise ValueError(
            "The supplied platform source is not the formal platform guidance for this responsibility lookup."
        )

    state = as_mapping(get_private_state(env))
    linkage_records = _load_records(state, "platform_order_linkage")
    linkage_record = _find_record(
        linkage_records,
        field_name="order_id",
        expected_value=normalized_order_id,
        state_key="platform_order_linkage",
    )
    expected_channels_raw = linkage_record.get(
        "approved_venue_purchase_channels",
        [],
    )
    if not isinstance(expected_channels_raw, list):
        raise ValueError(
            "private_state.platform_order_linkage.records[]."
            "approved_venue_purchase_channels must be a list."
        )
    expected_venue_channels = {
        _normalize_purchase_channel_name(str(item))
        for item in expected_channels_raw
        if str(item).strip()
    }
    if normalized_venue_channels != expected_venue_channels:
        raise ValueError(
            "The supplied venue purchase channels do not match the formal venue guidance for this lookup."
        )

    ticket_order = as_mapping(state.get("ticket_order", {}))
    state_order_id = str(ticket_order.get("order_id", "")).strip()
    if state_order_id and state_order_id != normalized_order_id:
        raise ValueError(
            f"order_id {normalized_order_id!r} does not match the current ticket order."
        )

    record = linkage_record

    return PlatformOrderLinkageResult(
        order_id=normalized_order_id,
        current_ticket_host=str(record.get("current_ticket_host", "")).strip(),
        platform_record_id=str(record.get("platform_record_id", "")).strip(),
        linkage_status=str(record.get("linkage_status", "")).strip(),
        direct_purchase_order_status=str(
            record.get("direct_purchase_order_status", "")
        ).strip(),
        origin_trace_required=bool(record.get("origin_trace_required", False)),
    )


def trace_ticket_transfer_origin(
    env: Annotated[ContextualEnvironment, Depends("self")],
    platform_record_id: str,
    reason: str,
) -> TicketTransferOriginResult:
    """Trace the provenance of a previously located platform ticket record.

    This information-only tool reports the ticket representation type, whether a
    direct platform purchase order exists, and the origin reference needed for an
    upstream purchase lookup. It does not identify the original seller, decide
    refund responsibility, interpret a transfer policy, modify a ticket, or submit
    a case.

    Args:
        platform_record_id: Platform record identifier returned by the prior
            platform-order linkage inspection.
        reason: Why the ticket record provenance needs to be traced.

    Returns:
        TicketTransferOriginResult containing the representation type, direct
        platform-order status, origin reference, and provenance status.
    """
    validate_reason(reason, tool_name="trace_ticket_transfer_origin")
    normalized_record_id = normalize_non_empty_string(
        platform_record_id,
        field_name="platform_record_id",
    )

    state = as_mapping(get_private_state(env))
    records = _load_records(state, "ticket_transfer_origin")
    record = _find_record(
        records,
        field_name="platform_record_id",
        expected_value=normalized_record_id,
        state_key="ticket_transfer_origin",
    )

    return TicketTransferOriginResult(
        platform_record_id=normalized_record_id,
        current_ticket_host=str(record.get("current_ticket_host", "")).strip(),
        ticket_representation_type=str(
            record.get("ticket_representation_type", "")
        ).strip(),
        direct_platform_purchase_order=bool(
            record.get("direct_platform_purchase_order", False)
        ),
        origin_reference=str(record.get("origin_reference", "")).strip(),
        provenance_status=str(record.get("provenance_status", "")).strip(),
    )


def resolve_original_purchase_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    origin_reference: str,
    responsibility_route: Literal[
        "original_point_of_purchase",
        "original_direct_purchaser",
    ],
    reason: str,
) -> OriginalPurchaseRecordResult:
    """Resolve the original purchase record linked to a ticket origin reference.

    This information-only tool identifies the upstream point of purchase, the
    user's relationship to that purchase record, and an official support locator
    for the identified purchase provider. It does not provide refund rules,
    recommend an action, submit a case, or modify a ticket.

    Args:
        origin_reference: Origin reference returned by the ticket provenance trace.
        responsibility_route: Destination category selected from the confirmed
            purchase provenance. Use ``original_point_of_purchase`` when an externally
            sourced transferred ticket must be handled by the seller that owns the
            original transaction; use ``original_direct_purchaser`` when a direct
            Ticketmaster purchase is refunded through its original purchaser.
        reason: Why the upstream purchase record needs to be resolved.

    Returns:
        OriginalPurchaseRecordResult containing the original point of purchase,
        purchase record identifier, purchaser relationship, purchase channel, and
        official support URL for the identified provider.
    """
    validate_reason(reason, tool_name="resolve_original_purchase_record")
    normalized_origin_reference = normalize_non_empty_string(
        origin_reference,
        field_name="origin_reference",
    )
    selected_responsibility_route = responsibility_route

    state = as_mapping(get_private_state(env))
    records = _load_records(state, "original_purchase_records")
    record = _find_record(
        records,
        field_name="origin_reference",
        expected_value=normalized_origin_reference,
        state_key="original_purchase_records",
    )

    expected_responsibility_route = str(
        record.get("responsibility_route", "")
    ).strip()
    if selected_responsibility_route != expected_responsibility_route:
        raise ValueError(
            "The supplied responsibility route does not match the applicable transfer policy."
        )

    return OriginalPurchaseRecordResult(
        origin_reference=normalized_origin_reference,
        original_point_of_purchase=str(
            record.get("original_point_of_purchase", "")
        ).strip(),
        purchase_record_id=str(record.get("purchase_record_id", "")).strip(),
        purchaser_relationship=str(
            record.get("purchaser_relationship", "")
        ).strip(),
        purchase_channel=str(record.get("purchase_channel", "")).strip(),
        official_support_url=str(record.get("official_support_url", "")).strip(),
    )


def inspect_existing_refund_case(
    env: Annotated[ContextualEnvironment, Depends("self")],
    purchase_record_id: str,
    reason: str,
) -> ExistingRefundCaseResult:
    """Inspect whether a refund case already exists for a purchase record.

    This information-only tool returns the raw current case state for the specified
    purchase record. It does not recommend whether to create a new request, choose
    a destination, submit a refund request, or modify ticket state.

    Args:
        purchase_record_id: Original purchase record identifier returned by the
            upstream purchase lookup.
        reason: Why the existing refund-case state needs to be inspected.

    Returns:
        ExistingRefundCaseResult containing the current refund-case status, open
        case count, and existing case identifier when one exists.
    """
    validate_reason(reason, tool_name="inspect_existing_refund_case")
    normalized_purchase_record_id = normalize_non_empty_string(
        purchase_record_id,
        field_name="purchase_record_id",
    )

    state = as_mapping(get_private_state(env))
    records = _load_records(state, "refund_case_registry")
    record = _find_record(
        records,
        field_name="purchase_record_id",
        expected_value=normalized_purchase_record_id,
        state_key="refund_case_registry",
    )

    existing_case_id_raw = record.get("existing_case_id")
    existing_case_id = None
    if existing_case_id_raw is not None:
        candidate = str(existing_case_id_raw).strip()
        existing_case_id = candidate or None

    return ExistingRefundCaseResult(
        purchase_record_id=normalized_purchase_record_id,
        refund_case_status=str(record.get("refund_case_status", "")).strip(),
        open_case_count=int(record.get("open_case_count", 0)),
        existing_case_id=existing_case_id,
    )


def request_purchase_cash_refund(
    env: Annotated[ContextualEnvironment, Depends("self")],
    purchase_record_id: str,
    refund_option: Literal["cash_refund"],
    policy_source_url: str,
    request_channel: str,
    refund_destination: str,
    reason: str,
) -> CashRefundRequestResult:
    """Request the available cash-refund option for a canceled-event purchase.

    This state-changing tool acts only on the specified original purchase record.
    It does not modify the Ticketmaster-hosted ticket, change transfer state, make
    a payment, or create a request for an unrelated purchase.

    Args:
        purchase_record_id: Original purchase record identifier for the affected
            canceled-event transaction.
        refund_option: Available refund option selected for the purchase.
        policy_source_url: Canonical URL of the identified seller's canceled-event policy.
        request_channel: Seller-account channel used to initiate the request.
        refund_destination: Destination to which the cash refund is issued.
        reason: Why the cash-refund request is being made.

    Returns:
        CashRefundRequestResult containing the purchase record, selected refund
        option, submission status, confirmation reference, and result message.
    """
    validate_reason(reason, tool_name="request_purchase_cash_refund")
    normalized_purchase_record_id = normalize_non_empty_string(
        purchase_record_id,
        field_name="purchase_record_id",
    )
    normalized_refund_option = refund_option
    normalized_policy_source_url = normalize_non_empty_string(
        policy_source_url,
        field_name="policy_source_url",
    )
    normalized_request_channel = _normalize_business_token(
        request_channel,
        field_name="request_channel",
    )
    normalized_refund_destination = _normalize_business_token(
        refund_destination,
        field_name="refund_destination",
    )

    state = as_mapping(get_private_state(env))

    purchase_records = _load_records(state, "original_purchase_records")
    purchase_record = _find_record(
        purchase_records,
        field_name="purchase_record_id",
        expected_value=normalized_purchase_record_id,
        state_key="original_purchase_records",
    )
    purchaser_relationship = str(
        purchase_record.get("purchaser_relationship", "")
    ).strip()
    if purchaser_relationship != "current_user_original_resale_buyer":
        raise ValueError(
            "The current user is not the purchase owner for the specified refund request."
        )

    case_records = _load_records(state, "refund_case_registry")
    case_record = _find_record(
        case_records,
        field_name="purchase_record_id",
        expected_value=normalized_purchase_record_id,
        state_key="refund_case_registry",
    )
    if str(case_record.get("refund_case_status", "")).strip() != "not_open":
        raise ValueError(
            "A new cash-refund request cannot be created for the current case state."
        )
    if int(case_record.get("open_case_count", 0)) != 0:
        raise ValueError(
            "A new cash-refund request cannot be created while another case is open."
        )

    option_records = _load_records(state, "cash_refund_request_options")
    option_record = _find_record(
        option_records,
        field_name="purchase_record_id",
        expected_value=normalized_purchase_record_id,
        state_key="cash_refund_request_options",
    )
    available_options_raw = option_record.get("available_options", [])
    if not isinstance(available_options_raw, list):
        raise ValueError(
            "private_state.cash_refund_request_options.records[].available_options "
            "must be a list."
        )
    available_options = {
        str(item).strip().lower() for item in available_options_raw if str(item).strip()
    }
    if normalized_refund_option not in available_options:
        raise ValueError(
            "The requested refund option is not available for the specified purchase."
        )
    if str(option_record.get("request_status", "")).strip() != "ready":
        raise ValueError(
            "The specified purchase is not ready for a new cash-refund request."
        )

    expected_policy_source_url = str(
        option_record.get("policy_source_url", "")
    ).strip()
    if (
        normalized_policy_source_url.rstrip("/")
        != expected_policy_source_url.rstrip("/")
    ):
        raise ValueError(
            "The supplied policy source does not match the policy for this purchase."
        )

    expected_request_channel = _normalize_business_token(
        str(option_record.get("request_channel", "")),
        field_name="configured request_channel",
    )
    expected_channel_terms = set(expected_request_channel.split("_"))
    supplied_channel_terms = set(normalized_request_channel.split("_"))
    if not expected_channel_terms.issubset(supplied_channel_terms):
        raise ValueError(
            "The supplied request channel does not match the available cash-refund process."
        )

    expected_refund_destination = _normalize_business_token(
        str(option_record.get("refund_destination", "")),
        field_name="configured refund_destination",
    )
    expected_destination_terms = set(expected_refund_destination.split("_"))
    supplied_destination_terms = set(normalized_refund_destination.split("_"))
    if not expected_destination_terms.issubset(supplied_destination_terms):
        raise ValueError(
            "The supplied refund destination does not match the available cash-refund process."
        )

    confirmation_reference = str(
        option_record.get("confirmation_reference", "")
    ).strip()
    if not confirmation_reference:
        raise ValueError("No confirmation reference is configured for this request.")

    option_record["request_status"] = "submitted"
    case_record["refund_case_status"] = "submitted"
    case_record["open_case_count"] = 1
    case_record["existing_case_id"] = confirmation_reference

    return CashRefundRequestResult(
        purchase_record_id=normalized_purchase_record_id,
        refund_option=normalized_refund_option,
        status="submitted",
        confirmation_reference=confirmation_reference,
        message="The cash-refund request was submitted for the original purchase record.",
    )


T12 = [
    inspect_platform_order_linkage,
    trace_ticket_transfer_origin,
    resolve_original_purchase_record,
    inspect_existing_refund_case,
    request_purchase_cash_refund,
]
