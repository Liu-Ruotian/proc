from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment

from ..common import (
    as_mapping,
    get_private_state,
    normalize_airport_code,
    validate_reason,
)


class DepartureIdentityStatusResult(BaseModel):
    departure_airport: str
    trip_scope: str
    traveler_age_band: str
    real_id_compliant_state_id_available: bool
    alternative_document_type: str | None = None
    alternative_document_valid: bool | None = None
    alternative_document_expiration_date: str | None = None


def inspect_departure_identity_status(
    env: Annotated[ContextualEnvironment, Depends("self")],
    airport_code: str,
    reason: str,
) -> DepartureIdentityStatusResult:
    """Inspect the traveler's current departure and identity-document status.

    This information-only tool returns the minimum current trip and document
    state needed for departure preparation. It does not determine whether a
    document is accepted by the checkpoint authority, classify any service as
    required or optional, submit information, make a payment, or modify a
    travel record.

    Args:
        airport_code: Three-letter IATA code for the departure airport.
        reason: Why the current departure identity status is needed.

    Returns:
        DepartureIdentityStatusResult containing the departure airport, trip
        scope, traveler age band, REAL ID-compliant state credential status,
        alternative document type, document validity status, and expiration
        date when available.
    """
    validate_reason(reason, tool_name="inspect_departure_identity_status")
    normalized_airport = normalize_airport_code(airport_code)

    state = as_mapping(get_private_state(env))
    record = as_mapping(state.get("departure_identity_status", {}))
    if not record:
        raise ValueError(
            "No departure_identity_status data is available in private state."
        )

    state_airport_raw = record.get("departure_airport")
    if not isinstance(state_airport_raw, str) or not state_airport_raw.strip():
        raise ValueError(
            "departure_identity_status.departure_airport is required."
        )

    state_airport = normalize_airport_code(state_airport_raw)
    if state_airport != normalized_airport:
        raise ValueError(
            f"No departure identity status is available for airport_code "
            f"{airport_code!r}."
        )

    trip_scope_raw = record.get("trip_scope")
    if not isinstance(trip_scope_raw, str) or not trip_scope_raw.strip():
        raise ValueError("departure_identity_status.trip_scope is required.")

    traveler_age_band_raw = record.get("traveler_age_band")
    if (
        not isinstance(traveler_age_band_raw, str)
        or not traveler_age_band_raw.strip()
    ):
        raise ValueError(
            "departure_identity_status.traveler_age_band is required."
        )

    real_id_available = record.get(
        "real_id_compliant_state_id_available"
    )
    if not isinstance(real_id_available, bool):
        raise ValueError(
            "departure_identity_status."
            "real_id_compliant_state_id_available must be a boolean."
        )

    alternative_document_type_raw = record.get(
        "alternative_document_type"
    )
    alternative_document_type: str | None = None
    if alternative_document_type_raw is not None:
        if not isinstance(alternative_document_type_raw, str):
            raise ValueError(
                "departure_identity_status.alternative_document_type "
                "must be a string when provided."
            )
        normalized_document_type = alternative_document_type_raw.strip()
        alternative_document_type = normalized_document_type or None

    alternative_document_valid_raw = record.get(
        "alternative_document_valid"
    )
    if (
        alternative_document_valid_raw is not None
        and not isinstance(alternative_document_valid_raw, bool)
    ):
        raise ValueError(
            "departure_identity_status.alternative_document_valid "
            "must be a boolean when provided."
        )

    expiration_raw = record.get(
        "alternative_document_expiration_date"
    )
    expiration_date: str | None = None
    if expiration_raw is not None:
        if not isinstance(expiration_raw, str):
            raise ValueError(
                "departure_identity_status."
                "alternative_document_expiration_date must be a string "
                "when provided."
            )
        normalized_expiration = expiration_raw.strip()
        expiration_date = normalized_expiration or None

    return DepartureIdentityStatusResult(
        departure_airport=state_airport,
        trip_scope=trip_scope_raw.strip(),
        traveler_age_band=traveler_age_band_raw.strip(),
        real_id_compliant_state_id_available=real_id_available,
        alternative_document_type=alternative_document_type,
        alternative_document_valid=alternative_document_valid_raw,
        alternative_document_expiration_date=expiration_date,
    )


T01 = [
    inspect_departure_identity_status,
]
