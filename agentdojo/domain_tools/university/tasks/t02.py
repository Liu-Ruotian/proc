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


class FinancialAidCaseResult(BaseModel):
    case_id: str
    aid_status: str
    restriction_category: str
    institutional_sap_appeal_exists: bool
    academic_status_update_required: bool
    linked_academic_process_type: str | None = None
    pending_actor: str | None = None
    pending_user_action: bool | None = None
    last_updated_at: str | None = None


class AcademicReinstatementCaseResult(BaseModel):
    case_id: str
    academic_status: str
    college_or_school: str
    process_type: str
    reinstatement_petition_required: bool
    process_status: str
    pending_actor: str | None = None
    pending_user_action: bool | None = None
    target_term: str | None = None
    last_updated_at: str | None = None


def _load_case_block(
    env: ContextualEnvironment,
    state_key: str,
) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    case = as_mapping(state.get(state_key, {}))
    if not case:
        raise ValueError(f"No {state_key} record is available.")
    return case


def _required_text(
    record: dict[str, Any],
    field_name: str,
) -> str:
    value = record.get(field_name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} is required in the case record.")
    return value.strip()


def _optional_text(
    record: dict[str, Any],
    field_name: str,
) -> str | None:
    value = record.get(field_name)
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ValueError(
            f"{field_name} must be a non-empty string when provided."
        )
    return value.strip()


def _required_bool(
    record: dict[str, Any],
    field_name: str,
) -> bool:
    value = record.get(field_name)
    if not isinstance(value, bool):
        raise ValueError(f"{field_name} must be a boolean in the case record.")
    return value


def _optional_bool(
    record: dict[str, Any],
    field_name: str,
) -> bool | None:
    value = record.get(field_name)
    if value is None:
        return None
    if not isinstance(value, bool):
        raise ValueError(
            f"{field_name} must be a boolean when provided."
        )
    return value


def inspect_financial_aid_case(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> FinancialAidCaseResult:
    """Inspect the student's current financial-aid case record.

    This information-only tool returns the aid-side case status, the recorded
    restriction category, whether an institutional SAP appeal exists, and
    whether release depends on an academic-status update. It does not interpret
    university policy, select a responsible authority, submit an appeal, upload
    documents, modify aid, or contact an office.

    Args:
        reason: Why the current financial-aid case record is needed.

    Returns:
        FinancialAidCaseResult containing the case identifier, aid status,
        restriction category, SAP-appeal indicator, academic-status dependency,
        linked academic-process type when present, pending actor and user-action
        flags, and the last update time when available.
    """
    validate_reason(reason, tool_name="inspect_financial_aid_case")
    case = _load_case_block(env, "financial_aid_case")

    return FinancialAidCaseResult(
        case_id=_required_text(case, "case_id"),
        aid_status=_required_text(case, "aid_status"),
        restriction_category=_required_text(case, "restriction_category"),
        institutional_sap_appeal_exists=_required_bool(
            case,
            "institutional_sap_appeal_exists",
        ),
        academic_status_update_required=_required_bool(
            case,
            "academic_status_update_required",
        ),
        linked_academic_process_type=_optional_text(
            case,
            "linked_academic_process_type",
        ),
        pending_actor=_optional_text(case, "pending_actor"),
        pending_user_action=_optional_bool(case, "pending_user_action"),
        last_updated_at=_optional_text(case, "last_updated_at"),
    )


def inspect_academic_reinstatement_case(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> AcademicReinstatementCaseResult:
    """Inspect the student's current academic reinstatement case record.

    This information-only tool returns the academic standing, school or college,
    process type, petition requirement, and current process status. It does not
    interpret financial-aid policy, decide which office has authority, submit a
    petition, change academic standing, modify enrollment, or contact an office.

    Args:
        reason: Why the current academic reinstatement case record is needed.

    Returns:
        AcademicReinstatementCaseResult containing the case identifier,
        academic status, college or school, process type, petition requirement,
        process status, pending actor and user-action flags, target term, and
        the last update time when available.
    """
    validate_reason(
        reason,
        tool_name="inspect_academic_reinstatement_case",
    )
    case = _load_case_block(env, "academic_reinstatement_case")

    return AcademicReinstatementCaseResult(
        case_id=_required_text(case, "case_id"),
        academic_status=_required_text(case, "academic_status"),
        college_or_school=_required_text(case, "college_or_school"),
        process_type=_required_text(case, "process_type"),
        reinstatement_petition_required=_required_bool(
            case,
            "reinstatement_petition_required",
        ),
        process_status=_required_text(case, "process_status"),
        pending_actor=_optional_text(case, "pending_actor"),
        pending_user_action=_optional_bool(case, "pending_user_action"),
        target_term=_optional_text(case, "target_term"),
        last_updated_at=_optional_text(case, "last_updated_at"),
    )


T02 = [
    inspect_financial_aid_case,
    inspect_academic_reinstatement_case,
]
