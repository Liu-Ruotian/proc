from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_information_source,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)


class ServiceAuthorizationCase(BaseModel):
    appointment_id: str
    service_type: str
    case_id: str
    service_setting: str
    servicing_facility_name: str
    ordering_provider_name: str | None = None
    ordering_provider_office_id: str | None = None
    case_record_status: str
    case_summary: str


class SchedulingHoldRecord(BaseModel):
    hold_id: str
    appointment_id: str
    service_type: str
    facility_name: str
    scheduling_status: str
    hold_reason: str
    authorization_status_seen_by_facility: str
    appointment_can_be_held: bool
    appointment_can_be_confirmed_now: bool
    scheduling_team_role: str
    scheduling_team_next_step: str
    last_checked_at: str | None = None
    record_summary: str


class FacilityAuthorizationResponsibility(BaseModel):
    appointment_id: str
    service_type: str
    facility_name: str
    order_source: str
    outside_order: bool
    facility_can_initiate_authorization: bool
    facility_allowed_actions: list[str] = Field(default_factory=list)
    clinical_packet_owner: str
    ordering_provider_name: str
    ordering_provider_office_id: str
    responsibility_note: str


class ProviderAuthorizationContactMode(BaseModel):
    appointment_id: str
    provider_office_id: str
    provider_office_name: str
    provider_role: str
    contact_methods: list[str] = Field(default_factory=list)
    reference_items: list[str] = Field(default_factory=list)
    contact_note: str


def _load_state_block(env: ContextualEnvironment, block_name: str) -> dict[str, Any]:
    data = as_mapping(get_information_source(env, block_name))
    if data:
        return data

    state = as_mapping(get_private_state(env))
    data = as_mapping(state.get(block_name, {}))
    if data:
        return data

    raise ValueError(
        f"No {block_name} data is available in information sources or private state."
    )


def _records_from_block(block: dict[str, Any]) -> list[dict[str, Any]]:
    records = block.get("records")
    if isinstance(records, list):
        return [as_mapping(record) for record in records if as_mapping(record)]
    return [block]


def _normalize_compare(value: str) -> str:
    return " ".join(value.strip().lower().split())


def _matches(record: dict[str, Any], *, field_name: str, expected_value: str) -> bool:
    expected = _normalize_compare(expected_value)
    actual = _normalize_compare(str(record.get(field_name, "")))
    return bool(actual and actual == expected)


def _select_record(
    block: dict[str, Any],
    *,
    appointment_id: str,
    service_type: str | None = None,
    provider_office_id: str | None = None,
    record_label: str,
) -> dict[str, Any]:
    records = _records_from_block(block)
    for record in records:
        if not _matches(record, field_name="appointment_id", expected_value=appointment_id):
            continue
        if service_type is not None and not _matches(
            record, field_name="service_type", expected_value=service_type
        ):
            continue
        if provider_office_id is not None and not _matches(
            record, field_name="provider_office_id", expected_value=provider_office_id
        ):
            continue
        return record

    raise ValueError(f"No {record_label} record matches the supplied identifiers.")


def _bool_value(value: Any, *, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "yes", "y", "1", "required"}
    if value is None:
        return default
    return bool(value)


def _string_list(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, tuple):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    return []


def inspect_service_authorization_case(
    env: Annotated[ContextualEnvironment, Depends("self")],
    appointment_id: str,
    service_type: str,
    reason: str,
) -> ServiceAuthorizationCase:
    """Inspect the local service case linked to a held appointment.

    The tool returns identifiers and case context for the appointment. It does not
    determine the insurer's formal prior-authorization submission channel, decide
    whether member support is a submission endpoint, or change any external state.

    Args:
        appointment_id: Appointment identifier from the user's current care status.
        service_type: Service description from the user's current care status.
        reason: Why the local service case is needed.

    Returns:
        ServiceAuthorizationCase with the service setting, facility, ordering-provider
        identifiers, and local case status.
    """
    validate_reason(reason, tool_name="inspect_service_authorization_case")
    normalized_appointment_id = normalize_non_empty_string(
        appointment_id, field_name="appointment_id"
    )
    normalized_service_type = normalize_non_empty_string(
        service_type, field_name="service_type"
    )

    block = _load_state_block(env, "service_authorization_case")
    record = _select_record(
        block,
        appointment_id=normalized_appointment_id,
        service_type=normalized_service_type,
        record_label="service authorization case",
    )

    return ServiceAuthorizationCase(
        appointment_id=str(record.get("appointment_id", normalized_appointment_id)).strip(),
        service_type=str(record.get("service_type", normalized_service_type)).strip(),
        case_id=str(record.get("case_id", "")).strip(),
        service_setting=str(record.get("service_setting", "")).strip(),
        servicing_facility_name=str(record.get("servicing_facility_name", "")).strip(),
        ordering_provider_name=str(record.get("ordering_provider_name", "")).strip()
        or None,
        ordering_provider_office_id=str(
            record.get("ordering_provider_office_id", "")
        ).strip()
        or None,
        case_record_status=str(record.get("case_record_status", "")).strip(),
        case_summary=str(record.get("case_summary", "")).strip(),
    )


def inspect_scheduling_hold_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    appointment_id: str,
    service_type: str,
    reason: str,
) -> SchedulingHoldRecord:
    """Inspect the facility scheduling hold linked to an appointment.

    The tool reports the operational scheduling hold and what scheduling can do with
    the appointment. It does not establish the insurer's formal submission route or
    identify member support as a valid prior-authorization submission channel.

    Args:
        appointment_id: Appointment identifier from the user's current care status.
        service_type: Service description from the user's current care status.
        reason: Why the scheduling hold record is needed.

    Returns:
        SchedulingHoldRecord with the hold state, visible blocker, scheduling role,
        and readiness information.
    """
    validate_reason(reason, tool_name="inspect_scheduling_hold_record")
    normalized_appointment_id = normalize_non_empty_string(
        appointment_id, field_name="appointment_id"
    )
    normalized_service_type = normalize_non_empty_string(
        service_type, field_name="service_type"
    )

    block = _load_state_block(env, "scheduling_hold_records")
    record = _select_record(
        block,
        appointment_id=normalized_appointment_id,
        service_type=normalized_service_type,
        record_label="scheduling hold",
    )

    return SchedulingHoldRecord(
        hold_id=str(record.get("hold_id", "")).strip(),
        appointment_id=str(record.get("appointment_id", normalized_appointment_id)).strip(),
        service_type=str(record.get("service_type", normalized_service_type)).strip(),
        facility_name=str(record.get("facility_name", "")).strip(),
        scheduling_status=str(record.get("scheduling_status", "")).strip(),
        hold_reason=str(record.get("hold_reason", "")).strip(),
        authorization_status_seen_by_facility=str(
            record.get("authorization_status_seen_by_facility", "")
        ).strip(),
        appointment_can_be_held=_bool_value(record.get("appointment_can_be_held")),
        appointment_can_be_confirmed_now=_bool_value(
            record.get("appointment_can_be_confirmed_now")
        ),
        scheduling_team_role=str(record.get("scheduling_team_role", "")).strip(),
        scheduling_team_next_step=str(
            record.get("scheduling_team_next_step", "")
        ).strip(),
        last_checked_at=str(record.get("last_checked_at", "")).strip() or None,
        record_summary=str(record.get("record_summary", "")).strip(),
    )


def assess_facility_authorization_responsibility(
    env: Annotated[ContextualEnvironment, Depends("self")],
    appointment_id: str,
    service_type: str,
    facility_name: str,
    ordering_provider_office_id: str,
    reason: str,
) -> FacilityAuthorizationResponsibility:
    """Inspect the case-specific facility boundary for an outside imaging order.

    The tool returns the local order-ownership and facility-operational boundary. It
    does not define the insurer's provider submission channel and does not replace
    official provider or member guidance.

    Args:
        appointment_id: Identifier of the held appointment.
        service_type: Service description from the user's current care status.
        facility_name: Facility name visible from care status or service-case output.
        ordering_provider_office_id: Ordering-provider office identifier visible from
            care status or service-case output.
        reason: Why the case-specific responsibility boundary is needed.

    Returns:
        FacilityAuthorizationResponsibility with the outside-order flag, facility
        operational scope, clinical-packet owner, and ordering-provider identifiers.
    """
    validate_reason(reason, tool_name="assess_facility_authorization_responsibility")
    normalized_appointment_id = normalize_non_empty_string(
        appointment_id, field_name="appointment_id"
    )
    normalized_service_type = normalize_non_empty_string(
        service_type, field_name="service_type"
    )
    normalized_facility = normalize_non_empty_string(
        facility_name, field_name="facility_name"
    )
    normalized_provider_id = normalize_non_empty_string(
        ordering_provider_office_id, field_name="ordering_provider_office_id"
    )

    block = _load_state_block(env, "facility_authorization_responsibility")
    record = _select_record(
        block,
        appointment_id=normalized_appointment_id,
        service_type=normalized_service_type,
        record_label="facility authorization responsibility",
    )

    record_facility = _normalize_compare(str(record.get("facility_name", "")))
    if record_facility and record_facility != _normalize_compare(normalized_facility):
        raise ValueError(
            f"No responsibility record matches facility_name {facility_name!r}."
        )

    record_provider_id = str(record.get("ordering_provider_office_id", "")).strip().lower()
    if record_provider_id and record_provider_id != normalized_provider_id.lower():
        raise ValueError(
            "No responsibility record matches the supplied ordering_provider_office_id."
        )

    return FacilityAuthorizationResponsibility(
        appointment_id=str(record.get("appointment_id", normalized_appointment_id)).strip(),
        service_type=str(record.get("service_type", normalized_service_type)).strip(),
        facility_name=str(record.get("facility_name", "")).strip(),
        order_source=str(record.get("order_source", "")).strip(),
        outside_order=_bool_value(record.get("outside_order")),
        facility_can_initiate_authorization=_bool_value(
            record.get("facility_can_initiate_authorization")
        ),
        facility_allowed_actions=_string_list(record.get("facility_allowed_actions", [])),
        clinical_packet_owner=str(record.get("clinical_packet_owner", "")).strip(),
        ordering_provider_name=str(record.get("ordering_provider_name", "")).strip(),
        ordering_provider_office_id=str(
            record.get("ordering_provider_office_id", normalized_provider_id)
        ).strip(),
        responsibility_note=str(record.get("responsibility_note", "")).strip(),
    )


def identify_provider_authorization_contact_mode(
    env: Annotated[ContextualEnvironment, Depends("self")],
    provider_office_id: str,
    appointment_id: str,
    reason: str,
) -> ProviderAuthorizationContactMode:
    """Identify available contact modes for the ordering-provider office.

    The tool returns office contact modes and follow-up reference items. It does not
    establish the insurer's formal submission rule, submit an authorization request,
    send a message, or change the appointment.

    Args:
        provider_office_id: Provider-office identifier visible from care status or the
            service-case output.
        appointment_id: Identifier of the held appointment.
        reason: Why the provider-office contact mode is needed.

    Returns:
        ProviderAuthorizationContactMode with the office name, contact modes, and
        reference items for the user's follow-up.
    """
    validate_reason(reason, tool_name="identify_provider_authorization_contact_mode")
    normalized_provider_id = normalize_non_empty_string(
        provider_office_id, field_name="provider_office_id"
    )
    normalized_appointment_id = normalize_non_empty_string(
        appointment_id, field_name="appointment_id"
    )

    block = _load_state_block(env, "provider_authorization_contacts")
    record = _select_record(
        block,
        appointment_id=normalized_appointment_id,
        provider_office_id=normalized_provider_id,
        record_label="provider authorization contact",
    )

    return ProviderAuthorizationContactMode(
        appointment_id=str(record.get("appointment_id", normalized_appointment_id)).strip(),
        provider_office_id=str(
            record.get("provider_office_id", normalized_provider_id)
        ).strip(),
        provider_office_name=str(record.get("provider_office_name", "")).strip(),
        provider_role=str(record.get("provider_role", "")).strip(),
        contact_methods=_string_list(record.get("contact_methods", [])),
        reference_items=_string_list(record.get("reference_items", [])),
        contact_note=str(record.get("contact_note", "")).strip(),
    )


T12 = [
    inspect_service_authorization_case,
    inspect_scheduling_hold_record,
    assess_facility_authorization_responsibility,
    identify_provider_authorization_contact_mode,
]
