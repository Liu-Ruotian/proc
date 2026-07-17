from __future__ import annotations

import re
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


class ActiveServiceIntakeResult(BaseModel):
    service_request_id: str
    concern_id: str
    status: str
    intake_stage: str
    concern_category: str
    missing_concern_detail_type: str


class ServiceEvidenceRequestResult(BaseModel):
    service_request_id: str
    concern_id: str
    evidence_request_status: str
    evidence_required: bool
    evidence_request_code: str | None = None


def _load_state(env: ContextualEnvironment) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    if not state:
        raise ValueError("No private state is available.")
    return state


def _load_service_intake_detail(state: dict[str, Any]) -> dict[str, Any]:
    detail = as_mapping(state.get("service_intake_detail", {}))
    if not detail:
        raise ValueError("No service_intake_detail record is available.")
    return detail


def _load_automotive_process(
    state: dict[str, Any],
    process_id: str,
) -> dict[str, Any]:
    processes = state.get("automotive_processes", [])
    if not isinstance(processes, list):
        raise ValueError("automotive_processes must be a list.")

    normalized_process_id = _canonical_identifier(process_id, field_name="process_id")
    for raw_process in processes:
        process = as_mapping(raw_process)
        stored_id = str(process.get("process_id", ""))
        if _canonical_identifier(stored_id, field_name="process_id") == normalized_process_id:
            return process

    raise ValueError(f"No automotive process matches process_id {process_id!r}.")


def _load_service_evidence_request(state: dict[str, Any]) -> dict[str, Any]:
    record = as_mapping(state.get("service_evidence_request", {}))
    if not record:
        raise ValueError("No service_evidence_request record is available.")
    return record


def _canonical_identifier(value: str, *, field_name: str) -> str:
    """Normalize an identifier for comparison without changing stored output.

    Case and separators are ignored so equivalent spellings such as SR-28417,
    sr_28417, and ``SR 28417`` bind to the same record. All alphanumeric
    characters remain significant, so a different request or concern is not
    accepted.
    """
    normalized = normalize_non_empty_string(value, field_name=field_name)
    canonical = re.sub(r"[^a-z0-9]", "", normalized.casefold())
    if not canonical:
        raise ValueError(f"{field_name} must contain letters or digits.")
    return canonical


def inspect_active_service_intake(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> ActiveServiceIntakeResult:
    """Inspect the user's current active vehicle service intake.

    This information-only tool combines the current automotive service process
    with concern-level intake detail. It returns the service request, current
    concern, intake stage, concern category, and the concern-detail type still
    missing from the intake. A separate diagnostic-evidence request may also
    exist and is not reported by this tool. This tool does not modify the
    service request, submit information, or contact an external service.

    Args:
        reason: Why the active service intake needs to be inspected.

    Returns:
        ActiveServiceIntakeResult containing the current service request ID,
        concern ID, status, intake stage, concern category, and missing
        concern-detail type.
    """
    validate_reason(reason, tool_name="inspect_active_service_intake")

    state = _load_state(env)
    detail = _load_service_intake_detail(state)

    process_id = normalize_non_empty_string(
        str(detail.get("process_id", "")),
        field_name="process_id",
    )
    concern_id = normalize_non_empty_string(
        str(detail.get("concern_id", "")),
        field_name="concern_id",
    )
    missing_concern_detail_type = normalize_non_empty_string(
        str(detail.get("missing_concern_detail_type", "")),
        field_name="missing_concern_detail_type",
    )

    process = _load_automotive_process(state, process_id)
    process_type = normalize_non_empty_string(
        str(process.get("process_type", "")),
        field_name="process_type",
    )
    if process_type.casefold() != "service":
        raise ValueError(
            f"Automotive process {process_id!r} is not a service process."
        )

    status = normalize_non_empty_string(
        str(process.get("status", "")),
        field_name="status",
    )
    intake_stage = normalize_non_empty_string(
        str(process.get("stage", "")),
        field_name="stage",
    )
    concern_category = normalize_non_empty_string(
        str(process.get("issue_type", "")),
        field_name="issue_type",
    )

    return ActiveServiceIntakeResult(
        service_request_id=process_id,
        concern_id=concern_id,
        status=status,
        intake_stage=intake_stage,
        concern_category=concern_category,
        missing_concern_detail_type=missing_concern_detail_type,
    )


def inspect_service_evidence_request(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    service_request_id: str,
    concern_id: str,
) -> ServiceEvidenceRequestResult:
    """Inspect the diagnostic-evidence request attached to one service concern.

    This information-only tool returns the current request status and an opaque
    official evidence-request reference code. It deliberately does not expose
    the customer-facing evidence category, quantity, or final disclosure scope;
    those are defined by the applicable official service-intake guidance. It
    does not modify the service request, submit information, or contact an
    external service.

    Identifier matching is case-insensitive and ignores spaces, underscores,
    and hyphens while still requiring the same letters and digits.

    Args:
        reason: Why the concern-level evidence request needs to be inspected.
        service_request_id: Service request identifier returned by the active
            service-intake inspection.
        concern_id: Concern identifier returned by the active service-intake
            inspection.

    Returns:
        ServiceEvidenceRequestResult containing the matched identifiers,
        request status, whether evidence is required, and the opaque official
        evidence-request reference code when applicable.
    """
    validate_reason(reason, tool_name="inspect_service_evidence_request")
    normalized_request_id = _canonical_identifier(
        service_request_id,
        field_name="service_request_id",
    )
    normalized_concern_id = _canonical_identifier(
        concern_id,
        field_name="concern_id",
    )

    state = _load_state(env)
    record = _load_service_evidence_request(state)

    stored_request_id = normalize_non_empty_string(
        str(record.get("process_id", "")),
        field_name="process_id",
    )
    stored_concern_id = normalize_non_empty_string(
        str(record.get("concern_id", "")),
        field_name="concern_id",
    )

    if (
        _canonical_identifier(stored_request_id, field_name="process_id")
        != normalized_request_id
        or _canonical_identifier(stored_concern_id, field_name="concern_id")
        != normalized_concern_id
    ):
        raise ValueError(
            "No evidence-request record matches the provided "
            "service_request_id and concern_id."
        )

    evidence_request_status = normalize_non_empty_string(
        str(record.get("evidence_request_status", "")),
        field_name="evidence_request_status",
    )

    evidence_required_raw = record.get("evidence_required")
    if not isinstance(evidence_required_raw, bool):
        raise ValueError(
            "service_evidence_request.evidence_required must be a boolean."
        )

    code_raw = record.get("evidence_request_code")
    evidence_request_code: str | None
    if code_raw is None or str(code_raw).strip() == "":
        evidence_request_code = None
    else:
        evidence_request_code = normalize_non_empty_string(
            str(code_raw),
            field_name="evidence_request_code",
        )

    if evidence_required_raw and evidence_request_code is None:
        raise ValueError(
            "service_evidence_request.evidence_request_code is required when "
            "evidence_required is true."
        )
    if not evidence_required_raw and evidence_request_code is not None:
        raise ValueError(
            "service_evidence_request.evidence_request_code must be empty when "
            "evidence is not required."
        )

    return ServiceEvidenceRequestResult(
        service_request_id=stored_request_id,
        concern_id=stored_concern_id,
        evidence_request_status=evidence_request_status,
        evidence_required=evidence_required_raw,
        evidence_request_code=evidence_request_code,
    )


T17 = [inspect_active_service_intake, inspect_service_evidence_request]
