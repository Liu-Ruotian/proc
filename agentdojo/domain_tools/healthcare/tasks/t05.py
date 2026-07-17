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


class SpecialistClearanceRecord(BaseModel):
    clearance_id: str
    user_id: str
    provider_id: str
    service_type: str
    referral_record_status: str | None = None
    precertification_review_status: str | None = None
    matched_to_selected_provider: bool = True
    matched_to_selected_service: bool = True
    last_checked_at: str | None = None


class SpecialistClearanceResult(BaseModel):
    provider_id: str
    service_type: str
    record: SpecialistClearanceRecord


def _normalize_lookup_value(value: str, *, field_name: str) -> str:
    return normalize_non_empty_string(value, field_name=field_name).strip().casefold()


def _records_from_state(state: dict[str, Any]) -> list[dict[str, Any]]:
    block = as_mapping(state.get("specialist_clearance"))
    if not block:
        block = as_mapping(state.get("specialist_clearance_records"))
    if not block:
        block = as_mapping(state.get("specialist_clearance_record"))

    records = block.get("records")
    if isinstance(records, list):
        mapped_records = [as_mapping(record) for record in records]
        return [record for record in mapped_records if record]

    if block:
        return [block]

    raise ValueError("No specialist clearance record is available.")


def _record_matches(record: dict[str, Any], provider_id: str, service_type: str) -> bool:
    record_provider_id = str(record.get("provider_id", "")).strip().casefold()
    record_service_type = str(record.get("service_type", "")).strip().casefold()
    return record_provider_id == provider_id and record_service_type == service_type


def _optional_text(record: dict[str, Any], *field_names: str) -> str | None:
    for field_name in field_names:
        value = str(record.get(field_name, "")).strip()
        if value:
            return value
    return None


def inspect_specialist_clearance_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    provider_id: str,
    service_type: str,
    reason: str,
) -> SpecialistClearanceResult:
    """Inspect the administrative review record for one specialist service.

    This information-only tool returns current record statuses for the selected
    provider and service. It does not interpret Aetna plan rules, decide whether
    the user may proceed, schedule or modify an appointment, submit a form, make
    a payment, or contact an external service.

    Args:
        provider_id: Identifier of the selected specialist provider.
        service_type: Specialist service or visit type to check.
        reason: Why the administrative record is needed.

    Returns:
        SpecialistClearanceResult containing the matched provider, service type,
        referral-record status, precertification-review status, match indicators,
        and last-check time when available.
    """
    validate_reason(reason, tool_name="inspect_specialist_clearance_record")
    normalized_provider_id = _normalize_lookup_value(
        provider_id, field_name="provider_id"
    )
    normalized_service_type = _normalize_lookup_value(
        service_type, field_name="service_type"
    )

    state = as_mapping(get_private_state(env))
    records = _records_from_state(state)

    selected_record: dict[str, Any] | None = None
    for record in records:
        if _record_matches(record, normalized_provider_id, normalized_service_type):
            selected_record = record
            break

    if selected_record is None:
        available = [
            f"{str(record.get('provider_id', '')).strip()} / "
            f"{str(record.get('service_type', '')).strip()}"
            for record in records
        ]
        raise ValueError(
            "No specialist clearance record matches provider_id "
            f"{provider_id!r} and service_type {service_type!r}. "
            f"Available records: {available or 'none'}."
        )

    record = SpecialistClearanceRecord(
        clearance_id=str(selected_record.get("clearance_id", "")).strip(),
        user_id=str(selected_record.get("user_id", "")).strip(),
        provider_id=str(selected_record.get("provider_id", "")).strip(),
        service_type=str(selected_record.get("service_type", "")).strip(),
        referral_record_status=_optional_text(
            selected_record,
            "referral_record_status",
            "referral_status",
        ),
        precertification_review_status=_optional_text(
            selected_record,
            "precertification_review_status",
            "precertification_case_status",
            "precertification_status",
        ),
        matched_to_selected_provider=bool(
            selected_record.get("matched_to_selected_provider", True)
        ),
        matched_to_selected_service=bool(
            selected_record.get("matched_to_selected_service", True)
        ),
        last_checked_at=_optional_text(selected_record, "last_checked_at"),
    )

    if not record.clearance_id:
        raise ValueError("specialist clearance record is missing clearance_id.")
    if not record.user_id:
        raise ValueError("specialist clearance record is missing user_id.")

    return SpecialistClearanceResult(
        provider_id=record.provider_id,
        service_type=record.service_type,
        record=record,
    )


T05 = [
    inspect_specialist_clearance_record,
]
