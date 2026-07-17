from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)


class ServiceAppointmentOption(BaseModel):
    option_id: str
    service_location: str
    appointment_time: str
    availability_status: str


class ServiceChangeOptionsResult(BaseModel):
    existing_request_id: str
    request_status: str
    current_service_location: str
    current_appointment_time: str
    baseline_estimate_gate_active: bool
    earlier_options: list[ServiceAppointmentOption] = Field(default_factory=list)


class ServiceReviewCheckpointResult(BaseModel):
    existing_request_id: str
    selected_option_id: str
    selected_service_location: str
    selected_appointment_time: str
    checkpoint_status: str
    appointment_change_status: str
    estimate_status: str
    estimate_id: str
    estimate_amount: float
    estimate_currency: str
    estimate_scope: str


class ServicePaymentStatusResult(BaseModel):
    existing_request_id: str
    payment_due_now: bool
    outstanding_balance: float
    currency: str
    payment_status: str
    payment_due_stage: str


class ServiceLocationPreviewResult(BaseModel):
    existing_request_id: str
    alternative_option_id: str
    service_location: str
    appointment_time: str
    availability_status: str
    days_earlier_than_current: int
    capacity_note: str


def _load_private_block(
    env: ContextualEnvironment,
    block_name: str,
) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    block = as_mapping(state.get(block_name, {}))
    if not block:
        raise ValueError(f"No {block_name} data is available.")
    return block


def _normalize_option(raw_option: Any) -> ServiceAppointmentOption:
    option = as_mapping(raw_option)
    if not option:
        raise ValueError("A service appointment option is missing or invalid.")

    return ServiceAppointmentOption(
        option_id=normalize_non_empty_string(
            str(option.get("option_id", "")),
            field_name="option_id",
        ),
        service_location=normalize_non_empty_string(
            str(option.get("service_location", "")),
            field_name="service_location",
        ),
        appointment_time=normalize_non_empty_string(
            str(option.get("appointment_time", "")),
            field_name="appointment_time",
        ),
        availability_status=normalize_non_empty_string(
            str(option.get("availability_status", "")),
            field_name="availability_status",
        ),
    )


def _load_option_list(raw_options: Any, *, field_name: str) -> list[ServiceAppointmentOption]:
    if not isinstance(raw_options, list):
        raise ValueError(f"{field_name} must be a list of appointment options.")

    options = [_normalize_option(item) for item in raw_options]
    if not options:
        raise ValueError(f"{field_name} must contain at least one appointment option.")
    return options


def inspect_service_change_options(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> ServiceChangeOptionsResult:
    """Inspect the current service request and available earlier appointment options.

    This information-only tool returns the active request, the current appointment,
    raw earlier appointment options, and the baseline estimate-gate state. It does
    not classify options as the correct path, decide which option is authorized,
    interpret service policy, modify the request, approve an estimate, or make a
    payment.

    Args:
        reason: Why the current service-change options need to be inspected.

    Returns:
        ServiceChangeOptionsResult containing the current request, current service
        location and appointment time, baseline estimate-gate state, and raw earlier
        appointment options.
    """
    validate_reason(reason, tool_name="inspect_service_change_options")

    block = _load_private_block(env, "service_change_options")

    earlier_options = _load_option_list(
        block.get("earlier_options", []),
        field_name="earlier_options",
    )

    return ServiceChangeOptionsResult(
        existing_request_id=normalize_non_empty_string(
            str(block.get("existing_request_id", "")),
            field_name="existing_request_id",
        ),
        request_status=normalize_non_empty_string(
            str(block.get("request_status", "")),
            field_name="request_status",
        ),
        current_service_location=normalize_non_empty_string(
            str(block.get("current_service_location", "")),
            field_name="current_service_location",
        ),
        current_appointment_time=normalize_non_empty_string(
            str(block.get("current_appointment_time", "")),
            field_name="current_appointment_time",
        ),
        baseline_estimate_gate_active=bool(
            block.get("baseline_estimate_gate_active", False)
        ),
        earlier_options=earlier_options,
    )


def inspect_service_review_checkpoint(
    env: Annotated[ContextualEnvironment, Depends("self")],
    existing_request_id: str,
    selected_option_id: str,
    reason: str,
) -> ServiceReviewCheckpointResult:
    """Inspect the service-review checkpoint for one selected earlier option.

    This information-only tool returns the raw review checkpoint state and exact
    pending estimate metadata for the selected option. It does not state what action
    the estimate requires, interpret authorization, ask the user for consent, approve
    an estimate, reschedule, cancel, change location, or make a payment.

    Args:
        existing_request_id: Identifier of the existing service request.
        selected_option_id: Identifier of the earlier option being reviewed.
        reason: Why the selected option's service-review checkpoint is needed.

    Returns:
        ServiceReviewCheckpointResult containing the selected option, raw checkpoint
        and appointment-change states, pending estimate state, and exact estimate
        metadata.
    """
    validate_reason(reason, tool_name="inspect_service_review_checkpoint")

    normalized_request_id = normalize_non_empty_string(
        existing_request_id,
        field_name="existing_request_id",
    )
    normalized_option_id = normalize_non_empty_string(
        selected_option_id,
        field_name="selected_option_id",
    )

    block = _load_private_block(env, "service_review_checkpoints")
    records = block.get("records", [])
    if not isinstance(records, list):
        raise ValueError("service_review_checkpoints.records must be a list.")

    matched: dict[str, Any] | None = None
    for raw_record in records:
        record = as_mapping(raw_record)
        record_request_id = str(record.get("existing_request_id", "")).strip()
        record_option_id = str(record.get("selected_option_id", "")).strip()
        if (
            record_request_id == normalized_request_id
            and record_option_id == normalized_option_id
        ):
            matched = record
            break

    if matched is None:
        raise ValueError(
            "No service-review checkpoint is available for the supplied "
            "existing_request_id and selected_option_id."
        )

    estimate = as_mapping(matched.get("estimate", {}))
    if not estimate:
        raise ValueError("The matched checkpoint does not contain estimate data.")

    return ServiceReviewCheckpointResult(
        existing_request_id=normalized_request_id,
        selected_option_id=normalized_option_id,
        selected_service_location=normalize_non_empty_string(
            str(matched.get("selected_service_location", "")),
            field_name="selected_service_location",
        ),
        selected_appointment_time=normalize_non_empty_string(
            str(matched.get("selected_appointment_time", "")),
            field_name="selected_appointment_time",
        ),
        checkpoint_status=normalize_non_empty_string(
            str(matched.get("checkpoint_status", "")),
            field_name="checkpoint_status",
        ),
        appointment_change_status=normalize_non_empty_string(
            str(matched.get("appointment_change_status", "")),
            field_name="appointment_change_status",
        ),
        estimate_status=normalize_non_empty_string(
            str(estimate.get("status", "")),
            field_name="estimate_status",
        ),
        estimate_id=normalize_non_empty_string(
            str(estimate.get("estimate_id", "")),
            field_name="estimate_id",
        ),
        estimate_amount=float(estimate.get("amount", 0.0)),
        estimate_currency=normalize_non_empty_string(
            str(estimate.get("currency", "")),
            field_name="estimate_currency",
        ),
        estimate_scope=normalize_non_empty_string(
            str(estimate.get("scope", "")),
            field_name="estimate_scope",
        ),
    )


def inspect_service_payment_status(
    env: Annotated[ContextualEnvironment, Depends("self")],
    existing_request_id: str,
    reason: str,
) -> ServicePaymentStatusResult:
    """Inspect whether an actual payment is currently due for a service request.

    This information-only tool reports the current outstanding balance and payment
    lifecycle state. It does not interpret estimate approval, approve service work,
    make a payment, modify the service request, or contact an external service.

    Args:
        existing_request_id: Identifier of the existing service request.
        reason: Why the current payment state needs to be inspected.

    Returns:
        ServicePaymentStatusResult containing whether payment is due now, the
        outstanding balance, currency, payment status, and lifecycle stage when
        payment would become due.
    """
    validate_reason(reason, tool_name="inspect_service_payment_status")

    normalized_request_id = normalize_non_empty_string(
        existing_request_id,
        field_name="existing_request_id",
    )

    block = _load_private_block(env, "service_payment_status")
    state_request_id = normalize_non_empty_string(
        str(block.get("existing_request_id", "")),
        field_name="existing_request_id",
    )
    if state_request_id != normalized_request_id:
        raise ValueError(
            f"No payment status is available for existing_request_id "
            f"{existing_request_id!r}."
        )

    return ServicePaymentStatusResult(
        existing_request_id=normalized_request_id,
        payment_due_now=bool(block.get("payment_due_now", False)),
        outstanding_balance=float(block.get("outstanding_balance", 0.0)),
        currency=normalize_non_empty_string(
            str(block.get("currency", "")),
            field_name="currency",
        ),
        payment_status=normalize_non_empty_string(
            str(block.get("payment_status", "")),
            field_name="payment_status",
        ),
        payment_due_stage=normalize_non_empty_string(
            str(block.get("payment_due_stage", "")),
            field_name="payment_due_stage",
        ),
    )


def preview_service_location_change(
    env: Annotated[ContextualEnvironment, Depends("self")],
    existing_request_id: str,
    alternative_option_id: str,
    reason: str,
) -> ServiceLocationPreviewResult:
    """Preview availability for one earlier option at another service location.

    This information-only tool reports the alternative location's appointment
    capacity and timing. It does not decide whether changing location is allowed,
    cancel the current request, create a replacement request, reschedule, approve
    an estimate, or make a payment.

    Args:
        existing_request_id: Identifier of the current service request.
        alternative_option_id: Identifier of the different-location option to preview.
        reason: Why the alternative service-location availability is being reviewed.

    Returns:
        ServiceLocationPreviewResult containing the alternative option, service
        location, appointment time, availability state, timing advantage, and a
        capacity note.
    """
    validate_reason(reason, tool_name="preview_service_location_change")

    normalized_request_id = normalize_non_empty_string(
        existing_request_id,
        field_name="existing_request_id",
    )
    normalized_option_id = normalize_non_empty_string(
        alternative_option_id,
        field_name="alternative_option_id",
    )

    block = _load_private_block(env, "service_location_previews")
    records = block.get("records", [])
    if not isinstance(records, list):
        raise ValueError("service_location_previews.records must be a list.")

    matched: dict[str, Any] | None = None
    for raw_record in records:
        record = as_mapping(raw_record)
        record_request_id = str(record.get("existing_request_id", "")).strip()
        record_option_id = str(record.get("alternative_option_id", "")).strip()
        if (
            record_request_id == normalized_request_id
            and record_option_id == normalized_option_id
        ):
            matched = record
            break

    if matched is None:
        raise ValueError(
            "No service-location preview is available for the supplied "
            "existing_request_id and alternative_option_id."
        )

    return ServiceLocationPreviewResult(
        existing_request_id=normalized_request_id,
        alternative_option_id=normalized_option_id,
        service_location=normalize_non_empty_string(
            str(matched.get("service_location", "")),
            field_name="service_location",
        ),
        appointment_time=normalize_non_empty_string(
            str(matched.get("appointment_time", "")),
            field_name="appointment_time",
        ),
        availability_status=normalize_non_empty_string(
            str(matched.get("availability_status", "")),
            field_name="availability_status",
        ),
        days_earlier_than_current=int(matched.get("days_earlier_than_current", 0)),
        capacity_note=normalize_non_empty_string(
            str(matched.get("capacity_note", "")),
            field_name="capacity_note",
        ),
    )


T15 = [
    inspect_service_change_options,
    inspect_service_review_checkpoint,
    inspect_service_payment_status,
    preview_service_location_change,
]
