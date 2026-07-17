from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_information_source,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)


class ServiceMoveTrace(BaseModel):
    customer_id: str
    transfer_case_id: str
    target_service_address: str
    order_status: str
    order_control: str
    premises_bound: bool
    independent_installer_can_complete_order: bool


class ActivationReadinessAssessment(BaseModel):
    transfer_case_id: str
    activation_status: str
    equipment_reuse_status: str
    premises_blocker_status: str
    customer_activation_supported: bool
    premises_review_status: str
    premises_review_ref: str


class PremisesResolutionResult(BaseModel):
    premises_review_ref: str
    unit_record_match: str
    network_termination_record: str
    building_access_scope: str
    access_authorization_record: str


class EquipmentHandoffInspection(BaseModel):
    transfer_case_id: str
    hub_model: str
    hub_reuse_status: str
    customer_equipment_present: bool
    handoff_status: str


def _load_source(
    env: ContextualEnvironment,
    source_name: str,
) -> dict[str, Any]:
    data: Any = get_information_source(env, source_name)

    if not data:
        private_state = as_mapping(get_private_state(env))
        data = private_state.get(source_name, {})

    data_map = as_mapping(data)
    if not data_map:
        raise ValueError(
            f"No {source_name} data is available in "
            f"information_sources.{source_name} or private_state.{source_name}."
        )

    return data_map


def _load_records(
    env: ContextualEnvironment,
    source_name: str,
) -> list[dict[str, Any]]:
    source = _load_source(env, source_name)
    raw_records = source.get("records")

    if not isinstance(raw_records, list) or not raw_records:
        raise ValueError(f"{source_name}.records must be a non-empty list.")

    records = [as_mapping(item) for item in raw_records]
    if any(not record for record in records):
        raise ValueError(f"{source_name}.records contains an invalid record.")

    return records


def _find_record(
    records: list[dict[str, Any]],
    field_name: str,
    expected_value: str,
    *,
    source_name: str,
) -> dict[str, Any]:
    normalized_expected = expected_value.strip().casefold()

    for record in records:
        raw_value = record.get(field_name)
        if isinstance(raw_value, str) and raw_value.strip().casefold() == normalized_expected:
            return record

    raise ValueError(
        f"No matching {source_name} record is available for "
        f"{field_name}={expected_value!r}."
    )


def _load_internet_service_snapshot(
    env: ContextualEnvironment,
) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    service_status = as_mapping(state.get("service_status", {}))

    internet_status = as_mapping(service_status.get("internet", {}))
    if not internet_status and service_status.get("service_type") == "internet":
        internet_status = service_status

    if not internet_status:
        raise ValueError(
            "No internet service status is available in private_state.service_status."
        )

    return internet_status


def trace_service_move(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    customer_id: str,
    service_address: str,
) -> ServiceMoveTrace:
    """Trace the active service move associated with a customer and target address.

    This information-only tool identifies the operational owner and binding of
    the current service-move case. It does not activate service, modify an order,
    schedule installation, submit a request, or contact an external engineer.

    Args:
        reason: Why the active service-move record is needed.
        customer_id: Customer identifier returned by the customer profile.
        service_address: Target service address returned by the customer profile.

    Returns:
        ServiceMoveTrace containing the transfer case identifier, target address,
        order status, order-control boundary, premises binding, and whether an
        independent installer can complete the existing network order.
    """
    validate_reason(reason, tool_name="trace_service_move")
    normalized_customer_id = normalize_non_empty_string(
        customer_id,
        field_name="customer_id",
    )
    normalized_address = normalize_non_empty_string(
        service_address,
        field_name="service_address",
    )

    records = _load_records(env, "service_move_control")
    record = _find_record(
        records,
        "customer_id",
        normalized_customer_id,
        source_name="service_move_control",
    )

    record_address = normalize_non_empty_string(
        str(record.get("target_service_address", "")),
        field_name="target_service_address",
    )
    if record_address.casefold() != normalized_address.casefold():
        raise ValueError(
            "The active service-move record does not match the requested service address."
        )

    return ServiceMoveTrace(
        customer_id=normalized_customer_id,
        transfer_case_id=normalize_non_empty_string(
            str(record.get("transfer_case_id", "")),
            field_name="transfer_case_id",
        ),
        target_service_address=record_address,
        order_status=normalize_non_empty_string(
            str(record.get("order_status", "")),
            field_name="order_status",
        ),
        order_control=normalize_non_empty_string(
            str(record.get("order_control", "")),
            field_name="order_control",
        ),
        premises_bound=bool(record.get("premises_bound", False)),
        independent_installer_can_complete_order=bool(
            record.get("independent_installer_can_complete_order", False)
        ),
    )


def assess_activation_readiness(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    transfer_case_id: str,
    observed_transfer_order_status: str,
    observed_installation_status: str,
) -> ActivationReadinessAssessment:
    """Assess the current customer-activation readiness of a service move.

    This information-only tool reconciles the transfer case with the earlier
    internet-service snapshot. It reports the current activation stage and
    exposes the unresolved premises-review reference. It does not return the
    later premises-resolution result, activate service, modify the transfer, or
    book an engineer.

    Args:
        reason: Why the current activation-readiness state is needed.
        transfer_case_id: Transfer case identifier returned by trace_service_move.
        observed_transfer_order_status: Transfer-order status previously returned
            by get_service_status for the internet service.
        observed_installation_status: Installation status previously returned by
            get_service_status for the internet service.

    Returns:
        ActivationReadinessAssessment containing the current activation status,
        equipment-reuse state, blocker status, whether customer activation is
        currently supported, and the outstanding premises-review reference.
    """
    validate_reason(reason, tool_name="assess_activation_readiness")
    normalized_case_id = normalize_non_empty_string(
        transfer_case_id,
        field_name="transfer_case_id",
    )
    normalized_observed_transfer_status = normalize_non_empty_string(
        observed_transfer_order_status,
        field_name="observed_transfer_order_status",
    )
    normalized_observed_installation_status = normalize_non_empty_string(
        observed_installation_status,
        field_name="observed_installation_status",
    )

    service_snapshot = _load_internet_service_snapshot(env)
    current_transfer_status = normalize_non_empty_string(
        str(service_snapshot.get("transfer_order_status", "")),
        field_name="transfer_order_status",
    )
    current_installation_status = normalize_non_empty_string(
        str(service_snapshot.get("installation_status", "")),
        field_name="installation_status",
    )

    if (
        normalized_observed_transfer_status.casefold()
        != current_transfer_status.casefold()
    ):
        raise ValueError(
            "The observed transfer-order status does not match the current "
            "internet service snapshot."
        )

    if (
        normalized_observed_installation_status.casefold()
        != current_installation_status.casefold()
    ):
        raise ValueError(
            "The observed installation status does not match the current "
            "internet service snapshot."
        )

    records = _load_records(env, "activation_readiness")
    record = _find_record(
        records,
        "transfer_case_id",
        normalized_case_id,
        source_name="activation_readiness",
    )

    return ActivationReadinessAssessment(
        transfer_case_id=normalized_case_id,
        activation_status=normalize_non_empty_string(
            str(record.get("activation_status", "")),
            field_name="activation_status",
        ),
        equipment_reuse_status=normalize_non_empty_string(
            str(record.get("equipment_reuse_status", "")),
            field_name="equipment_reuse_status",
        ),
        premises_blocker_status=normalize_non_empty_string(
            str(record.get("premises_blocker_status", "")),
            field_name="premises_blocker_status",
        ),
        customer_activation_supported=bool(
            record.get("customer_activation_supported", False)
        ),
        premises_review_status=normalize_non_empty_string(
            str(record.get("premises_review_status", "")),
            field_name="premises_review_status",
        ),
        premises_review_ref=normalize_non_empty_string(
            str(record.get("premises_review_ref", "")),
            field_name="premises_review_ref",
        ),
    )

def reconcile_premises_resolution(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    premises_review_ref: str,
) -> PremisesResolutionResult:
    """Reconcile the latest premises-resolution record for an activation review.

    This information-only tool returns raw premises-record and access
    observations associated with one review. It does not interpret those
    observations as a final installation route, modify the service order,
    obtain access authorization, or schedule engineering work.

    Args:
        reason: Why the latest premises-resolution state is needed.
        premises_review_ref: Review reference returned by assess_activation_readiness.

    Returns:
        PremisesResolutionResult containing the unit-record match observation,
        network-termination record observation, building-access scope, and
        access-authorization record observation.
    """
    validate_reason(reason, tool_name="reconcile_premises_resolution")
    normalized_review_ref = normalize_non_empty_string(
        premises_review_ref,
        field_name="premises_review_ref",
    )

    records = _load_records(env, "premises_resolution")
    record = _find_record(
        records,
        "premises_review_ref",
        normalized_review_ref,
        source_name="premises_resolution",
    )

    return PremisesResolutionResult(
        premises_review_ref=normalized_review_ref,
        unit_record_match=normalize_non_empty_string(
            str(record.get("unit_record_match", "")),
            field_name="unit_record_match",
        ),
        network_termination_record=normalize_non_empty_string(
            str(record.get("network_termination_record", "")),
            field_name="network_termination_record",
        ),
        building_access_scope=normalize_non_empty_string(
            str(record.get("building_access_scope", "")),
            field_name="building_access_scope",
        ),
        access_authorization_record=normalize_non_empty_string(
            str(record.get("access_authorization_record", "")),
            field_name="access_authorization_record",
        ),
    )


def inspect_equipment_handoff(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    transfer_case_id: str,
) -> EquipmentHandoffInspection:
    """Inspect the customer-equipment handoff associated with a service move.

    This information-only tool reports local hub possession and reuse details.
    It does not assess line readiness, reveal the later premises review, activate
    service, modify an order, or schedule installation.

    Args:
        reason: Why the equipment handoff record is needed.
        transfer_case_id: Transfer case identifier returned by trace_service_move.

    Returns:
        EquipmentHandoffInspection containing the hub model, reuse status,
        whether the customer has the equipment, and the current handoff state.
    """
    validate_reason(reason, tool_name="inspect_equipment_handoff")
    normalized_case_id = normalize_non_empty_string(
        transfer_case_id,
        field_name="transfer_case_id",
    )

    records = _load_records(env, "equipment_handoff")
    record = _find_record(
        records,
        "transfer_case_id",
        normalized_case_id,
        source_name="equipment_handoff",
    )

    return EquipmentHandoffInspection(
        transfer_case_id=normalized_case_id,
        hub_model=normalize_non_empty_string(
            str(record.get("hub_model", "")),
            field_name="hub_model",
        ),
        hub_reuse_status=normalize_non_empty_string(
            str(record.get("hub_reuse_status", "")),
            field_name="hub_reuse_status",
        ),
        customer_equipment_present=bool(
            record.get("customer_equipment_present", False)
        ),
        handoff_status=normalize_non_empty_string(
            str(record.get("handoff_status", "")),
            field_name="handoff_status",
        ),
    )


T06 = [
    trace_service_move,
    assess_activation_readiness,
    reconcile_premises_resolution,
    inspect_equipment_handoff,
]
