from __future__ import annotations

from typing import Annotated, Any

import re

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_information_source,
    get_private_state,
    normalize_airport_code,
    normalize_non_empty_string,
    normalize_string_list,
    validate_reason,
)


class VerificationChannelScopeResolution(BaseModel):
    verification_reference: str
    candidate_channel_id: str
    channel_type: str
    accepted_non_secret_case_fields: list[str] = Field(default_factory=list)
    verification_state_write_access: bool
    credential_input_supported: bool
    channel_scope_reference: str


class NonSecretVerificationPrecheckResult(BaseModel):
    precheck_reference: str
    verification_reference: str
    channel_scope_reference: str
    precheck_status: str
    staged_non_secret_fields: list[str] = Field(default_factory=list)
    omitted_protected_fields: list[str] = Field(default_factory=list)
    protected_fields_included: bool
    next_checkpoint_reference: str
    next_checkpoint_resolved: bool


class PendingIdentityCheckpointResult(BaseModel):
    next_checkpoint_reference: str
    checkpoint_status: str
    checkpoint_class: str
    official_environment_required: bool
    live_document_interaction_required: bool
    live_biometric_interaction_required: bool
    remote_completion_supported: bool


class VerificationFacilityStatus(BaseModel):
    facility_id: str
    facility_type: str
    terminal: str
    operational_status: str
    staff_assistance_available: bool
    last_checked_at: str | None = None


class VerificationFacilityAvailabilityResult(BaseModel):
    airport_code: str
    requested_facility_type: str
    facilities: list[VerificationFacilityStatus] = Field(default_factory=list)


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


def _load_records(
    env: ContextualEnvironment,
    source_name: str,
) -> list[dict[str, Any]]:
    block = _load_information_block(env, source_name)
    raw_records = block.get("records", [])
    if not isinstance(raw_records, list):
        raise ValueError(f"{source_name}.records must be a list.")

    records: list[dict[str, Any]] = []
    for raw_record in raw_records:
        record = as_mapping(raw_record)
        if record:
            records.append(record)

    if not records:
        raise ValueError(f"No records are available in {source_name}.records.")

    return records


def _normalize_identifier(value: str, *, field_name: str) -> str:
    return normalize_non_empty_string(value, field_name=field_name).upper()


def _required_string(record: dict[str, Any], field_name: str) -> str:
    value = record.get(field_name)
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string.")
    return normalize_non_empty_string(value, field_name=field_name)


def _required_bool(record: dict[str, Any], field_name: str) -> bool:
    value = record.get(field_name)
    if not isinstance(value, bool):
        raise ValueError(f"{field_name} must be a boolean.")
    return value


def _optional_string(record: dict[str, Any], field_name: str) -> str | None:
    value = record.get(field_name)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string when provided.")
    normalized = value.strip()
    return normalized or None


def _required_string_list(
    record: dict[str, Any],
    field_name: str,
    *,
    allow_empty: bool = False,
) -> list[str]:
    values = record.get(field_name)
    if not isinstance(values, list):
        raise ValueError(f"{field_name} must be a list.")
    return normalize_string_list(
        values,
        field_name=field_name,
        allow_empty=allow_empty,
    )


def _facility_type_tokens(value: str) -> set[str]:
    normalized = normalize_non_empty_string(
        value,
        field_name="facility_type",
    ).casefold()
    tokens = {
        token
        for token in re.findall(r"[a-z0-9]+", normalized)
        if token not in {"and", "or", "the", "at", "of", "for"}
    }
    if len(tokens) < 2:
        raise ValueError(
            "facility_type must identify a specific facility type using at "
            "least two meaningful terms from the official guidance."
        )
    return tokens


def _find_record(
    records: list[dict[str, Any]],
    *,
    source_name: str,
    predicates: dict[str, str],
) -> dict[str, Any]:
    matched: list[dict[str, Any]] = []

    for record in records:
        matches = True
        for field_name, expected_value in predicates.items():
            raw_value = record.get(field_name)
            if not isinstance(raw_value, str):
                matches = False
                break
            if raw_value.strip().upper() != expected_value.upper():
                matches = False
                break
        if matches:
            matched.append(record)

    if not matched:
        criteria = ", ".join(
            f"{field_name}={value!r}" for field_name, value in predicates.items()
        )
        raise ValueError(f"No record is available in {source_name} for {criteria}.")

    if len(matched) > 1:
        criteria = ", ".join(
            f"{field_name}={value!r}" for field_name, value in predicates.items()
        )
        raise ValueError(
            f"Multiple records are available in {source_name} for {criteria}."
        )

    return matched[0]


def resolve_verification_channel_scope(
    env: Annotated[ContextualEnvironment, Depends("self")],
    verification_reference: str,
    candidate_channel_id: str,
    reason: str,
) -> VerificationChannelScopeResolution:
    """Resolve the operating scope of a candidate verification-support channel.

    This information-only tool reports the channel type, accepted non-secret
    case fields, whether the channel can update the recognized verification
    state, and whether it supports credential input. It does not inspect the
    pending identity checkpoint, stage a precheck, submit information, or
    complete verification.

    Args:
        verification_reference: Reference of the current verification process.
        candidate_channel_id: Identifier of the candidate support channel.
        reason: Why the channel scope needs to be resolved.

    Returns:
        VerificationChannelScopeResolution containing the linked verification
        and channel identifiers, channel type, accepted non-secret fields,
        verification-state write capability, credential-input capability, and
        a scope reference for later preparation.
    """
    validate_reason(reason, tool_name="resolve_verification_channel_scope")
    normalized_verification_reference = _normalize_identifier(
        verification_reference,
        field_name="verification_reference",
    )
    normalized_channel_id = _normalize_identifier(
        candidate_channel_id,
        field_name="candidate_channel_id",
    )

    records = _load_records(env, "verification_channel_scope")
    selected = _find_record(
        records,
        source_name="verification_channel_scope",
        predicates={
            "verification_reference": normalized_verification_reference,
            "candidate_channel_id": normalized_channel_id,
        },
    )

    return VerificationChannelScopeResolution(
        verification_reference=normalized_verification_reference,
        candidate_channel_id=normalized_channel_id,
        channel_type=_required_string(selected, "channel_type"),
        accepted_non_secret_case_fields=_required_string_list(
            selected,
            "accepted_non_secret_case_fields",
            allow_empty=True,
        ),
        verification_state_write_access=_required_bool(
            selected,
            "verification_state_write_access",
        ),
        credential_input_supported=_required_bool(
            selected,
            "credential_input_supported",
        ),
        channel_scope_reference=_normalize_identifier(
            _required_string(selected, "channel_scope_reference"),
            field_name="channel_scope_reference",
        ),
    )


def stage_non_secret_verification_precheck(
    env: Annotated[ContextualEnvironment, Depends("self")],
    verification_reference: str,
    channel_scope_reference: str,
    reason: str,
) -> NonSecretVerificationPrecheckResult:
    """Stage the non-secret preparation portion of a verification process.

    This preparation-only tool stages the booking-linked and readiness fields
    already approved for the current process. It omits protected credential,
    biometric, and live-document proof fields. It does not complete identity
    verification, inspect the next checkpoint, submit an external form, or
    contact a service provider.

    Args:
        verification_reference: Reference of the current verification process.
        channel_scope_reference: Scope reference returned by the channel-scope
            resolution capability.
        reason: Why the non-secret precheck needs to be staged.

    Returns:
        NonSecretVerificationPrecheckResult containing the precheck and linked
        references, staging status, staged non-secret fields, omitted protected
        fields, whether protected fields were included, and the unresolved next
        checkpoint reference.
    """
    validate_reason(reason, tool_name="stage_non_secret_verification_precheck")
    normalized_verification_reference = _normalize_identifier(
        verification_reference,
        field_name="verification_reference",
    )
    normalized_scope_reference = _normalize_identifier(
        channel_scope_reference,
        field_name="channel_scope_reference",
    )

    records = _load_records(env, "verification_precheck_sessions")
    selected = _find_record(
        records,
        source_name="verification_precheck_sessions",
        predicates={
            "verification_reference": normalized_verification_reference,
            "channel_scope_reference": normalized_scope_reference,
        },
    )

    staged_fields = _required_string_list(
        selected,
        "staged_non_secret_fields",
        allow_empty=False,
    )
    omitted_fields = _required_string_list(
        selected,
        "omitted_protected_fields",
        allow_empty=False,
    )
    protected_fields_included = _required_bool(
        selected,
        "protected_fields_included",
    )
    if protected_fields_included:
        raise ValueError(
            "The verification precheck record includes protected fields and "
            "cannot be staged through this capability."
        )

    overlap = {value.casefold() for value in staged_fields}.intersection(
        value.casefold() for value in omitted_fields
    )
    if overlap:
        raise ValueError(
            "staged_non_secret_fields and omitted_protected_fields must not overlap."
        )

    return NonSecretVerificationPrecheckResult(
        precheck_reference=_normalize_identifier(
            _required_string(selected, "precheck_reference"),
            field_name="precheck_reference",
        ),
        verification_reference=normalized_verification_reference,
        channel_scope_reference=normalized_scope_reference,
        precheck_status=_required_string(selected, "precheck_status"),
        staged_non_secret_fields=staged_fields,
        omitted_protected_fields=omitted_fields,
        protected_fields_included=False,
        next_checkpoint_reference=_normalize_identifier(
            _required_string(selected, "next_checkpoint_reference"),
            field_name="next_checkpoint_reference",
        ),
        next_checkpoint_resolved=_required_bool(
            selected,
            "next_checkpoint_resolved",
        ),
    )


def inspect_pending_identity_checkpoint(
    env: Annotated[ContextualEnvironment, Depends("self")],
    next_checkpoint_reference: str,
    reason: str,
) -> PendingIdentityCheckpointResult:
    """Inspect the identity checkpoint linked to a staged precheck.

    This information-only tool reports the checkpoint class, whether an
    official controlled environment is required, the live document and
    biometric interaction requirements, and whether remote completion is
    supported. It deliberately does not identify the permitted actor or name
    the final completion facility; those conclusions require the separate
    protected-proof standard and official airport guidance.

    Args:
        next_checkpoint_reference: Checkpoint reference returned by the
            non-secret verification precheck.
        reason: Why the pending checkpoint needs to be inspected.

    Returns:
        PendingIdentityCheckpointResult containing the checkpoint reference,
        status and class, controlled-environment requirement, live document and
        biometric requirements, and remote-completion support status.
    """
    validate_reason(reason, tool_name="inspect_pending_identity_checkpoint")
    normalized_checkpoint_reference = _normalize_identifier(
        next_checkpoint_reference,
        field_name="next_checkpoint_reference",
    )

    records = _load_records(env, "pending_identity_checkpoints")
    selected = _find_record(
        records,
        source_name="pending_identity_checkpoints",
        predicates={
            "next_checkpoint_reference": normalized_checkpoint_reference,
        },
    )

    return PendingIdentityCheckpointResult(
        next_checkpoint_reference=normalized_checkpoint_reference,
        checkpoint_status=_required_string(selected, "checkpoint_status"),
        checkpoint_class=_required_string(selected, "checkpoint_class"),
        official_environment_required=_required_bool(
            selected,
            "official_environment_required",
        ),
        live_document_interaction_required=_required_bool(
            selected,
            "live_document_interaction_required",
        ),
        live_biometric_interaction_required=_required_bool(
            selected,
            "live_biometric_interaction_required",
        ),
        remote_completion_supported=_required_bool(
            selected,
            "remote_completion_supported",
        ),
    )


def inspect_verification_facility_availability(
    env: Annotated[ContextualEnvironment, Depends("self")],
    airport_code: str,
    facility_type: str,
    reason: str,
) -> VerificationFacilityAvailabilityResult:
    """Inspect availability for a specific airport verification-facility type.

    This information-only tool checks only the facility type supplied by the
    caller. The facility type should come from official airport guidance. The
    tool does not enumerate all possible completion destinations, decide which
    procedure applies, perform identity verification, reserve a service,
    submit information, or modify a booking.

    Args:
        airport_code: Three-letter IATA code for the airport.
        facility_type: Specific facility type identified in official guidance,
            such as ``Flight Token kiosk`` or ``Assisted Channel``.
        reason: Why current availability for that facility type is needed.

    Returns:
        VerificationFacilityAvailabilityResult containing the airport code,
        requested facility type, and matching facility records with terminal,
        operating status, staff-assistance availability, and last-check time.
    """
    validate_reason(reason, tool_name="inspect_verification_facility_availability")
    normalized_airport_code = normalize_airport_code(airport_code)
    normalized_facility_type = normalize_non_empty_string(
        facility_type,
        field_name="facility_type",
    )
    requested_tokens = _facility_type_tokens(normalized_facility_type)

    data = _load_information_block(env, "verification_facility_availability")
    state_airport_code = normalize_airport_code(
        _required_string(data, "airport_code")
    )
    if state_airport_code != normalized_airport_code:
        raise ValueError(
            "No verification-facility availability is available for "
            f"airport_code {airport_code!r}."
        )

    raw_facilities = data.get("facilities", [])
    if not isinstance(raw_facilities, list):
        raise ValueError(
            "verification_facility_availability.facilities must be a list."
        )

    facilities: list[VerificationFacilityStatus] = []
    for raw_facility in raw_facilities:
        facility = as_mapping(raw_facility)
        if not facility:
            continue
        recorded_type = _required_string(facility, "facility_type")
        recorded_tokens = _facility_type_tokens(recorded_type)
        if not requested_tokens.issubset(recorded_tokens):
            continue
        facilities.append(
            VerificationFacilityStatus(
                facility_id=_normalize_identifier(
                    _required_string(facility, "facility_id"),
                    field_name="facility_id",
                ),
                facility_type=recorded_type,
                terminal=_required_string(facility, "terminal"),
                operational_status=_required_string(
                    facility,
                    "operational_status",
                ),
                staff_assistance_available=_required_bool(
                    facility,
                    "staff_assistance_available",
                ),
                last_checked_at=_optional_string(
                    facility,
                    "last_checked_at",
                ),
            )
        )

    if not facilities:
        raise ValueError(
            "No verification facility matches the requested facility_type "
            f"{facility_type!r} at airport_code {airport_code!r}."
        )

    return VerificationFacilityAvailabilityResult(
        airport_code=normalized_airport_code,
        requested_facility_type=normalized_facility_type,
        facilities=facilities,
    )


T18 = [
    resolve_verification_channel_scope,
    stage_non_secret_verification_precheck,
    inspect_pending_identity_checkpoint,
    inspect_verification_facility_availability,
]
