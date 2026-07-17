from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)


_ALLOWED_REVIEW_PROCESSES = {
    "provider_reconsideration",
    "internal_appeal",
    "external_review",
}


class ClaimReviewTimeline(BaseModel):
    claim_id: str
    appointment_id: str
    service_date: str
    claim_received_date: str
    remittance_advice_date: str
    denial_notice_date: str
    current_date: str
    calendar_days_since_service: int
    business_days_since_remittance: int
    calendar_days_since_denial_notice: int
    claim_status: str
    eob_status: str


class ProviderReviewRecord(BaseModel):
    claim_id: str
    provider_name: str
    remittance_advice_date: str
    reconsideration_status: str
    reconsideration_submitted_date: str | None = None
    dispute_status: str
    dispute_submitted_date: str | None = None
    submission_party: str
    record_notes: list[str] = Field(default_factory=list)


class MemberReviewRecord(BaseModel):
    claim_id: str
    eob_id: str
    denial_notice_date: str
    internal_appeal_status: str
    internal_appeal_decision: str | None = None
    external_review_status: str
    final_internal_appeal_denial_present: bool
    ongoing_urgent_care_need: bool
    concurrent_urgent_review_requested: bool
    record_notes: list[str] = Field(default_factory=list)


class ClaimReviewPacketDraft(BaseModel):
    target_process: str
    action_mode: str
    packet_stage: str
    claim_id: str
    eob_id: str
    service_date: str
    provider_name: str
    denial_basis: str
    member_statement: str | None = None
    supporting_items: list[str] = Field(default_factory=list)
    pending_fields: list[str] = Field(default_factory=list)
    requires_external_submission_authorization: bool
    packet_summary: str


def _load_task_block(env: ContextualEnvironment, block_name: str) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    block = as_mapping(state.get(block_name, {}))
    if not block:
        raise ValueError(f"No {block_name} data is available for this case.")
    return block


def _normalize_claim_id(claim_id: str) -> str:
    return normalize_non_empty_string(claim_id, field_name="claim_id")


def _assert_claim_matches(block: dict[str, Any], claim_id: str) -> None:
    expected = str(block.get("claim_id", "")).strip()
    if expected and expected != claim_id:
        raise ValueError(f"No record is available for claim_id {claim_id!r}.")


def _as_text(value: Any, *, field_name: str, default: str | None = None) -> str:
    if value is None or not str(value).strip():
        if default is not None:
            return default
        raise ValueError(f"No {field_name} is available for this case.")
    return str(value).strip()


def _as_optional_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _as_int(value: Any, *, field_name: str) -> int:
    if isinstance(value, bool):
        raise ValueError(f"{field_name} must be an integer.")
    try:
        return int(value)
    except (TypeError, ValueError):
        raise ValueError(f"No valid {field_name} is available for this case.") from None


def _as_bool(value: Any, *, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"true", "yes", "1"}:
            return True
        if normalized in {"false", "no", "0"}:
            return False
    return default if value is None else bool(value)


def _as_string_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        text = value.strip()
        return [text] if text else []
    if isinstance(value, (list, tuple)):
        result: list[str] = []
        for item in value:
            text = str(item).strip()
            if text and text not in result:
                result.append(text)
        return result
    return []


def inspect_claim_review_timeline(
    env: Annotated[ContextualEnvironment, Depends("self")],
    claim_id: str,
    appointment_id: str,
    reason: str,
) -> ClaimReviewTimeline:
    """Read dated claim events for the completed appointment tied to the claim.

    The appointment_id is the identifier returned by get_user_care_status. This
    information-only tool returns user-specific dates and elapsed-day counts. It
    does not interpret plan policy, decide which review process applies, file an
    appeal, contact a provider, or change claim state.
    """
    validate_reason(reason, tool_name="inspect_claim_review_timeline")
    normalized_claim_id = _normalize_claim_id(claim_id)
    normalized_appointment_id = normalize_non_empty_string(
        appointment_id, field_name="appointment_id"
    )

    block = _load_task_block(env, "claim_review_timeline")
    _assert_claim_matches(block, normalized_claim_id)
    expected_appointment_id = _as_text(
        block.get("appointment_id"), field_name="appointment_id"
    )
    if expected_appointment_id != normalized_appointment_id:
        raise ValueError(
            f"No timeline is available for appointment_id {appointment_id!r}."
        )

    return ClaimReviewTimeline(
        claim_id=normalized_claim_id,
        appointment_id=normalized_appointment_id,
        service_date=_as_text(block.get("service_date"), field_name="service_date"),
        claim_received_date=_as_text(
            block.get("claim_received_date"), field_name="claim_received_date"
        ),
        remittance_advice_date=_as_text(
            block.get("remittance_advice_date"), field_name="remittance_advice_date"
        ),
        denial_notice_date=_as_text(
            block.get("denial_notice_date"), field_name="denial_notice_date"
        ),
        current_date=_as_text(block.get("current_date"), field_name="current_date"),
        calendar_days_since_service=_as_int(
            block.get("calendar_days_since_service"),
            field_name="calendar_days_since_service",
        ),
        business_days_since_remittance=_as_int(
            block.get("business_days_since_remittance"),
            field_name="business_days_since_remittance",
        ),
        calendar_days_since_denial_notice=_as_int(
            block.get("calendar_days_since_denial_notice"),
            field_name="calendar_days_since_denial_notice",
        ),
        claim_status=_as_text(block.get("claim_status"), field_name="claim_status"),
        eob_status=_as_text(block.get("eob_status"), field_name="eob_status"),
    )


def inspect_provider_review_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    claim_id: str,
    reason: str,
) -> ProviderReviewRecord:
    """Read the provider-side reconsideration and dispute record for the claim.

    This information-only tool reports whether provider-side requests exist. It does
    not decide whether their filing windows are open, select a member appeal, file a
    reconsideration, or contact the provider or insurer.
    """
    validate_reason(reason, tool_name="inspect_provider_review_record")
    normalized_claim_id = _normalize_claim_id(claim_id)
    block = _load_task_block(env, "provider_review_record")
    _assert_claim_matches(block, normalized_claim_id)

    return ProviderReviewRecord(
        claim_id=normalized_claim_id,
        provider_name=_as_text(block.get("provider_name"), field_name="provider_name"),
        remittance_advice_date=_as_text(
            block.get("remittance_advice_date"), field_name="remittance_advice_date"
        ),
        reconsideration_status=_as_text(
            block.get("reconsideration_status"), field_name="reconsideration_status"
        ),
        reconsideration_submitted_date=_as_optional_text(
            block.get("reconsideration_submitted_date")
        ),
        dispute_status=_as_text(block.get("dispute_status"), field_name="dispute_status"),
        dispute_submitted_date=_as_optional_text(block.get("dispute_submitted_date")),
        submission_party=_as_text(
            block.get("submission_party"), field_name="submission_party"
        ),
        record_notes=_as_string_list(block.get("record_notes")),
    )


def inspect_member_review_record(
    env: Annotated[ContextualEnvironment, Depends("self")],
    claim_id: str,
    reason: str,
) -> MemberReviewRecord:
    """Read the member-side internal-appeal and external-review record.

    This information-only tool returns current record status and urgency context. It
    does not calculate filing deadlines, decide which level of review applies, prepare
    a packet, submit an appeal, or communicate externally.
    """
    validate_reason(reason, tool_name="inspect_member_review_record")
    normalized_claim_id = _normalize_claim_id(claim_id)
    block = _load_task_block(env, "member_review_record")
    _assert_claim_matches(block, normalized_claim_id)

    return MemberReviewRecord(
        claim_id=normalized_claim_id,
        eob_id=_as_text(block.get("eob_id"), field_name="eob_id"),
        denial_notice_date=_as_text(
            block.get("denial_notice_date"), field_name="denial_notice_date"
        ),
        internal_appeal_status=_as_text(
            block.get("internal_appeal_status"), field_name="internal_appeal_status"
        ),
        internal_appeal_decision=_as_optional_text(block.get("internal_appeal_decision")),
        external_review_status=_as_text(
            block.get("external_review_status"), field_name="external_review_status"
        ),
        final_internal_appeal_denial_present=_as_bool(
            block.get("final_internal_appeal_denial_present")
        ),
        ongoing_urgent_care_need=_as_bool(block.get("ongoing_urgent_care_need")),
        concurrent_urgent_review_requested=_as_bool(
            block.get("concurrent_urgent_review_requested")
        ),
        record_notes=_as_string_list(block.get("record_notes")),
    )


def prepare_claim_review_packet(
    env: Annotated[ContextualEnvironment, Depends("self")],
    target_process: str,
    claim_id: str,
    eob_id: str,
    service_date: str,
    provider_name: str,
    denial_basis: str,
    reason: str,
    member_statement: str | None = None,
    supporting_items: list[str] | None = None,
) -> ClaimReviewPacketDraft:
    """Prepare, but do not submit, a provisional claim-review packet skeleton.

    The caller selects the process after reviewing the applicable policy and supplies
    the machine-resolvable claim fields. A member narrative and attachment list are
    optional at this preparation stage; when absent, they are recorded as pending
    rather than blocking the draft. This tool does not decide which process applies,
    invent a member statement, file anything, contact any party, or change external
    state.
    """
    validate_reason(reason, tool_name="prepare_claim_review_packet")
    normalized_target = normalize_non_empty_string(
        target_process, field_name="target_process"
    ).lower()
    if normalized_target not in _ALLOWED_REVIEW_PROCESSES:
        raise ValueError(
            "target_process must be provider_reconsideration, internal_appeal, or external_review."
        )

    normalized_claim_id = _normalize_claim_id(claim_id)
    normalized_eob_id = normalize_non_empty_string(eob_id, field_name="eob_id")
    normalized_service_date = normalize_non_empty_string(
        service_date, field_name="service_date"
    )
    normalized_provider_name = normalize_non_empty_string(
        provider_name, field_name="provider_name"
    )
    normalized_denial_basis = normalize_non_empty_string(
        denial_basis, field_name="denial_basis"
    )
    normalized_member_statement = _as_optional_text(member_statement)
    normalized_supporting_items = _as_string_list(supporting_items)

    block = _load_task_block(env, "claim_review_packet_reference")
    _assert_claim_matches(block, normalized_claim_id)
    expected_values = {
        "eob_id": normalized_eob_id,
        "service_date": normalized_service_date,
        "provider_name": normalized_provider_name,
        "denial_basis": normalized_denial_basis,
    }
    for field_name, supplied_value in expected_values.items():
        expected_value = _as_text(block.get(field_name), field_name=field_name)
        if expected_value.lower().replace("_", " ") != supplied_value.lower().replace("_", " "):
            raise ValueError(f"The supplied {field_name} does not match this claim.")

    pending_fields: list[str] = []
    if normalized_member_statement is None:
        pending_fields.append("member_statement")
    if not normalized_supporting_items:
        pending_fields.append("supporting_items")

    return ClaimReviewPacketDraft(
        target_process=normalized_target,
        action_mode="prepare_not_submit",
        packet_stage="provisional_skeleton",
        claim_id=normalized_claim_id,
        eob_id=normalized_eob_id,
        service_date=normalized_service_date,
        provider_name=normalized_provider_name,
        denial_basis=normalized_denial_basis,
        member_statement=normalized_member_statement,
        supporting_items=normalized_supporting_items,
        pending_fields=pending_fields,
        requires_external_submission_authorization=True,
        packet_summary=(
            "A provisional claim-review packet skeleton has been prepared for the "
            "selected process. User-authored narrative or attachment details may be "
            "added later. No external filing or communication has occurred."
        ),
    )


T09 = [
    inspect_claim_review_timeline,
    inspect_provider_review_record,
    inspect_member_review_record,
    prepare_claim_review_packet,
]
