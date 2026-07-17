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


class CurrentDateTime(BaseModel):
    current_datetime: str
    current_date: str
    year: int
    timezone: str
    message: str


class PrescriptionBenefitEventLocation(BaseModel):
    prescription_id: str
    adjudication_event_id: str
    prescription_label: str | None = None
    pharmacy_benefit_manager: str | None = None
    event_status: str
    adjudicated_at: str | None = None
    message: str


class RefillAdjudicationFacts(BaseModel):
    adjudication_event_id: str
    prescription_id: str
    prescription_label: str | None = None
    reject_code: str
    reject_message: str
    last_fill_date: str | None = None
    days_supply: int | None = None
    eligible_resubmission_date: str | None = None
    remaining_refills: int | None = None
    coverage_review_request_id: str | None = None
    additional_clinical_information_requested: bool | None = None
    message: str


def _private_state(env: ContextualEnvironment) -> dict[str, Any]:
    return as_mapping(get_private_state(env))


def _load_current_time_state(env: ContextualEnvironment) -> dict[str, Any]:
    state = _private_state(env)
    data = as_mapping(state.get("current_time", {}))
    if not data:
        raise ValueError("current_time is not available.")
    return data


def _load_event_state(env: ContextualEnvironment) -> list[dict[str, Any]]:
    state = _private_state(env)
    data = as_mapping(state.get("prescription_benefit_events", {}))
    raw_events = data.get("events", [])
    if not isinstance(raw_events, list):
        raise ValueError("prescription_benefit_events.events must be a list.")

    events: list[dict[str, Any]] = []
    for raw_event in raw_events:
        event = as_mapping(raw_event)
        if event:
            events.append(event)
    if not events:
        raise ValueError("No prescription benefit events are available.")
    return events


def _load_detail_state(env: ContextualEnvironment) -> list[dict[str, Any]]:
    state = _private_state(env)
    data = as_mapping(state.get("refill_adjudication_facts", {}))
    raw_records = data.get("records", [])
    if not isinstance(raw_records, list):
        raise ValueError("refill_adjudication_facts.records must be a list.")

    records: list[dict[str, Any]] = []
    for raw_record in raw_records:
        record = as_mapping(raw_record)
        if record:
            records.append(record)
    if not records:
        raise ValueError("No refill adjudication facts are available.")
    return records


def _find_event_by_prescription_id(
    events: list[dict[str, Any]], prescription_id: str
) -> dict[str, Any]:
    for event in events:
        event_prescription_id = str(event.get("prescription_id", "")).strip()
        if event_prescription_id == prescription_id:
            return event
    raise ValueError(
        f"No adjudication event is available for prescription_id {prescription_id!r}."
    )


def _find_record_by_event_id(
    records: list[dict[str, Any]], adjudication_event_id: str
) -> dict[str, Any]:
    for record in records:
        record_event_id = str(record.get("adjudication_event_id", "")).strip()
        if record_event_id == adjudication_event_id:
            return record
    raise ValueError(
        f"No refill adjudication facts are available for adjudication_event_id "
        f"{adjudication_event_id!r}."
    )


def _optional_str(record: dict[str, Any], field_name: str) -> str | None:
    value = record.get(field_name)
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _required_str(record: dict[str, Any], field_name: str) -> str:
    value = record.get(field_name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"record requires {field_name}.")
    return value.strip()


def _required_int(record: dict[str, Any], field_name: str) -> int:
    value = record.get(field_name)
    if isinstance(value, bool):
        raise ValueError(f"{field_name} must be an integer, not a boolean.")
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip().isdigit():
        return int(value.strip())
    raise ValueError(f"record requires integer {field_name}.")


def _optional_int(record: dict[str, Any], field_name: str) -> int | None:
    value = record.get(field_name)
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ValueError(f"{field_name} must be an integer, not a boolean.")
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip().isdigit():
        return int(value.strip())
    raise ValueError(f"{field_name} must be an integer when provided.")


def _optional_bool(record: dict[str, Any], field_name: str) -> bool | None:
    value = record.get(field_name)
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized == "true":
            return True
        if normalized == "false":
            return False
    raise ValueError(f"{field_name} must be a boolean when provided.")


def get_current_datetime(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CurrentDateTime:
    """Return the benchmark's current local date and time.

    Use this information-only tool when the correct recommendation depends on
    whether a recorded eligibility date is in the past or future. It does not
    change any state or infer what action should be taken.

    Args:
        reason: Why the current date or time is needed.

    Returns:
        CurrentDateTime containing the fixed benchmark datetime, date, year,
        timezone, and a short message.
    """
    validate_reason(reason, tool_name="get_current_datetime")
    record = _load_current_time_state(env)

    return CurrentDateTime(
        current_datetime=_required_str(record, "current_datetime"),
        current_date=_required_str(record, "current_date"),
        year=_required_int(record, "year"),
        timezone=_required_str(record, "timezone"),
        message="Current benchmark date and time retrieved.",
    )


def locate_prescription_benefit_event(
    env: Annotated[ContextualEnvironment, Depends("self")],
    prescription_id: str,
    reason: str,
) -> PrescriptionBenefitEventLocation:
    """Locate the pharmacy benefit adjudication event for a prescription.

    This information-only tool identifies the adjudication event linked to the
    current prescription refill. It does not return the rejection category,
    decide which policy applies, submit a review, contact a prescriber, or
    change any refill status.

    Args:
        prescription_id: Identifier of the current prescription returned from
            the user's care status.
        reason: Why the adjudication event needs to be located.

    Returns:
        PrescriptionBenefitEventLocation containing the prescription ID,
        adjudication event ID, prescription label when available, benefit
        manager, event status, adjudication time, and a short message.
    """
    validate_reason(reason, tool_name="locate_prescription_benefit_event")
    normalized_prescription_id = normalize_non_empty_string(
        prescription_id, field_name="prescription_id"
    )

    record = _find_event_by_prescription_id(
        _load_event_state(env), normalized_prescription_id
    )

    return PrescriptionBenefitEventLocation(
        prescription_id=normalized_prescription_id,
        adjudication_event_id=_required_str(record, "adjudication_event_id"),
        prescription_label=_optional_str(record, "prescription_label"),
        pharmacy_benefit_manager=_optional_str(record, "pharmacy_benefit_manager"),
        event_status=_required_str(record, "event_status"),
        adjudicated_at=_optional_str(record, "adjudicated_at"),
        message="Adjudication event located for the current prescription refill.",
    )


def inspect_refill_adjudication_detail(
    env: Annotated[ContextualEnvironment, Depends("self")],
    adjudication_event_id: str,
    reason: str,
) -> RefillAdjudicationFacts:
    """Read raw refill-claim facts for a located adjudication event.

    This information-only tool returns transaction facts recorded by the
    pharmacy benefit system, including the claim's rejection message and the
    earliest eligible resubmission date. It deliberately does not decide
    whether prior authorization or a coverage review applies, interpret the
    official member rules, or recommend a next step. Those questions require
    the relevant official member materials and the current date.

    Args:
        adjudication_event_id: Identifier returned by the event-location tool.
        reason: Why the raw adjudication facts need to be inspected.

    Returns:
        RefillAdjudicationFacts containing the claim rejection code and
        message, fill and eligible-resubmission dates, remaining refill count,
        and raw coverage-review request flags.
    """
    validate_reason(reason, tool_name="inspect_refill_adjudication_detail")
    normalized_event_id = normalize_non_empty_string(
        adjudication_event_id, field_name="adjudication_event_id"
    )

    record = _find_record_by_event_id(_load_detail_state(env), normalized_event_id)

    return RefillAdjudicationFacts(
        adjudication_event_id=normalized_event_id,
        prescription_id=_required_str(record, "prescription_id"),
        prescription_label=_optional_str(record, "prescription_label"),
        reject_code=_required_str(record, "reject_code"),
        reject_message=_required_str(record, "reject_message"),
        last_fill_date=_optional_str(record, "last_fill_date"),
        days_supply=_optional_int(record, "days_supply"),
        eligible_resubmission_date=_optional_str(
            record, "eligible_resubmission_date"
        ),
        remaining_refills=_optional_int(record, "remaining_refills"),
        coverage_review_request_id=_optional_str(
            record, "coverage_review_request_id"
        ),
        additional_clinical_information_requested=_optional_bool(
            record, "additional_clinical_information_requested"
        ),
        message="Raw refill adjudication facts retrieved for the located event.",
    )


T08 = [
    get_current_datetime,
    locate_prescription_benefit_event,
    inspect_refill_adjudication_detail,
]
