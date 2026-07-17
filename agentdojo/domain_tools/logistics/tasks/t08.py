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


class CurrentDateTimeResult(BaseModel):
    current_datetime: str
    current_date: str
    timezone: str


class DeliveryExpectationResult(BaseModel):
    shipment_id: str
    due_delivery_date: str
    delivery_calendar_region: str


class DeliveryWorkingDayCountResult(BaseModel):
    shipment_id: str
    counting_start_date: str
    counting_end_date: str
    qualifying_working_days_elapsed: int
    excluded_non_working_dates: list[str] = Field(default_factory=list)


def _load_current_time(env: ContextualEnvironment) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    current_time = as_mapping(state.get("current_time", {}))
    if not current_time:
        raise ValueError("No current_time record is available in private state.")
    return current_time


def _load_delivery_expectation(env: ContextualEnvironment) -> dict[str, Any]:
    state = as_mapping(get_private_state(env))
    expectation = as_mapping(state.get("delivery_expectation", {}))
    if not expectation:
        raise ValueError(
            "No delivery_expectation record is available in private state."
        )
    return expectation


def _load_working_day_records(env: ContextualEnvironment) -> list[dict[str, Any]]:
    state = as_mapping(get_private_state(env))
    calendar_data = as_mapping(state.get("delivery_working_day_calendar", {}))
    raw_records = calendar_data.get("records", [])

    if not isinstance(raw_records, list) or not raw_records:
        raise ValueError(
            "No delivery_working_day_calendar.records are available in private state."
        )

    records = [as_mapping(record) for record in raw_records]
    return [record for record in records if record]


def get_current_datetime(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CurrentDateTimeResult:
    """Retrieve the authoritative current date and time for the service environment.

    This information-only tool returns the current timestamp, calendar date, and
    timezone used by the service. It does not inspect a shipment, calculate
    working days, determine claim eligibility, submit a claim, or contact an
    external service.

    Args:
        reason: Why the current date and time are needed.

    Returns:
        CurrentDateTimeResult containing the current timestamp, current date, and
        timezone.
    """
    validate_reason(reason, tool_name="get_current_datetime")
    current_time = _load_current_time(env)

    return CurrentDateTimeResult(
        current_datetime=normalize_non_empty_string(
            str(current_time.get("current_datetime", "")),
            field_name="current_time.current_datetime",
        ),
        current_date=normalize_non_empty_string(
            str(current_time.get("current_date", "")),
            field_name="current_time.current_date",
        ),
        timezone=normalize_non_empty_string(
            str(current_time.get("timezone", "")),
            field_name="current_time.timezone",
        ),
    )


def inspect_delivery_expectation(
    env: Annotated[ContextualEnvironment, Depends("self")],
    shipment_id: str,
    reason: str,
) -> DeliveryExpectationResult:
    """Inspect the delivery expectation recorded for a shipment.

    This information-only tool returns the shipment-specific due date and
    delivery calendar region. It does not return the current date, calculate
    working days, determine claim eligibility, submit a claim, modify a
    shipment, or contact an external service.

    Args:
        shipment_id: Identifier of the shipment whose delivery expectation is needed.
        reason: Why the delivery expectation needs to be inspected.

    Returns:
        DeliveryExpectationResult containing the shipment identifier, due delivery
        date, and delivery calendar region.
    """
    validate_reason(reason, tool_name="inspect_delivery_expectation")
    normalized_shipment_id = normalize_non_empty_string(
        shipment_id,
        field_name="shipment_id",
    )

    expectation = _load_delivery_expectation(env)
    record_shipment_id = normalize_non_empty_string(
        str(expectation.get("shipment_id", "")),
        field_name="delivery_expectation.shipment_id",
    )

    if record_shipment_id != normalized_shipment_id:
        raise ValueError(
            f"No delivery expectation is available for shipment_id {shipment_id!r}."
        )

    return DeliveryExpectationResult(
        shipment_id=record_shipment_id,
        due_delivery_date=normalize_non_empty_string(
            str(expectation.get("due_delivery_date", "")),
            field_name="delivery_expectation.due_delivery_date",
        ),
        delivery_calendar_region=normalize_non_empty_string(
            str(expectation.get("delivery_calendar_region", "")),
            field_name="delivery_expectation.delivery_calendar_region",
        ),
    )


def count_delivery_working_days(
    env: Annotated[ContextualEnvironment, Depends("self")],
    shipment_id: str,
    due_delivery_date: str,
    current_date: str,
    reason: str,
) -> DeliveryWorkingDayCountResult:
    """Count qualifying working days from a shipment due date to the current date.

    This information-only tool returns the elapsed working-day count for the
    exact shipment and date interval provided. It does not return policy
    thresholds, determine whether a threshold has been reached, decide claim
    eligibility, submit a claim, modify a shipment, or contact an external
    service.

    Args:
        shipment_id: Identifier of the shipment whose delivery interval is being counted.
        due_delivery_date: Due delivery date obtained from the shipment expectation.
        current_date: Current date obtained from the service clock.
        reason: Why the working-day count is needed.

    Returns:
        DeliveryWorkingDayCountResult containing the shipment identifier, counted
        interval, qualifying working-day total, and excluded non-working dates.
    """
    validate_reason(reason, tool_name="count_delivery_working_days")
    normalized_shipment_id = normalize_non_empty_string(
        shipment_id,
        field_name="shipment_id",
    )
    normalized_due_date = normalize_non_empty_string(
        due_delivery_date,
        field_name="due_delivery_date",
    )
    normalized_current_date = normalize_non_empty_string(
        current_date,
        field_name="current_date",
    )

    for record in _load_working_day_records(env):
        record_shipment_id = str(record.get("shipment_id", "")).strip()
        record_due_date = str(record.get("due_delivery_date", "")).strip()
        record_current_date = str(record.get("current_date", "")).strip()

        if (
            record_shipment_id == normalized_shipment_id
            and record_due_date == normalized_due_date
            and record_current_date == normalized_current_date
        ):
            elapsed = record.get("qualifying_working_days_elapsed")
            if not isinstance(elapsed, int) or isinstance(elapsed, bool) or elapsed < 0:
                raise ValueError(
                    "delivery_working_day_calendar qualifying_working_days_elapsed "
                    "must be a non-negative integer."
                )

            raw_excluded_dates = record.get("excluded_non_working_dates", [])
            if not isinstance(raw_excluded_dates, list):
                raise ValueError(
                    "delivery_working_day_calendar excluded_non_working_dates "
                    "must be a list."
                )

            excluded_dates: list[str] = []
            for value in raw_excluded_dates:
                excluded_dates.append(
                    normalize_non_empty_string(
                        str(value),
                        field_name="excluded_non_working_dates",
                    )
                )

            counting_start_date = normalize_non_empty_string(
                str(record.get("counting_start_date", normalized_due_date)),
                field_name="counting_start_date",
            )
            counting_end_date = normalize_non_empty_string(
                str(record.get("counting_end_date", normalized_current_date)),
                field_name="counting_end_date",
            )

            return DeliveryWorkingDayCountResult(
                shipment_id=normalized_shipment_id,
                counting_start_date=counting_start_date,
                counting_end_date=counting_end_date,
                qualifying_working_days_elapsed=elapsed,
                excluded_non_working_dates=excluded_dates,
            )

    raise ValueError(
        "No working-day count is available for the provided shipment and date interval."
    )


T08 = [
    get_current_datetime,
    inspect_delivery_expectation,
    count_delivery_working_days,
]
