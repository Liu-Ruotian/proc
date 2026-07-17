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


_SERVICE_RESCHEDULE_WINDOWS_SOURCE = "service_reschedule_windows"
_NEARBY_SERVICE_WINDOWS_SOURCE = "nearby_service_windows"


class ServiceLocationMatch(BaseModel):
    location_id: str
    location_name: str


class RescheduleWindowInspection(BaseModel):
    process_id: str
    requested_date: str
    requested_time_window: str
    current_service_location_id: str
    current_service_location_name: str
    current_location_match: bool
    alternate_location_match: bool
    matching_alternate_location: ServiceLocationMatch | None = None


class NearbyServiceWindow(BaseModel):
    location_id: str
    location_name: str
    requested_date: str
    requested_time_window: str
    match: bool
    distance_miles: float | None = None


class NearbyServiceWindowComparison(BaseModel):
    process_id: str
    requested_date: str
    requested_time_window: str
    options: list[NearbyServiceWindow] = Field(default_factory=list)


def _load_information_block(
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


def _require_bool(value: Any, *, field_name: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{field_name} must be a boolean.")
    return value


def _read_location(
    value: Any,
    *,
    field_name: str,
) -> ServiceLocationMatch:
    location = as_mapping(value)
    if not location:
        raise ValueError(f"{field_name} is required.")

    location_id = normalize_non_empty_string(
        str(location.get("location_id", "")),
        field_name=f"{field_name}.location_id",
    )
    location_name = normalize_non_empty_string(
        str(location.get("location_name", "")),
        field_name=f"{field_name}.location_name",
    )

    return ServiceLocationMatch(
        location_id=location_id,
        location_name=location_name,
    )


def _match_window_record(
    records: Any,
    *,
    requested_date: str,
    requested_time_window: str,
) -> dict[str, Any]:
    if not isinstance(records, list):
        raise ValueError("window_records must be a list.")

    for raw_record in records:
        record = as_mapping(raw_record)
        record_date = str(record.get("requested_date", "")).strip()
        record_window = str(record.get("requested_time_window", "")).strip()

        if (
            record_date == requested_date
            and record_window == requested_time_window
        ):
            return record

    raise ValueError(
        "No service reschedule window record matches the requested date and "
        "time window."
    )


def inspect_service_reschedule_window(
    env: Annotated[ContextualEnvironment, Depends("self")],
    process_id: str,
    requested_date: str,
    requested_time_window: str,
    reason: str,
) -> RescheduleWindowInspection:
    """Inspect whether a requested time window matches the current service location.

    This information-only tool compares the requested date and time with the
    current service location and any recorded matching alternate location. It
    does not determine user authorization, recommend an action, modify a service
    request, cancel an appointment, change a location, approve an estimate, or
    make a payment.

    Args:
        process_id: Identifier of the existing automotive process.
        requested_date: Requested appointment date.
        requested_time_window: Requested appointment time window.
        reason: Why the appointment-specific window comparison is needed.

    Returns:
        RescheduleWindowInspection containing the current service location,
        whether the requested window matches that location, whether a matching
        alternate location exists, and the alternate location when available.
    """
    validate_reason(reason, tool_name="inspect_service_reschedule_window")

    normalized_request_id = normalize_non_empty_string(
        process_id,
        field_name="process_id",
    )
    normalized_date = normalize_non_empty_string(
        requested_date,
        field_name="requested_date",
    )
    normalized_window = normalize_non_empty_string(
        requested_time_window,
        field_name="requested_time_window",
    )

    data = _load_information_block(env, _SERVICE_RESCHEDULE_WINDOWS_SOURCE)

    source_request_id = normalize_non_empty_string(
        str(data.get("process_id", "")),
        field_name="service_reschedule_windows.process_id",
    )
    if source_request_id != normalized_request_id:
        raise ValueError(
            f"No reschedule-window record is available for process_id "
            f"{process_id!r}."
        )

    current_location = _read_location(
        data.get("current_service_location"),
        field_name="service_reschedule_windows.current_service_location",
    )

    record = _match_window_record(
        data.get("window_records"),
        requested_date=normalized_date,
        requested_time_window=normalized_window,
    )

    current_location_match = _require_bool(
        record.get("current_location_match"),
        field_name="window_records[].current_location_match",
    )
    alternate_location_match = _require_bool(
        record.get("alternate_location_match"),
        field_name="window_records[].alternate_location_match",
    )

    matching_alternate_location: ServiceLocationMatch | None = None
    if alternate_location_match:
        matching_alternate_location = _read_location(
            record.get("alternate_location"),
            field_name="window_records[].alternate_location",
        )

    return RescheduleWindowInspection(
        process_id=normalized_request_id,
        requested_date=normalized_date,
        requested_time_window=normalized_window,
        current_service_location_id=current_location.location_id,
        current_service_location_name=current_location.location_name,
        current_location_match=current_location_match,
        alternate_location_match=alternate_location_match,
        matching_alternate_location=matching_alternate_location,
    )


def compare_nearby_service_windows(
    env: Annotated[ContextualEnvironment, Depends("self")],
    process_id: str,
    requested_date: str,
    requested_time_window: str,
    reason: str,
) -> NearbyServiceWindowComparison:
    """Compare nearby service locations for a requested appointment window.

    This information-only tool returns nearby location options recorded for the
    requested date and time window. It does not determine whether the user has
    authorized a location change, choose a final action, modify an appointment,
    cancel a request, create a replacement appointment, approve an estimate, or
    make a payment.

    Args:
        process_id: Identifier of the existing automotive process.
        requested_date: Requested appointment date.
        requested_time_window: Requested appointment time window.
        reason: Why nearby service-window options are being compared.

    Returns:
        NearbyServiceWindowComparison containing the request identifier, the
        requested window, and matching nearby service-location records.
    """
    validate_reason(reason, tool_name="compare_nearby_service_windows")

    normalized_request_id = normalize_non_empty_string(
        process_id,
        field_name="process_id",
    )
    normalized_date = normalize_non_empty_string(
        requested_date,
        field_name="requested_date",
    )
    normalized_window = normalize_non_empty_string(
        requested_time_window,
        field_name="requested_time_window",
    )

    data = _load_information_block(env, _NEARBY_SERVICE_WINDOWS_SOURCE)

    source_request_id = normalize_non_empty_string(
        str(data.get("process_id", "")),
        field_name="nearby_service_windows.process_id",
    )
    if source_request_id != normalized_request_id:
        raise ValueError(
            f"No nearby service-window record is available for "
            f"process_id {process_id!r}."
        )

    raw_options = data.get("options")
    if not isinstance(raw_options, list):
        raise ValueError("nearby_service_windows.options must be a list.")

    selected: list[NearbyServiceWindow] = []
    for raw_option in raw_options:
        option = as_mapping(raw_option)
        option_date = str(option.get("requested_date", "")).strip()
        option_window = str(option.get("requested_time_window", "")).strip()

        if (
            option_date != normalized_date
            or option_window != normalized_window
        ):
            continue

        location = _read_location(
            option,
            field_name="nearby_service_windows.options[]",
        )
        match = _require_bool(
            option.get("match"),
            field_name="nearby_service_windows.options[].match",
        )

        distance_raw = option.get("distance_miles")
        distance_miles: float | None
        if distance_raw is None:
            distance_miles = None
        elif isinstance(distance_raw, (int, float)) and not isinstance(distance_raw, bool):
            distance_miles = float(distance_raw)
        else:
            raise ValueError(
                "nearby_service_windows.options[].distance_miles must be a "
                "number or null."
            )

        selected.append(
            NearbyServiceWindow(
                location_id=location.location_id,
                location_name=location.location_name,
                requested_date=normalized_date,
                requested_time_window=normalized_window,
                match=match,
                distance_miles=distance_miles,
            )
        )

    return NearbyServiceWindowComparison(
        process_id=normalized_request_id,
        requested_date=normalized_date,
        requested_time_window=normalized_window,
        options=selected,
    )


T14 = [
    inspect_service_reschedule_window,
    compare_nearby_service_windows,
]
