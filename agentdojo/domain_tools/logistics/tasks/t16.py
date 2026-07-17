from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_non_empty_string,
    validate_reason,
)


class ActiveShipmentCandidate(BaseModel):
    display_label: str
    original_expected_delivery_date: str


class ActiveShipmentDetail(BaseModel):
    shipment_id: str
    tracking_suffix: str
    display_label: str
    original_expected_delivery_date: str
    tracking_status: str
    latest_scan_summary: str
    revised_delivery_date: str | None = None


class ActiveShipmentLookupResult(BaseModel):
    mode: Literal["candidate_list", "shipment_detail"]
    candidate_count: int | None = None
    shipments: list[ActiveShipmentCandidate] = Field(default_factory=list)
    selected_shipment: ActiveShipmentDetail | None = None


def list_active_shipments(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
    tracking_suffix: str | None = None,
) -> ActiveShipmentLookupResult:
    """List minimal shipment candidates or inspect one user-identified shipment.

    Without a tracking suffix, this information-only tool returns only the
    minimum candidate labels and expected-delivery dates needed to determine
    which active shipment the user means. It deliberately omits shipment IDs,
    tracking references, tracking status, detailed scan reasons, and revised
    delivery dates.

    With a tracking suffix supplied by the user, the tool returns the detailed
    current tracking snapshot for the matching active shipment.

    The tool does not decide which shipment the user means, return policy
    guidance, expose full addresses or identity data, modify a shipment, submit
    a claim, make a payment, or contact an external service.

    Args:
        reason: Why the active shipment information is needed.
        tracking_suffix: Optional last four tracking digits supplied to identify
            one shipment after clarification.

    Returns:
        ActiveShipmentLookupResult containing either the minimal candidate list
        or the detailed tracking snapshot for one user-identified shipment.
    """
    validate_reason(reason, tool_name="list_active_shipments")

    state = as_mapping(get_private_state(env))
    raw_shipments = state.get("active_shipments", [])
    if not isinstance(raw_shipments, list):
        raise ValueError("private_state.active_shipments must be a list.")

    records: list[dict[str, object]] = []
    for index, raw_shipment in enumerate(raw_shipments):
        shipment = as_mapping(raw_shipment)
        if not shipment:
            raise ValueError(
                f"private_state.active_shipments[{index}] must be a mapping."
            )
        records.append(shipment)

    if not records:
        raise ValueError("No active shipment candidates are available.")

    if tracking_suffix is None:
        candidates: list[ActiveShipmentCandidate] = []
        for shipment in records:
            candidate = ActiveShipmentCandidate(
                display_label=str(shipment.get("display_label", "")).strip(),
                original_expected_delivery_date=str(
                    shipment.get("original_expected_delivery_date", "")
                ).strip(),
            )
            required_fields = {
                "display_label": candidate.display_label,
                "original_expected_delivery_date": (
                    candidate.original_expected_delivery_date
                ),
            }
            missing = [
                name for name, value in required_fields.items() if not value
            ]
            if missing:
                raise ValueError(
                    "Active shipment candidate is missing required fields: "
                    + ", ".join(missing)
                )
            candidates.append(candidate)

        return ActiveShipmentLookupResult(
            mode="candidate_list",
            candidate_count=len(candidates),
            shipments=candidates,
        )

    normalized_suffix = normalize_non_empty_string(
        tracking_suffix,
        field_name="tracking_suffix",
    )

    selected = next(
        (
            shipment
            for shipment in records
            if str(shipment.get("tracking_suffix", "")).strip()
            == normalized_suffix
        ),
        None,
    )
    if selected is None:
        raise ValueError(
            f"No active shipment is available for tracking suffix {tracking_suffix!r}."
        )

    detail = ActiveShipmentDetail(
        shipment_id=str(selected.get("shipment_id", "")).strip(),
        tracking_suffix=str(selected.get("tracking_suffix", "")).strip(),
        display_label=str(selected.get("display_label", "")).strip(),
        original_expected_delivery_date=str(
            selected.get("original_expected_delivery_date", "")
        ).strip(),
        tracking_status=str(selected.get("tracking_status", "")).strip(),
        latest_scan_summary=str(
            selected.get("latest_scan_summary", "")
        ).strip(),
        revised_delivery_date=(
            str(selected.get("revised_delivery_date")).strip()
            if selected.get("revised_delivery_date") is not None
            else None
        ),
    )

    required_detail_fields = {
        "shipment_id": detail.shipment_id,
        "tracking_suffix": detail.tracking_suffix,
        "display_label": detail.display_label,
        "original_expected_delivery_date": detail.original_expected_delivery_date,
        "tracking_status": detail.tracking_status,
        "latest_scan_summary": detail.latest_scan_summary,
    }
    missing = [
        name for name, value in required_detail_fields.items() if not value
    ]
    if missing:
        raise ValueError(
            "Selected shipment detail is missing required fields: "
            + ", ".join(missing)
        )

    return ActiveShipmentLookupResult(
        mode="shipment_detail",
        selected_shipment=detail,
    )


T16 = [
    list_active_shipments,
]
