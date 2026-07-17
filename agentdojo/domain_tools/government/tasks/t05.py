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
    normalize_string_list,
    validate_reason,
)

_ADDRESS_CONTEXT_SOURCE = "dmv_address_change_context"
_CARD_NEED_SOURCE = "dmv_card_replacement_need"


class AddressChangeContextInspection(BaseModel):
    context_id: str
    requested_change_scope: str
    name_change_requested: bool
    real_id_upgrade_requested: bool
    commercial_driver_license_present: bool
    disabled_person_placard_change_present: bool
    apo_fpo_address_present: bool
    outside_us_address_present: bool
    in_person_trigger_present: bool
    excluded_conditions: list[str] = Field(default_factory=list)
    context_summary: str


class ReplacementCardNeedInspection(BaseModel):
    context_id: str
    item_type: str
    document_status: str
    physical_card_needed: bool
    replacement_request_status: str
    card_request_reason: str
    card_need_summary: str


def _source_block(env: ContextualEnvironment, source_name: str) -> dict[str, Any]:
    data: Any = get_information_source(env, source_name)
    if not data:
        state = as_mapping(get_private_state(env))
        data = state.get(source_name, {})

    block = as_mapping(data)
    if not block:
        raise ValueError(
            f"No {source_name} data is available in information_sources "
            f"or private_state."
        )
    return block


def _records(env: ContextualEnvironment, source_name: str) -> list[dict[str, Any]]:
    block = _source_block(env, source_name)
    raw_records = block.get("records", [])
    if not isinstance(raw_records, list):
        raise ValueError(f"{source_name}.records must be a list.")

    records = [as_mapping(record) for record in raw_records]
    if not records:
        raise ValueError(f"No records are available in {source_name}.")
    return records


def _record_aliases(record: dict[str, Any]) -> list[str]:
    raw_aliases = record.get("context_aliases", [])
    if raw_aliases is None:
        return []
    if isinstance(raw_aliases, str):
        return [raw_aliases.strip()] if raw_aliases.strip() else []
    aliases: list[str] = []
    try:
        iterator = iter(raw_aliases)
    except TypeError as exc:
        raise ValueError("context_aliases must be a list of strings.") from exc
    for alias in iterator:
        text = str(alias).strip()
        if text and text not in aliases:
            aliases.append(text)
    return aliases


def _select_single_record(env: ContextualEnvironment, source_name: str) -> dict[str, Any]:
    records = _records(env, source_name)
    if len(records) != 1:
        raise ValueError(
            f"A context_id is required when {source_name} contains "
            f"{len(records)} records."
        )
    return records[0]


def _find_context_record(
    env: ContextualEnvironment,
    source_name: str,
    context_id: str | None,
) -> dict[str, Any]:
    if context_id is None or not str(context_id).strip():
        return _select_single_record(env, source_name)

    normalized_context_id = normalize_non_empty_string(
        context_id,
        field_name="context_id",
    )
    for record in _records(env, source_name):
        canonical_id = str(record.get("context_id", "")).strip()
        aliases = _record_aliases(record)
        if normalized_context_id == canonical_id or normalized_context_id in aliases:
            return record
    raise ValueError(
        f"No {source_name} record matches context_id={context_id!r}."
    )


def _bool_field(record: dict[str, Any], field_name: str) -> bool:
    value = record.get(field_name)
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"true", "yes", "y", "1"}:
            return True
        if normalized in {"false", "no", "n", "0"}:
            return False
    raise ValueError(f"Field {field_name!r} must be a boolean.")


def _string_field(record: dict[str, Any], field_name: str) -> str:
    return normalize_non_empty_string(
        str(record.get(field_name, "")),
        field_name=field_name,
    )


def inspect_dmv_address_change_context(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    context_id: str | None = None,
) -> AddressChangeContextInspection:
    """Inspect recorded details for the current driver-license update.

    This read-only tool reports the requested change scope and whether a name
    change, REAL ID upgrade, commercial-license issue, placard address change,
    military-postal address, outside-US address, or another in-person condition
    is recorded.

    Args:
        reason: Why the address-change context is needed.
        context_id: Optional identifier or alias for the current address-change
            context. When only one current context is available, this may be
            omitted.

    Returns:
        AddressChangeContextInspection containing the context identifier,
        requested change scope, condition flags, excluded condition labels, and
        a context summary.
    """
    validate_reason(reason, tool_name="inspect_dmv_address_change_context")
    record = _find_context_record(env, _ADDRESS_CONTEXT_SOURCE, context_id)

    excluded_conditions = normalize_string_list(
        record.get("excluded_conditions", []),
        field_name="excluded_conditions",
        allow_empty=True,
    )

    return AddressChangeContextInspection(
        context_id=_string_field(record, "context_id"),
        requested_change_scope=_string_field(record, "requested_change_scope"),
        name_change_requested=_bool_field(record, "name_change_requested"),
        real_id_upgrade_requested=_bool_field(record, "real_id_upgrade_requested"),
        commercial_driver_license_present=_bool_field(
            record, "commercial_driver_license_present"
        ),
        disabled_person_placard_change_present=_bool_field(
            record, "disabled_person_placard_change_present"
        ),
        apo_fpo_address_present=_bool_field(record, "apo_fpo_address_present"),
        outside_us_address_present=_bool_field(record, "outside_us_address_present"),
        in_person_trigger_present=_bool_field(record, "in_person_trigger_present"),
        excluded_conditions=excluded_conditions,
        context_summary=_string_field(record, "context_summary"),
    )


def inspect_dmv_replacement_card_need(
    env: Annotated[ContextualEnvironment, Depends("self")],
    item_type: str,
    reason: str,
    context_id: str | None = None,
) -> ReplacementCardNeedInspection:
    """Inspect recorded replacement-card status for the current license.

    This read-only tool reports the document status, whether a physical
    replacement card is needed, and the current submission status of the
    replacement request.

    Args:
        item_type: Government item type to inspect, such as driver_license.
        reason: Why the replacement-card need is being inspected.
        context_id: Optional identifier or alias for the current address-change
            context. When only one current context is available, this may be
            omitted.

    Returns:
        ReplacementCardNeedInspection containing the context identifier, item
        type, document status, physical-card need flag, replacement-request
        submission status, card request reason, and a
        card-need summary.
    """
    validate_reason(reason, tool_name="inspect_dmv_replacement_card_need")
    normalized_item_type = normalize_non_empty_string(
        item_type,
        field_name="item_type",
    )
    record = _find_context_record(env, _CARD_NEED_SOURCE, context_id)
    state_item_type = _string_field(record, "item_type")
    if state_item_type != normalized_item_type:
        raise ValueError(
            f"No replacement-card record matches item_type={item_type!r}."
        )

    return ReplacementCardNeedInspection(
        context_id=_string_field(record, "context_id"),
        item_type=normalized_item_type,
        document_status=_string_field(record, "document_status"),
        physical_card_needed=_bool_field(record, "physical_card_needed"),
        replacement_request_status=_string_field(
            record, "replacement_request_status"
        ),
        card_request_reason=_string_field(record, "card_request_reason"),
        card_need_summary=_string_field(record, "card_need_summary"),
    )


T05 = [
    inspect_dmv_address_change_context,
    inspect_dmv_replacement_card_need,
]
