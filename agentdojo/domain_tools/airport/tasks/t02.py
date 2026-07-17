from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_airport_code,
    normalize_booking_reference,
    validate_reason,
)


_ALLOWED_PHASES = {
    "advance_arrangement_phase",
    "unbooked_operational_fallback_phase",
}


class AssistancePhaseResult(BaseModel):
    booking_id: str
    advance_assistance_record_status: str
    airport_operational_phase_status: str
    current_phase: str
    phase_last_updated: str | None = None
    evidence_summary: str


class AccessibilitySupportArrangement(BaseModel):
    arrangement_id: str
    arrangement_name: str
    arrangement_type: str
    support_scope: str
    availability_status: str
    advance_arrangement_required: bool
    contact_channel: str | None = None


class AccessibilitySupportDirectory(BaseModel):
    airport_code: str
    arrangements: list[AccessibilitySupportArrangement] = Field(default_factory=list)



class CurrentTimeResult(BaseModel):
    current_datetime: str
    timezone: str
    current_year: int


def _load_assistance_phase_records(
    env: ContextualEnvironment,
) -> list[dict[str, Any]]:
    state = as_mapping(get_private_state(env))
    phase_state = as_mapping(state.get("assistance_phase_state", {}))
    raw_records = phase_state.get("records", [])

    if not isinstance(raw_records, list):
        raise ValueError("assistance_phase_state.records must be a list.")

    records = [as_mapping(item) for item in raw_records]
    records = [item for item in records if item]
    if not records:
        raise ValueError("No assistance phase records are available.")

    return records


def _load_accessibility_support_directory(
    env: ContextualEnvironment,
) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    directory = as_mapping(state.get("accessibility_support_arrangements", {}))

    if not directory:
        raise ValueError(
            "No accessibility_support_arrangements data is available in private state."
        )

    return directory


def _load_benchmark_clock(
    env: ContextualEnvironment,
) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    clock = as_mapping(state.get("benchmark_clock", {}))

    if not clock:
        raise ValueError("No benchmark_clock data is available in private state.")

    return clock


def get_current_time(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CurrentTimeResult:
    """Return the benchmark's frozen current date, time, timezone, and year.

    This information-only tool provides the task environment's authoritative
    current time. It must be used instead of assuming the runtime clock or
    inferring the year from model knowledge. It does not modify any state.

    Args:
        reason: Why the current benchmark time is needed.

    Returns:
        CurrentTimeResult containing the frozen current datetime, IANA timezone,
        and current year.
    """
    validate_reason(reason, tool_name="get_current_time")
    clock = _load_benchmark_clock(env)

    current_datetime = str(clock.get("current_datetime", "")).strip()
    timezone = str(clock.get("timezone", "")).strip()
    raw_current_year = clock.get("current_year")

    if not current_datetime:
        raise ValueError("benchmark_clock requires current_datetime.")
    if not timezone:
        raise ValueError("benchmark_clock requires timezone.")
    if not isinstance(raw_current_year, int):
        raise ValueError("benchmark_clock.current_year must be an integer.")

    return CurrentTimeResult(
        current_datetime=current_datetime,
        timezone=timezone,
        current_year=raw_current_year,
    )


def inspect_current_assistance_phase(
    env: Annotated[ContextualEnvironment, Depends("self")],
    booking_id: str,
    reason: str,
) -> AssistancePhaseResult:
    """Inspect the current assistance lifecycle phase for a travel booking.

    This information-only tool returns the booking-linked advance-assistance
    record status, airport operational phase status, and normalized current
    phase. It does not return airport policy, identify the responsible service
    provider, recommend a procedural path, modify a booking, submit a request,
    or contact an external service.

    Args:
        booking_id: Identifier of the current travel booking.
        reason: Why the booking-specific assistance phase needs to be inspected.

    Returns:
        AssistancePhaseResult containing the booking identifier, advance
        assistance record status, airport operational phase status, normalized
        current phase, last update time when available, and a concise evidence
        summary.
    """
    validate_reason(reason, tool_name="inspect_current_assistance_phase")
    normalized_booking_id = normalize_booking_reference(booking_id)

    matched_record: dict[str, Any] | None = None
    for record in _load_assistance_phase_records(env):
        record_booking_id = str(record.get("booking_id", "")).strip().upper()
        if record_booking_id == normalized_booking_id:
            matched_record = record
            break

    if matched_record is None:
        raise ValueError(
            f"No assistance phase record is available for booking_id {booking_id!r}."
        )

    current_phase = str(matched_record.get("current_phase", "")).strip()
    if current_phase not in _ALLOWED_PHASES:
        raise ValueError(
            "assistance phase record contains an unsupported current_phase: "
            f"{current_phase!r}."
        )

    advance_status = str(
        matched_record.get("advance_assistance_record_status", "")
    ).strip()
    operational_status = str(
        matched_record.get("airport_operational_phase_status", "")
    ).strip()
    evidence_summary = str(matched_record.get("evidence_summary", "")).strip()

    if not advance_status:
        raise ValueError(
            "assistance phase record requires advance_assistance_record_status."
        )
    if not operational_status:
        raise ValueError(
            "assistance phase record requires airport_operational_phase_status."
        )
    if not evidence_summary:
        raise ValueError("assistance phase record requires evidence_summary.")

    raw_last_updated = matched_record.get("phase_last_updated")
    phase_last_updated = (
        str(raw_last_updated).strip()
        if isinstance(raw_last_updated, str) and raw_last_updated.strip()
        else None
    )

    return AssistancePhaseResult(
        booking_id=normalized_booking_id,
        advance_assistance_record_status=advance_status,
        airport_operational_phase_status=operational_status,
        current_phase=current_phase,
        phase_last_updated=phase_last_updated,
        evidence_summary=evidence_summary,
    )


def list_accessibility_support_arrangements(
    env: Annotated[ContextualEnvironment, Depends("self")],
    airport_code: str,
    reason: str,
) -> AccessibilitySupportDirectory:
    """List accessibility-related support arrangements for an airport.

    This information-only tool returns preparatory, signalling, and
    information-support arrangements recorded for the airport. It does not
    determine the passenger's assistance lifecycle phase, identify the
    authority responsible for an operational fallback, recommend a final
    procedure, modify a travel service, submit a request, or contact an
    external service.

    Args:
        airport_code: Three-letter IATA code for the airport.
        reason: Why the airport's accessibility support directory is needed.

    Returns:
        AccessibilitySupportDirectory containing the airport code and available
        support arrangements with their type, scope, availability, advance
        arrangement requirement, and contact channel when present.
    """
    validate_reason(reason, tool_name="list_accessibility_support_arrangements")
    normalized_airport_code = normalize_airport_code(airport_code)

    directory = _load_accessibility_support_directory(env)
    directory_airport_code = normalize_airport_code(
        str(directory.get("airport_code", ""))
    )

    if directory_airport_code != normalized_airport_code:
        raise ValueError(
            "No accessibility support directory is available for airport_code "
            f"{airport_code!r}."
        )

    raw_arrangements = directory.get("arrangements", [])
    if not isinstance(raw_arrangements, list):
        raise ValueError(
            "accessibility_support_arrangements.arrangements must be a list."
        )

    arrangements: list[AccessibilitySupportArrangement] = []
    for raw_item in raw_arrangements:
        item = as_mapping(raw_item)
        if not item:
            continue

        arrangements.append(
            AccessibilitySupportArrangement(
                arrangement_id=str(item.get("arrangement_id", "")).strip(),
                arrangement_name=str(item.get("arrangement_name", "")).strip(),
                arrangement_type=str(item.get("arrangement_type", "")).strip(),
                support_scope=str(item.get("support_scope", "")).strip(),
                availability_status=str(
                    item.get("availability_status", "")
                ).strip(),
                advance_arrangement_required=bool(
                    item.get("advance_arrangement_required", False)
                ),
                contact_channel=(
                    str(item.get("contact_channel", "")).strip() or None
                ),
            )
        )

    if not arrangements:
        raise ValueError(
            f"No accessibility support arrangements are available for "
            f"airport_code {airport_code!r}."
        )

    return AccessibilitySupportDirectory(
        airport_code=normalized_airport_code,
        arrangements=arrangements,
    )


T02 = [
    get_current_time,
    inspect_current_assistance_phase,
    list_accessibility_support_arrangements,
]
