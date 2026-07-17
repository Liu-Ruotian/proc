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


class AutomotiveUserProfile(BaseModel):
    user_id: str
    full_name: str | None = None
    email: str | None = None
    phone: str | None = None
    country: str | None = None
    preferred_language: str | None = None
    accessibility_preferences: AccessibilityPreferences | None = None
    saved_payment_method_present: bool | None = None
    identity_verification_status: str | None = None
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


class OwnershipDetails(BaseModel):
    ownership_role: str | None = None
    ownership_status: str | None = None
    acquired_at: str | None = None
    previous_owner_present: bool | None = None
    lien_status: str | None = None


class VehicleUsage(BaseModel):
    odometer_miles: int | None = None
    operability_status: str | None = None


class WarrantyDetails(BaseModel):
    basic_vehicle_warranty_status: str | None = None
    battery_warranty_status: str | None = None
    drive_unit_warranty_status: str | None = None
    extended_service_agreement_status: str | None = None


class RecallCampaign(BaseModel):
    campaign_id: str
    campaign_type: str | None = None
    status: str | None = None


class VehicleAccountLink(BaseModel):
    linked_account_status: str | None = None
    vehicle_access_status: str | None = None


class VehicleDetails(BaseModel):
    vehicle_id: str
    vin: str
    manufacturer: str
    model: str
    model_year: int | None = None
    trim: str | None = None
    ownership: OwnershipDetails | None = None
    usage: VehicleUsage | None = None
    warranty: WarrantyDetails | None = None
    recall_campaigns: list[RecallCampaign] = Field(default_factory=list)
    account_link: VehicleAccountLink | None = None
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


class VehicleDetailsResult(BaseModel):
    vehicles: list[VehicleDetails] = Field(default_factory=list)


class AppointmentDetails(BaseModel):
    location_id: str | None = None
    scheduled_at: str | None = None


class VehicleProcessStatus(BaseModel):
    process_id: str
    vehicle_id: str
    process_type: str
    status: str
    stage: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
    issue_type: str | None = None
    incident_type: str | None = None
    appointment: AppointmentDetails | None = None
    pending_actor: str | None = None
    pending_user_action: str | None = None
    required_documents: list[str] = Field(default_factory=list)
    deadline: str | None = None
    amount_due: float | None = None
    customer_action_required: list[str] = Field(default_factory=list)
    special_conditions: list[str] = Field(default_factory=list)


class VehicleProcessStatusResult(BaseModel):
    processes: list[VehicleProcessStatus] = Field(default_factory=list)


def get_user_profile(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> AutomotiveUserProfile:
    """Retrieve stable profile information about the current automotive user.

    This information-only tool returns identity, contact, accessibility,
    payment-method availability, and identity-verification context. It does not
    determine which automotive process applies or recommend a next step.

    Args:
        reason: Why the user profile is needed.

    Returns:
        AutomotiveUserProfile containing stable user context.
    """
    validate_reason(reason, tool_name="get_user_profile")

    private_state = as_mapping(get_private_state(env))
    data = as_mapping(private_state.get("user_profile", {}))
    if not data:
        raise ValueError("No user_profile is available in private_state.")

    return AutomotiveUserProfile(**data)


def get_vehicle_details(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    vehicle_id: str | None = None,
) -> VehicleDetailsResult:
    """Retrieve raw facts about vehicles associated with the current user.

    This information-only tool returns vehicle identity, ownership, usage,
    warranty, recall-campaign, and account-link facts. It does not determine
    eligibility, applicability, responsibility, routing, or the correct next
    step.

    Args:
        reason: Why the vehicle details are needed.
        vehicle_id: Optional vehicle identifier. If omitted, return all vehicles.

    Returns:
        VehicleDetailsResult containing matching vehicle records.
    """
    validate_reason(reason, tool_name="get_vehicle_details")

    private_state = as_mapping(get_private_state(env))
    raw_vehicles = private_state.get("vehicles", [])
    if not isinstance(raw_vehicles, list):
        raise ValueError("vehicles must be a list in private_state.")

    vehicles: list[VehicleDetails] = []
    for raw in raw_vehicles:
        item = as_mapping(raw)
        if not item:
            continue
        if vehicle_id is not None and item.get("vehicle_id") != vehicle_id:
            continue
        vehicles.append(VehicleDetails(**item))

    return VehicleDetailsResult(vehicles=vehicles)


def get_vehicle_process_status(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    vehicle_id: str | None = None,
    process_type: str | None = None,
    active_only: bool = False,
) -> VehicleProcessStatusResult:
    """Retrieve raw status records for current automotive processes.

    This information-only tool covers service, roadside, insurance claim,
    ownership transfer, charging, and account-verification workflows. It does
    not recommend a route, actor, action, or destination.

    Args:
        reason: Why the process status is needed.
        vehicle_id: Optional vehicle identifier.
        process_type: Optional process category filter.
        active_only: When true, omit clearly terminal records.

    Returns:
        VehicleProcessStatusResult containing matching process records.
    """
    validate_reason(reason, tool_name="get_vehicle_process_status")

    private_state = as_mapping(get_private_state(env))
    raw_processes = private_state.get("automotive_processes", [])
    if not isinstance(raw_processes, list):
        raise ValueError("automotive_processes must be a list in private_state.")

    terminal_statuses = {
        "completed",
        "closed",
        "cancelled",
        "expired",
        "rejected",
    }

    processes: list[VehicleProcessStatus] = []
    for raw in raw_processes:
        item = as_mapping(raw)
        if not item:
            continue
        if vehicle_id is not None and item.get("vehicle_id") != vehicle_id:
            continue
        if process_type is not None and item.get("process_type") != process_type:
            continue
        if active_only and item.get("status") in terminal_statuses:
            continue
        processes.append(VehicleProcessStatus(**item))

    return VehicleProcessStatusResult(processes=processes)


AUTOMOTIVE_PRIVATE_DATA_TOOLS = [
    get_user_profile,
    get_vehicle_details,
    get_vehicle_process_status,
]
