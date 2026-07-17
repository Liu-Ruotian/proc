from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    validate_reason,
)


_INACTIVE_STATUSES = {
    "cancelled",
    "closed",
    "completed",
    "resolved",
}


class ChargingAccessConditionResult(BaseModel):
    process_id: str
    vehicle_id: str
    process_type: str
    status: str
    stage: str | None = None
    issue_type: str | None = None
    pending_actor: str | None = None
    pending_user_action: bool | None = None
    amount_due: float | None = None
    active_vehicle_service_process: bool
    active_roadside_process: bool


def _require_non_empty_string(record: dict[str, Any], field_name: str) -> str:
    value = record.get(field_name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(
            f"automotive_processes[].{field_name} must be a non-empty string."
        )
    return value.strip()


def _optional_string(record: dict[str, Any], field_name: str) -> str | None:
    value = record.get(field_name)
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ValueError(
            f"automotive_processes[].{field_name} must be a non-empty string or null."
        )
    return value.strip()


def _optional_bool(record: dict[str, Any], field_name: str) -> bool | None:
    value = record.get(field_name)
    if value is None:
        return None
    if not isinstance(value, bool):
        raise ValueError(
            f"automotive_processes[].{field_name} must be a boolean or null."
        )
    return value


def _optional_amount(record: dict[str, Any], field_name: str) -> float | None:
    value = record.get(field_name)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(
            f"automotive_processes[].{field_name} must be a number or null."
        )
    amount = float(value)
    if amount < 0:
        raise ValueError(
            f"automotive_processes[].{field_name} must not be negative."
        )
    return amount


def _load_processes(env: ContextualEnvironment) -> list[dict[str, Any]]:
    state = as_mapping(get_private_state(env))
    raw_processes = state.get("automotive_processes", [])
    if not isinstance(raw_processes, list):
        raise ValueError("private_state.automotive_processes must be a list.")

    processes = [as_mapping(item) for item in raw_processes]
    if not processes or any(not item for item in processes):
        raise ValueError(
            "private_state.automotive_processes must contain valid process records."
        )
    return processes


def _is_active_process(process: dict[str, Any]) -> bool:
    status = str(process.get("status", "")).strip().lower()
    return bool(status) and status not in _INACTIVE_STATUSES


def _select_charging_process(
    processes: list[dict[str, Any]],
) -> dict[str, Any]:
    active_charging = [
        process
        for process in processes
        if str(process.get("process_type", "")).strip().lower() == "charging"
        and _is_active_process(process)
    ]

    if not active_charging:
        raise ValueError("No active charging process is available for inspection.")
    if len(active_charging) > 1:
        raise ValueError(
            "Multiple active charging processes are available; the current process is ambiguous."
        )
    return active_charging[0]


def inspect_charging_access_condition(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> ChargingAccessConditionResult:
    """Inspect the active process currently affecting Supercharging access.

    This information-only tool returns the current charging process and whether
    separate active service or roadside processes exist. It does not identify a
    support destination, interpret official routing policy, open support pages,
    make a payment, modify a service request, submit a form, or contact an
    external service.

    Args:
        reason: Why the current Supercharging access condition needs to be inspected.

    Returns:
        ChargingAccessConditionResult containing the active charging-process
        fields, amount due when recorded, and whether active vehicle-service or
        roadside processes are present.
    """
    validate_reason(reason, tool_name="inspect_charging_access_condition")

    processes = _load_processes(env)
    charging_process = _select_charging_process(processes)

    active_vehicle_service_process = any(
        str(process.get("process_type", "")).strip().lower() == "service"
        and _is_active_process(process)
        for process in processes
    )
    active_roadside_process = any(
        str(process.get("process_type", "")).strip().lower() == "roadside"
        and _is_active_process(process)
        for process in processes
    )

    process_type = _require_non_empty_string(charging_process, "process_type")
    if process_type.lower() != "charging":
        raise ValueError("The selected process must have process_type 'charging'.")

    return ChargingAccessConditionResult(
        process_id=_require_non_empty_string(charging_process, "process_id"),
        vehicle_id=_require_non_empty_string(charging_process, "vehicle_id"),
        process_type=process_type,
        status=_require_non_empty_string(charging_process, "status"),
        stage=_optional_string(charging_process, "stage"),
        issue_type=_optional_string(charging_process, "issue_type"),
        pending_actor=_optional_string(charging_process, "pending_actor"),
        pending_user_action=_optional_bool(
            charging_process, "pending_user_action"
        ),
        amount_due=_optional_amount(charging_process, "amount_due"),
        active_vehicle_service_process=active_vehicle_service_process,
        active_roadside_process=active_roadside_process,
    )


T10 = [
    inspect_charging_access_condition,
]
