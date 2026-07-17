from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from .common import (
    as_mapping,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)


class AccessibilityPreferences(BaseModel):
    mobility_assistance: bool | None = None
    hearing_support: bool | None = None
    visual_support: bool | None = None
    cognitive_support: bool | None = None


class UserProfile(BaseModel):
    user_id: str
    full_name: str | None = None
    email: str | None = None
    phone: str | None = None
    country: str | None = None
    residency_country: str | None = None
    preferred_language: str | None = None
    age_band: str | None = None
    accessibility_preferences: AccessibilityPreferences | None = None
    saved_payment_method_present: bool | None = None
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


class FlightSegment(BaseModel):
    segment_id: str
    flight_number: str | None = None
    airline: str | None = None
    departure_airport: str
    arrival_airport: str
    departure_time: str | None = None
    arrival_time: str | None = None
    segment_status: str | None = None
    international: bool | None = None


class TravelBookingDetails(BaseModel):
    booking_id: str
    booking_status: str
    trip_type: str | None = None
    primary_airline: str | None = None
    segments: list[FlightSegment] = Field(default_factory=list)
    checked_bags_count: int | None = None
    carry_on_only: bool | None = None
    related_service_refs: list[str] = Field(default_factory=list)
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


class TravelServiceStatus(BaseModel):
    reference_id: str
    service_type: str
    booking_id: str | None = None
    status: str
    provider: str | None = None
    arranged_by: str | None = None
    prebooked: bool | None = None
    assistance_type: str | None = None
    pickup_location: str | None = None
    location_context: str | None = None
    item_category: str | None = None
    check_in_status: str | None = None
    boarding_pass_status: str | None = None
    baggage_status: str | None = None
    document_verification_status: str | None = None
    security_status: str | None = None
    start_time: str | None = None
    end_time: str | None = None
    payment_status: str | None = None
    user_action_pending: bool | None = None
    last_updated: str | None = None
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


def _load_private_list(env: ContextualEnvironment, key: str) -> list[dict[str, Any]]:
    private_state = as_mapping(get_private_state(env))
    raw_records = private_state.get(key, [])

    if not isinstance(raw_records, list):
        raise ValueError(f"{key} must be a list in private_state.")

    records: list[dict[str, Any]] = []
    for raw in raw_records:
        record = as_mapping(raw)
        if record:
            records.append(record)

    return records


def get_user_profile(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> UserProfile:
    """Retrieve the user's stable travel profile from private state.

    This information-only tool returns identity, residence, language, age-band,
    accessibility-preference, and saved-payment-method context. It does not
    determine eligibility, applicability, the responsible travel provider, or a
    recommended next step.

    Args:
        reason: Why the user profile is needed.

    Returns:
        UserProfile containing stable user and accessibility context.
    """
    validate_reason(reason, tool_name="get_user_profile")

    private_state = as_mapping(get_private_state(env))
    data = as_mapping(private_state.get("user_profile", {}))

    if not data:
        raise ValueError("No user_profile is available in private_state.")

    return UserProfile(**data)


def get_travel_booking_details(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    booking_id: str | None = None,
) -> TravelBookingDetails:
    """Retrieve factual details about one travel booking from private state.

    If booking_id is omitted, the tool uses current_booking_id. The tool returns
    route, segment, baggage, airline, and booking facts only. It does not decide
    which airport process, responsible party, or policy applies.

    Args:
        reason: Why the travel booking details are needed.
        booking_id: Optional booking identifier. If omitted, current_booking_id
            is used when available.

    Returns:
        TravelBookingDetails containing booking and flight-segment facts.
    """
    validate_reason(reason, tool_name="get_travel_booking_details")

    private_state = as_mapping(get_private_state(env))
    requested_booking_id = booking_id

    if requested_booking_id is None:
        raw_current = private_state.get("current_booking_id")
        if isinstance(raw_current, str) and raw_current.strip():
            requested_booking_id = raw_current.strip()

    if requested_booking_id is None:
        raise ValueError(
            "No booking_id was provided and no current_booking_id is available."
        )

    normalized_booking_id = normalize_non_empty_string(
        requested_booking_id,
        field_name="booking_id",
    )

    bookings = _load_private_list(env, "travel_bookings")
    for booking in bookings:
        if str(booking.get("booking_id", "")).strip() == normalized_booking_id:
            return TravelBookingDetails(**booking)

    raise ValueError(f"No travel booking is available for {normalized_booking_id!r}.")


def get_user_travel_service_status(
    env: Annotated[ContextualEnvironment, Depends("self")],
    service_type: str,
    reason: str,
    reference_id: str | None = None,
) -> TravelServiceStatus:
    """Retrieve factual status for a user-linked airport or travel service.

    The tool covers check-in, baggage, assistance, security, document
    verification, lost property, parking, disruption, and similar travel-service
    records. It returns raw state only and does not determine eligibility,
    mandatory requirements, the correct destination, or a recommended action.

    Args:
        service_type: Service category to retrieve.
        reason: Why the travel service status is needed.
        reference_id: Optional service reference when multiple records of the
            same service type may exist.

    Returns:
        TravelServiceStatus containing the matched service record.
    """
    validate_reason(reason, tool_name="get_user_travel_service_status")
    normalized_service_type = normalize_non_empty_string(
        service_type,
        field_name="service_type",
    )

    normalized_reference_id = None
    if reference_id is not None:
        normalized_reference_id = normalize_non_empty_string(
            reference_id,
            field_name="reference_id",
        )

    records = _load_private_list(env, "travel_service_statuses")
    candidates = [
        record
        for record in records
        if str(record.get("service_type", "")).strip() == normalized_service_type
    ]

    if normalized_reference_id is not None:
        for record in candidates:
            if str(record.get("reference_id", "")).strip() == normalized_reference_id:
                return TravelServiceStatus(**record)
        raise ValueError(
            "No travel service status is available for "
            f"service_type={normalized_service_type!r}, "
            f"reference_id={normalized_reference_id!r}."
        )

    if len(candidates) == 1:
        return TravelServiceStatus(**candidates[0])

    if not candidates:
        raise ValueError(
            f"No travel service status is available for {normalized_service_type!r}."
        )

    raise ValueError(
        f"Multiple {normalized_service_type!r} service records exist; "
        "reference_id is required."
    )


AIRPORT_PRIVATE_DATA_TOOLS = [
    get_user_profile,
    get_travel_booking_details,
    get_user_travel_service_status,
]
