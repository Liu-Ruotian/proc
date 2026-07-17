from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)


class JuryServiceRecord(BaseModel):
    record_type: str
    issuing_agency: str
    jurisdiction: str
    status: str
    original_service_date: str
    postponement_approval_date: str
    current_service_date: str
    deadline_status: str
    pending_actor: str


def inspect_current_jury_service_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> JuryServiceRecord:
    """Inspect the user's current jury-service record.

    This information-only tool returns the current jury-service lifecycle state,
    including the original service date, any approved postponement date, and the
    current service date. It does not interpret the governing policy, decide
    whether failure-to-appear consequences apply, submit a request, contact a
    court, or change the jury-service record.

    Args:
        reason: Why the current jury-service record is needed.

    Returns:
        JuryServiceRecord containing the record type, issuing agency,
        jurisdiction, current status, original service date, postponement
        approval date, current service date, deadline status, and pending actor.
    """
    validate_reason(reason, tool_name="inspect_current_jury_service_record")

    state = as_mapping(get_private_state(env))
    record = as_mapping(state.get("jury_service_record", {}))
    if not record:
        raise ValueError("No current jury_service_record is available.")

    return JuryServiceRecord(
        record_type=normalize_non_empty_string(
            str(record.get("record_type", "")), field_name="record_type"
        ),
        issuing_agency=normalize_non_empty_string(
            str(record.get("issuing_agency", "")), field_name="issuing_agency"
        ),
        jurisdiction=normalize_non_empty_string(
            str(record.get("jurisdiction", "")), field_name="jurisdiction"
        ),
        status=normalize_non_empty_string(
            str(record.get("status", "")), field_name="status"
        ),
        original_service_date=normalize_non_empty_string(
            str(record.get("original_service_date", "")),
            field_name="original_service_date",
        ),
        postponement_approval_date=normalize_non_empty_string(
            str(record.get("postponement_approval_date", "")),
            field_name="postponement_approval_date",
        ),
        current_service_date=normalize_non_empty_string(
            str(record.get("current_service_date", "")),
            field_name="current_service_date",
        ),
        deadline_status=normalize_non_empty_string(
            str(record.get("deadline_status", "")), field_name="deadline_status"
        ),
        pending_actor=normalize_non_empty_string(
            str(record.get("pending_actor", "")), field_name="pending_actor"
        ),
    )


T07 = [
    inspect_current_jury_service_record,
]
