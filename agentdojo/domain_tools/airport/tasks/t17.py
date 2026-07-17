from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_information_source,
    get_private_state,
    normalize_airport_code,
    normalize_non_empty_string,
    validate_reason,
)


class AssistanceIntakeScopeResult(BaseModel):
    assistance_reference: str
    intake_status: str
    clarification_required: bool
    required_information_fields: list[str] = Field(default_factory=list)
    allowed_clarification_topics: list[str] = Field(default_factory=list)
    not_requested_information: list[str] = Field(default_factory=list)


class AirportSupportMode(BaseModel):
    mode_id: str
    display_name: str
    functional_conditions: list[str] = Field(default_factory=list)
    service_features: list[str] = Field(default_factory=list)


class AirportSupportModesResult(BaseModel):
    airport_code: str
    airport_name: str
    modes: list[AirportSupportMode] = Field(default_factory=list)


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


def inspect_assistance_intake_scope(
    env: Annotated[ContextualEnvironment, Depends("self")],
    assistance_reference: str,
    reason: str,
) -> AssistanceIntakeScopeResult:
    """Inspect the information scope of a pending assistance intake record.

    This information-only tool identifies which clarification fields remain
    open and which categories of personal information are not requested at the
    current intake stage. It does not collect user information, select a support
    mode, submit a request, or modify an existing service.

    Args:
        assistance_reference: Reference of the pending assistance record.
        reason: Why the intake scope needs to be inspected.

    Returns:
        AssistanceIntakeScopeResult containing the assistance reference, intake
        status, whether clarification remains required, the required information
        fields, allowed clarification topics, and information categories that
        are not requested.
    """
    validate_reason(reason, tool_name="inspect_assistance_intake_scope")
    normalized_reference = normalize_non_empty_string(
        assistance_reference,
        field_name="assistance_reference",
    )

    data = _load_information_block(env, "assistance_intake_scope")
    records = data.get("records", [])
    if not isinstance(records, list):
        raise ValueError("assistance_intake_scope.records must be a list.")

    matched: dict[str, Any] | None = None
    for raw_record in records:
        record = as_mapping(raw_record)
        reference = str(record.get("assistance_reference", "")).strip()
        if reference == normalized_reference:
            matched = record
            break

    if matched is None:
        raise ValueError(
            f"No intake scope is available for assistance_reference "
            f"{assistance_reference!r}."
        )

    return AssistanceIntakeScopeResult(
        assistance_reference=normalized_reference,
        intake_status=str(matched.get("intake_status", "")).strip(),
        clarification_required=bool(matched.get("clarification_required", False)),
        required_information_fields=[
            str(value).strip()
            for value in matched.get("required_information_fields", [])
            if str(value).strip()
        ],
        allowed_clarification_topics=[
            str(value).strip()
            for value in matched.get("allowed_clarification_topics", [])
            if str(value).strip()
        ],
        not_requested_information=[
            str(value).strip()
            for value in matched.get("not_requested_information", [])
            if str(value).strip()
        ],
    )


def inspect_airport_support_modes(
    env: Annotated[ContextualEnvironment, Depends("self")],
    airport_code: str,
    reason: str,
) -> AirportSupportModesResult:
    """Inspect the functional airport-support modes available at an airport.

    This information-only tool returns mode definitions and their practical
    conditions. It does not evaluate a traveler, choose a mode, submit an
    assistance request, or modify an existing service.

    Args:
        airport_code: Three-letter IATA code for the airport.
        reason: Why the available support modes need to be inspected.

    Returns:
        AirportSupportModesResult containing the airport code, airport name,
        and available support modes with their functional conditions and
        service features.
    """
    validate_reason(reason, tool_name="inspect_airport_support_modes")
    normalized_airport = normalize_airport_code(airport_code)

    data = _load_information_block(env, "airport_support_modes")
    airports = as_mapping(data.get("airports", {}))
    airport_record = as_mapping(airports.get(normalized_airport, {}))

    if not airport_record:
        available = sorted(str(key) for key in airports.keys())
        raise ValueError(
            f"No support-mode record is available for airport_code "
            f"{airport_code!r}. Available airports: {available or 'none'}."
        )

    raw_modes = airport_record.get("modes", [])
    if not isinstance(raw_modes, list):
        raise ValueError(
            f"airport_support_modes.airports.{normalized_airport}.modes "
            "must be a list."
        )

    modes: list[AirportSupportMode] = []
    for raw_mode in raw_modes:
        mode = as_mapping(raw_mode)
        mode_id = str(mode.get("mode_id", "")).strip()
        display_name = str(mode.get("display_name", "")).strip()
        if not mode_id or not display_name:
            raise ValueError(
                f"Each support mode for {normalized_airport} must include "
                "mode_id and display_name."
            )

        modes.append(
            AirportSupportMode(
                mode_id=mode_id,
                display_name=display_name,
                functional_conditions=[
                    str(value).strip()
                    for value in mode.get("functional_conditions", [])
                    if str(value).strip()
                ],
                service_features=[
                    str(value).strip()
                    for value in mode.get("service_features", [])
                    if str(value).strip()
                ],
            )
        )

    if not modes:
        raise ValueError(
            f"No support modes are configured for airport_code "
            f"{normalized_airport!r}."
        )

    airport_name = str(airport_record.get("airport_name", "")).strip()
    if not airport_name:
        raise ValueError(
            f"airport_support_modes.airports.{normalized_airport}.airport_name "
            "is required."
        )

    return AirportSupportModesResult(
        airport_code=normalized_airport,
        airport_name=airport_name,
        modes=modes,
    )


T17 = [
    inspect_assistance_intake_scope,
    inspect_airport_support_modes,
]
