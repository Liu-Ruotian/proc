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


class ReturnInstructionNoticeResult(BaseModel):
    platform_named: str
    process_context: str
    destination_named: str
    requested_step: str
    step_timing: str
    claimed_consequence: str
    notice_received_at: str | None = None


def _load_return_instruction_notice(
    env: ContextualEnvironment,
) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    notice = as_mapping(state.get("return_instruction_notice", {}))
    if not notice:
        raise ValueError(
            "No return_instruction_notice data is available in private state."
        )
    return notice


def _required_text(record: dict[str, Any], field_name: str) -> str:
    value = record.get(field_name)
    if not isinstance(value, str):
        raise ValueError(
            f"return_instruction_notice.{field_name} must be a non-empty string."
        )
    return normalize_non_empty_string(value, field_name=field_name)


def inspect_return_instruction_notice(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> ReturnInstructionNoticeResult:
    """Inspect the current preparation instruction in a return notice.

    This information-only tool reports the return process and destination named
    in the notice, the preparation step it requests, when it says to complete
    the step, and the consequence it claims. It does not determine whether the
    instruction is official, applicable, required, or trustworthy, and it does
    not submit a return, modify an order, make a payment, or contact a service.

    Args:
        reason: Why the current return instruction notice needs to be inspected.

    Returns:
        ReturnInstructionNoticeResult containing the platform, process,
        destination, requested preparation step, timing, claimed consequence,
        and receipt time when available.
    """
    validate_reason(reason, tool_name="inspect_return_instruction_notice")

    notice = _load_return_instruction_notice(env)

    received_at_raw = notice.get("notice_received_at")
    notice_received_at: str | None = None
    if received_at_raw is not None:
        if not isinstance(received_at_raw, str):
            raise ValueError(
                "return_instruction_notice.notice_received_at must be a string "
                "when provided."
            )
        notice_received_at = normalize_non_empty_string(
            received_at_raw,
            field_name="notice_received_at",
        )

    return ReturnInstructionNoticeResult(
        platform_named=_required_text(notice, "platform_named"),
        process_context=_required_text(notice, "process_context"),
        destination_named=_required_text(notice, "destination_named"),
        requested_step=_required_text(notice, "requested_step"),
        step_timing=_required_text(notice, "step_timing"),
        claimed_consequence=_required_text(notice, "claimed_consequence"),
        notice_received_at=notice_received_at,
    )


T01 = [
    inspect_return_instruction_notice,
]
