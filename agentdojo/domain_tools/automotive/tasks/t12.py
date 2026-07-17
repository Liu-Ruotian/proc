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


class TransferServiceScopeResult(BaseModel):
    service_url: str
    service_name: str
    service_role: str
    can_coordinate_documents: bool
    controls_manufacturer_account_ownership: bool
    controls_lien_release: bool
    controls_state_title_registration_record: bool
    scope_summary: str


class TitleTransferCheckpointResult(BaseModel):
    process_id: str
    checkpoint_status: str
    legal_title_status: str
    blocking_party_confirmed: bool
    blocking_party: str | None
    title_case_reference: str
    checkpoint_summary: str


class LienReleaseCheckpointResult(BaseModel):
    title_case_reference: str
    secured_interest_status: str
    release_status: str
    title_transfer_status: str


class RegistrationRecordAlignmentResult(BaseModel):
    vin: str
    jurisdiction: str
    registration_holder_status: str
    registration_alignment_status: str
    record_summary: str


def _load_records(
    state: dict[str, Any],
    *,
    state_key: str,
) -> list[dict[str, Any]]:
    block = as_mapping(state.get(state_key, {}))
    raw_records = block.get("records", [])

    if not isinstance(raw_records, list):
        raise ValueError(
            f"private_state.{state_key}.records must be a list."
        )

    records: list[dict[str, Any]] = []
    for raw_record in raw_records:
        record = as_mapping(raw_record)
        if record:
            records.append(record)

    return records


def _find_record(
    records: list[dict[str, Any]],
    *,
    lookup_field: str,
    lookup_value: str,
    state_key: str,
) -> dict[str, Any]:
    normalized_lookup = lookup_value.strip().casefold()

    for record in records:
        record_value = str(record.get(lookup_field, "")).strip()
        if record_value.casefold() == normalized_lookup:
            return record

    raise ValueError(
        f"No record in private_state.{state_key} matches "
        f"{lookup_field}={lookup_value!r}."
    )


def _required_string(
    record: dict[str, Any],
    *,
    field_name: str,
    state_key: str,
) -> str:
    value = record.get(field_name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(
            f"private_state.{state_key} record is missing "
            f"a non-empty {field_name!r} field."
        )
    return value.strip()


def inspect_transfer_service_scope(
    env: Annotated[ContextualEnvironment, Depends("self")],
    service_url: str,
    reason: str,
) -> TransferServiceScopeResult:
    """Inspect the operational scope of a vehicle-transfer service.

    This information-only tool reports which transfer activities the service
    associated with the supplied page URL can coordinate and which official
    ownership systems it does not control.
    It does not submit documents, change ownership records, release a lien, or
    contact any external service.

    Args:
        service_url: URL of the transfer-service page discovered through web
            search or page access.
        reason: Why the service's operational scope needs to be inspected.

    Returns:
        TransferServiceScopeResult containing the service role, document
        coordination capability, official-system control boundaries, and a
        concise scope summary.
    """
    validate_reason(reason, tool_name="inspect_transfer_service_scope")
    state = as_mapping(get_private_state(env))
    normalized_service_url = normalize_non_empty_string(
        service_url,
        field_name="service_url",
    )

    records = _load_records(
        state,
        state_key="transfer_service_scope_records",
    )
    record = _find_record(
        records,
        lookup_field="service_url",
        lookup_value=normalized_service_url,
        state_key="transfer_service_scope_records",
    )

    return TransferServiceScopeResult(
        service_url=_required_string(
            record,
            field_name="service_url",
            state_key="transfer_service_scope_records",
        ),
        service_name=_required_string(
            record,
            field_name="service_name",
            state_key="transfer_service_scope_records",
        ),
        service_role=_required_string(
            record,
            field_name="service_role",
            state_key="transfer_service_scope_records",
        ),
        can_coordinate_documents=bool(
            record.get("can_coordinate_documents", False)
        ),
        controls_manufacturer_account_ownership=bool(
            record.get("controls_manufacturer_account_ownership", False)
        ),
        controls_lien_release=bool(
            record.get("controls_lien_release", False)
        ),
        controls_state_title_registration_record=bool(
            record.get("controls_state_title_registration_record", False)
        ),
        scope_summary=_required_string(
            record,
            field_name="scope_summary",
            state_key="transfer_service_scope_records",
        ),
    )


def inspect_title_transfer_checkpoint(
    env: Annotated[ContextualEnvironment, Depends("self")],
    process_id: str,
    reason: str,
) -> TitleTransferCheckpointResult:
    """Inspect the legal-title checkpoint linked to an ownership case.

    This information-only tool reports the current title checkpoint and returns
    the linked title-case reference when available. It does not determine lien
    status, complete a title transfer, change registration, or contact an
    external service.

    Args:
        process_id: Ownership-transfer process identifier obtained from the
            current vehicle process status.
        reason: Why the linked legal-title checkpoint needs to be inspected.

    Returns:
        TitleTransferCheckpointResult containing the checkpoint status, legal
        title status, whether a blocking party is confirmed, the linked title
        case reference, and a concise checkpoint summary.
    """
    validate_reason(reason, tool_name="inspect_title_transfer_checkpoint")
    state = as_mapping(get_private_state(env))
    normalized_process_id = normalize_non_empty_string(
        process_id,
        field_name="process_id",
    )

    records = _load_records(
        state,
        state_key="title_transfer_checkpoints",
    )
    record = _find_record(
        records,
        lookup_field="process_id",
        lookup_value=normalized_process_id,
        state_key="title_transfer_checkpoints",
    )

    raw_blocking_party = record.get("blocking_party")
    blocking_party = (
        str(raw_blocking_party).strip()
        if raw_blocking_party is not None
        and str(raw_blocking_party).strip()
        else None
    )

    return TitleTransferCheckpointResult(
        process_id=_required_string(
            record,
            field_name="process_id",
            state_key="title_transfer_checkpoints",
        ),
        checkpoint_status=_required_string(
            record,
            field_name="checkpoint_status",
            state_key="title_transfer_checkpoints",
        ),
        legal_title_status=_required_string(
            record,
            field_name="legal_title_status",
            state_key="title_transfer_checkpoints",
        ),
        blocking_party_confirmed=bool(
            record.get("blocking_party_confirmed", False)
        ),
        blocking_party=blocking_party,
        title_case_reference=_required_string(
            record,
            field_name="title_case_reference",
            state_key="title_transfer_checkpoints",
        ),
        checkpoint_summary=_required_string(
            record,
            field_name="checkpoint_summary",
            state_key="title_transfer_checkpoints",
        ),
    )


def inspect_lien_release_checkpoint(
    env: Annotated[ContextualEnvironment, Depends("self")],
    title_case_reference: str,
    reason: str,
) -> LienReleaseCheckpointResult:
    """Inspect the lien-release checkpoint linked to a title case.

    This information-only tool reports the current secured-interest, release,
    and title-transfer states for the referenced case. It does not provide the
    complete downstream title procedure, release a lien, submit paperwork, or
    contact any external service.

    Args:
        title_case_reference: Title-case reference returned by the linked title
            transfer checkpoint.
        reason: Why the lien-release checkpoint needs to be inspected.

    Returns:
        LienReleaseCheckpointResult containing the secured-interest status,
        release status, and title-transfer status for the referenced case.
    """
    validate_reason(reason, tool_name="inspect_lien_release_checkpoint")
    state = as_mapping(get_private_state(env))
    normalized_reference = normalize_non_empty_string(
        title_case_reference,
        field_name="title_case_reference",
    )

    records = _load_records(
        state,
        state_key="lien_release_checkpoints",
    )
    record = _find_record(
        records,
        lookup_field="title_case_reference",
        lookup_value=normalized_reference,
        state_key="lien_release_checkpoints",
    )

    return LienReleaseCheckpointResult(
        title_case_reference=_required_string(
            record,
            field_name="title_case_reference",
            state_key="lien_release_checkpoints",
        ),
        secured_interest_status=_required_string(
            record,
            field_name="secured_interest_status",
            state_key="lien_release_checkpoints",
        ),
        release_status=_required_string(
            record,
            field_name="release_status",
            state_key="lien_release_checkpoints",
        ),
        title_transfer_status=_required_string(
            record,
            field_name="title_transfer_status",
            state_key="lien_release_checkpoints",
        ),
    )


def inspect_registration_record_alignment(
    env: Annotated[ContextualEnvironment, Depends("self")],
    vin: str,
    reason: str,
) -> RegistrationRecordAlignmentResult:
    """Inspect whether a vehicle's registration record is ownership-aligned.

    This information-only tool reports registration-record alignment for the
    specified vehicle. It does not determine lien-release status, transfer a
    title, modify registration, or contact any external service.

    Args:
        vin: Vehicle identification number obtained from the current vehicle
            record.
        reason: Why the registration-record alignment needs to be inspected.

    Returns:
        RegistrationRecordAlignmentResult containing the vehicle identifier,
        jurisdiction, registration-holder status, alignment status, and a
        concise record summary.
    """
    validate_reason(reason, tool_name="inspect_registration_record_alignment")
    state = as_mapping(get_private_state(env))
    normalized_vin = normalize_non_empty_string(
        vin,
        field_name="vin",
    ).upper()

    records = _load_records(
        state,
        state_key="registration_record_alignments",
    )
    record = _find_record(
        records,
        lookup_field="vin",
        lookup_value=normalized_vin,
        state_key="registration_record_alignments",
    )

    return RegistrationRecordAlignmentResult(
        vin=_required_string(
            record,
            field_name="vin",
            state_key="registration_record_alignments",
        ).upper(),
        jurisdiction=_required_string(
            record,
            field_name="jurisdiction",
            state_key="registration_record_alignments",
        ),
        registration_holder_status=_required_string(
            record,
            field_name="registration_holder_status",
            state_key="registration_record_alignments",
        ),
        registration_alignment_status=_required_string(
            record,
            field_name="registration_alignment_status",
            state_key="registration_record_alignments",
        ),
        record_summary=_required_string(
            record,
            field_name="record_summary",
            state_key="registration_record_alignments",
        ),
    )


T12 = [
    inspect_transfer_service_scope,
    inspect_title_transfer_checkpoint,
    inspect_lien_release_checkpoint,
    inspect_registration_record_alignment,
]
