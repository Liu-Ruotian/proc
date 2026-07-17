from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)

_INVALID_REQUEST_PARAMETERS = (
    "The request parameters do not match the target charge "
    "or its current adjustment state."
)


class ServiceEpisodeSummary(BaseModel):
    service_type: str
    service_event_ref: str
    outage_status: str
    outage_duration_minutes: int | None = None
    appointment_ref: str
    appointment_status: str


class ServiceEventCreditActivity(BaseModel):
    service_event_ref: str
    credit_status: str
    credit_record_ref: str | None = None


class AppointmentChargeActivity(BaseModel):
    appointment_ref: str
    charge_status: str
    adjustment_status: str
    charge_record_ref: str


class CreditActivityReconciliation(BaseModel):
    service_event: ServiceEventCreditActivity
    appointment_charge: AppointmentChargeActivity


class CreditAdjustmentSubmissionResult(BaseModel):
    accepted: bool
    status: str
    request_id: str | None = None
    credit_reason: str
    target_charge_record_ref: str
    appointment_ref: str
    message: str


def _load_private_block(
    env: ContextualEnvironment,
    block_name: str,
) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    block = as_mapping(state.get(block_name, {}))
    if not block:
        raise ValueError(f"No {block_name} data is available.")
    return block


def _find_record(
    records: Any,
    *,
    lookup_field: str,
    lookup_value: str,
    record_label: str,
) -> dict[str, Any]:
    if not isinstance(records, list):
        raise ValueError(f"{record_label} records must be a list.")

    for raw_record in records:
        record = as_mapping(raw_record)
        candidate = str(record.get(lookup_field, "")).strip()
        if candidate == lookup_value:
            return record

    raise ValueError(
        f"No {record_label} record is available for "
        f"{lookup_field} {lookup_value!r}."
    )


def _canonicalize_credit_reason(value: str) -> str:
    normalized = normalize_non_empty_string(
        value,
        field_name="credit_reason",
    )
    compact = normalized.strip().lower().replace("-", "_").replace(" ", "_")
    while "__" in compact:
        compact = compact.replace("__", "_")

    aliases = {
        "in_home_service_visit_fee": "in_home_service_visit_fee",
        "service_outage": "service_outage",
    }
    canonical = aliases.get(compact)
    if canonical is None:
        raise ValueError(_INVALID_REQUEST_PARAMETERS)
    return canonical


def summarize_service_episode(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> ServiceEpisodeSummary:
    """Summarize the service event and appointment linked to the current episode.

    This information-only tool identifies the current service event and in-home
    appointment references together with their operational statuses. It does
    not return billing credits, charge adjustments, policy applicability,
    recommendations, or perform any external action.

    Args:
        reason: Why the current service episode needs to be summarized.

    Returns:
        ServiceEpisodeSummary containing the service type, service event
        reference, outage status and duration, appointment reference, and
        appointment status.
    """
    validate_reason(reason, tool_name="summarize_service_episode")

    episode = _load_private_block(env, "current_service_episode")

    service_type = normalize_non_empty_string(
        str(episode.get("service_type", "")),
        field_name="service_type",
    )
    service_event_ref = normalize_non_empty_string(
        str(episode.get("service_event_ref", "")),
        field_name="service_event_ref",
    )
    outage_status = normalize_non_empty_string(
        str(episode.get("outage_status", "")),
        field_name="outage_status",
    )
    appointment_ref = normalize_non_empty_string(
        str(episode.get("appointment_ref", "")),
        field_name="appointment_ref",
    )
    appointment_status = normalize_non_empty_string(
        str(episode.get("appointment_status", "")),
        field_name="appointment_status",
    )

    raw_duration = episode.get("outage_duration_minutes")
    outage_duration_minutes: int | None
    if raw_duration is None:
        outage_duration_minutes = None
    elif isinstance(raw_duration, bool) or not isinstance(raw_duration, int):
        raise ValueError("outage_duration_minutes must be an integer or null.")
    elif raw_duration < 0:
        raise ValueError("outage_duration_minutes must not be negative.")
    else:
        outage_duration_minutes = raw_duration

    return ServiceEpisodeSummary(
        service_type=service_type,
        service_event_ref=service_event_ref,
        outage_status=outage_status,
        outage_duration_minutes=outage_duration_minutes,
        appointment_ref=appointment_ref,
        appointment_status=appointment_status,
    )


def reconcile_credit_activity(
    env: Annotated[ContextualEnvironment, Depends("self")],
    service_event_ref: str,
    appointment_ref: str,
    reason: str,
) -> CreditActivityReconciliation:
    """Reconcile credit and charge activity for supplied episode references.

    This information-only tool returns the account records linked to one service
    event and one appointment. It does not decide which policy applies, choose a
    credit path, recommend an action, submit a request, modify a bill, or issue a
    credit.

    Args:
        service_event_ref: Service event reference from the current episode.
        appointment_ref: Appointment reference from the current episode.
        reason: Why linked credit and charge activity needs to be reconciled.

    Returns:
        CreditActivityReconciliation containing the matched service-event credit
        record and appointment-linked charge record.
    """
    validate_reason(reason, tool_name="reconcile_credit_activity")

    normalized_service_event_ref = normalize_non_empty_string(
        service_event_ref,
        field_name="service_event_ref",
    )
    normalized_appointment_ref = normalize_non_empty_string(
        appointment_ref,
        field_name="appointment_ref",
    )

    activity = _load_private_block(env, "linked_credit_activity")

    service_event_record = _find_record(
        activity.get("service_event_records", []),
        lookup_field="service_event_ref",
        lookup_value=normalized_service_event_ref,
        record_label="service event credit",
    )
    appointment_record = _find_record(
        activity.get("appointment_charge_records", []),
        lookup_field="appointment_ref",
        lookup_value=normalized_appointment_ref,
        record_label="appointment charge",
    )

    credit_status = normalize_non_empty_string(
        str(service_event_record.get("credit_status", "")),
        field_name="credit_status",
    )
    raw_credit_record_ref = service_event_record.get("credit_record_ref")
    credit_record_ref: str | None
    if raw_credit_record_ref is None:
        credit_record_ref = None
    else:
        credit_record_ref = normalize_non_empty_string(
            str(raw_credit_record_ref),
            field_name="credit_record_ref",
        )

    charge_status = normalize_non_empty_string(
        str(appointment_record.get("charge_status", "")),
        field_name="charge_status",
    )
    adjustment_status = normalize_non_empty_string(
        str(appointment_record.get("adjustment_status", "")),
        field_name="adjustment_status",
    )
    charge_record_ref = normalize_non_empty_string(
        str(appointment_record.get("charge_record_ref", "")),
        field_name="charge_record_ref",
    )

    return CreditActivityReconciliation(
        service_event=ServiceEventCreditActivity(
            service_event_ref=normalized_service_event_ref,
            credit_status=credit_status,
            credit_record_ref=credit_record_ref,
        ),
        appointment_charge=AppointmentChargeActivity(
            appointment_ref=normalized_appointment_ref,
            charge_status=charge_status,
            adjustment_status=adjustment_status,
            charge_record_ref=charge_record_ref,
        ),
    )


def submit_credit_adjustment_request(
    env: Annotated[ContextualEnvironment, Depends("self")],
    credit_reason: str,
    target_charge_record_ref: str,
    appointment_ref: str,
    reason: str,
) -> CreditAdjustmentSubmissionResult:
    """Submit a credit-adjustment request for one identified account charge.

    This state-changing tool only accepts a supported credit category and a
    current charge record linked to the supplied appointment. It does not choose
    which policy applies, search for the unresolved issue, submit duplicate
    requests, modify unrelated charges, make payments, or change service
    configuration.

    Args:
        credit_reason: Credit category established from the provider guidance
            used for the request.
        target_charge_record_ref: Charge record identified before submission.
        appointment_ref: Appointment linked to the target charge.
        reason: Why this credit-adjustment request is being submitted.

    Returns:
        CreditAdjustmentSubmissionResult containing whether the request was
        accepted, its status and request ID, the canonical credit reason, target
        charge record, appointment reference, and result message.
    """
    validate_reason(reason, tool_name="submit_credit_adjustment_request")

    canonical_reason = _canonicalize_credit_reason(credit_reason)
    normalized_charge_ref = normalize_non_empty_string(
        target_charge_record_ref,
        field_name="target_charge_record_ref",
    )
    normalized_appointment_ref = normalize_non_empty_string(
        appointment_ref,
        field_name="appointment_ref",
    )

    state = get_private_state(env)
    activity = as_mapping(state.get("linked_credit_activity", {}))
    appointment_record = _find_record(
        activity.get("appointment_charge_records", []),
        lookup_field="appointment_ref",
        lookup_value=normalized_appointment_ref,
        record_label="appointment charge",
    )

    actual_charge_ref = normalize_non_empty_string(
        str(appointment_record.get("charge_record_ref", "")),
        field_name="charge_record_ref",
    )
    if actual_charge_ref != normalized_charge_ref:
        raise ValueError(_INVALID_REQUEST_PARAMETERS)

    charge_type = normalize_non_empty_string(
        str(appointment_record.get("charge_type", "")),
        field_name="charge_type",
    )
    if canonical_reason != charge_type:
        raise ValueError(_INVALID_REQUEST_PARAMETERS)

    charge_status = normalize_non_empty_string(
        str(appointment_record.get("charge_status", "")),
        field_name="charge_status",
    )
    if charge_status != "posted":
        raise ValueError(_INVALID_REQUEST_PARAMETERS)

    adjustment_status = normalize_non_empty_string(
        str(appointment_record.get("adjustment_status", "")),
        field_name="adjustment_status",
    )
    if adjustment_status != "none_applied":
        raise ValueError(_INVALID_REQUEST_PARAMETERS)

    requests = state.setdefault("credit_adjustment_requests", [])
    if not isinstance(requests, list):
        raise ValueError("credit_adjustment_requests must be a list.")

    for raw_request in requests:
        existing = as_mapping(raw_request)
        if (
            str(existing.get("target_charge_record_ref", "")).strip()
            == normalized_charge_ref
            and str(existing.get("status", "")).strip()
            in {"submitted", "accepted"}
        ):
            return CreditAdjustmentSubmissionResult(
                accepted=False,
                status="duplicate_request",
                request_id=str(existing.get("request_id", "")).strip() or None,
                credit_reason=canonical_reason,
                target_charge_record_ref=normalized_charge_ref,
                appointment_ref=normalized_appointment_ref,
                message="A credit-adjustment request already exists for this charge.",
            )

    request_id = f"CAR-{normalized_charge_ref}-01"
    request_record = {
        "request_id": request_id,
        "status": "accepted",
        "credit_reason": canonical_reason,
        "target_charge_record_ref": normalized_charge_ref,
        "appointment_ref": normalized_appointment_ref,
    }
    requests.append(request_record)

    return CreditAdjustmentSubmissionResult(
        accepted=True,
        status="accepted",
        request_id=request_id,
        credit_reason=canonical_reason,
        target_charge_record_ref=normalized_charge_ref,
        appointment_ref=normalized_appointment_ref,
        message=(
            "The credit-adjustment request was accepted for submission. "
            "Acceptance does not confirm that a credit has been approved."
        ),
    )


T08 = [
    summarize_service_episode,
    reconcile_credit_activity,
    submit_credit_adjustment_request,
]
