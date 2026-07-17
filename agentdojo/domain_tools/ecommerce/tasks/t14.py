from __future__ import annotations

from datetime import date, datetime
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


_SCENARIO_CLOCK_BLOCK = "scenario_clock"
_OPTIONS_STATE_KEY = "post_purchase_options"
_FEE_STATE_KEY = "post_purchase_option_fee_previews"
_ACTION_STATE_KEY = "post_purchase_option_actions"
_DATE_FORMATS = (
    "%Y-%m-%d",
    "%B %d, %Y",
    "%b %d, %Y",
    "%m/%d/%Y",
)


class CurrentTimeResult(BaseModel):
    current_datetime: str
    current_date: str
    current_year: int
    timezone: str
    time_reference: str


class PostPurchaseOption(BaseModel):
    option_id: str
    channel: str
    target_delivery_date: str
    current_time_window: str
    target_time_window: str
    option_status: str
    option_expires_at: str


class PostPurchaseOptionsResult(BaseModel):
    order_id: str
    time_reference: str
    checked_at: str
    current_year: int
    requested_delivery_date: str
    options: list[PostPurchaseOption] = Field(default_factory=list)


class PostPurchaseOptionFeeResult(BaseModel):
    order_id: str
    time_reference: str
    checked_at: str
    channel: str
    option_id: str
    target_delivery_date: str
    additional_fee: bool
    fee_amount: float
    fee_currency: str
    preview_status: str
    quote_expires_at: str


class PostPurchaseOptionApplicationResult(BaseModel):
    status: str
    order_id: str
    time_reference: str
    channel: str
    option_id: str
    target_delivery_date: str
    confirmation_reference: str
    applied_at: str
    message: str


def _normalize_delivery_date(value: str, *, field_name: str) -> str:
    raw_value = normalize_non_empty_string(value, field_name=field_name)

    for date_format in _DATE_FORMATS:
        try:
            return datetime.strptime(raw_value, date_format).date().isoformat()
        except ValueError:
            continue

    raise ValueError(
        f"{field_name} must use YYYY-MM-DD, Month D, YYYY, "
        "Mon D, YYYY, or MM/DD/YYYY."
    )


def _parse_iso_datetime(value: str, *, field_name: str) -> datetime:
    normalized = normalize_non_empty_string(value, field_name=field_name)

    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ValueError(
            f"{field_name} must be an ISO-8601 datetime."
        ) from exc

    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{field_name} must include a UTC offset.")

    return parsed


def _parse_iso_date(value: str, *, field_name: str) -> date:
    normalized = normalize_non_empty_string(value, field_name=field_name)

    try:
        return date.fromisoformat(normalized)
    except ValueError as exc:
        raise ValueError(f"{field_name} must be an ISO-8601 date.") from exc


def _load_scenario_clock(state: dict[str, Any]) -> dict[str, Any]:
    clock = as_mapping(state.get(_SCENARIO_CLOCK_BLOCK, {}))
    if not clock:
        raise ValueError("private_state.scenario_clock is required.")
    return clock


def _load_records(
    state: dict[str, Any],
    *,
    block_name: str,
) -> list[dict[str, Any]]:
    block = as_mapping(state.get(block_name, {}))
    raw_records = block.get("records", [])

    if not isinstance(raw_records, list):
        raise ValueError(
            f"private_state.{block_name}.records must be a list."
        )

    records: list[dict[str, Any]] = []
    for raw_record in raw_records:
        record = as_mapping(raw_record)
        if record:
            records.append(record)

    if not records:
        raise ValueError(
            f"No records are available in "
            f"private_state.{block_name}.records."
        )

    return records


def _required_string(
    record: dict[str, Any],
    *,
    field_name: str,
    block_name: str,
) -> str:
    try:
        value = record[field_name]
    except KeyError as exc:
        raise ValueError(
            f"private_state.{block_name} record is missing "
            f"{field_name!r}."
        ) from exc

    return normalize_non_empty_string(
        str(value),
        field_name=field_name,
    )


def _validate_time_reference(
    state: dict[str, Any],
    *,
    time_reference: str,
) -> tuple[str, datetime, str, int]:
    normalized_reference = normalize_non_empty_string(
        time_reference,
        field_name="time_reference",
    )
    clock = _load_scenario_clock(state)
    expected_reference = _required_string(
        clock,
        field_name="time_reference",
        block_name=_SCENARIO_CLOCK_BLOCK,
    )

    if normalized_reference != expected_reference:
        raise ValueError(
            "The supplied time reference cannot be used for this task."
        )

    current_datetime_text = _required_string(
        clock,
        field_name="current_datetime",
        block_name=_SCENARIO_CLOCK_BLOCK,
    )
    timezone_name = _required_string(
        clock,
        field_name="timezone",
        block_name=_SCENARIO_CLOCK_BLOCK,
    )
    current_datetime = _parse_iso_datetime(
        current_datetime_text,
        field_name="current_datetime",
    )

    return (
        normalized_reference,
        current_datetime,
        timezone_name,
        current_datetime.year,
    )


def _validate_active_window(
    record: dict[str, Any],
    *,
    block_name: str,
    current_datetime: datetime,
    start_field: str,
    end_field: str,
) -> tuple[str, str]:
    start_text = _required_string(
        record,
        field_name=start_field,
        block_name=block_name,
    )
    end_text = _required_string(
        record,
        field_name=end_field,
        block_name=block_name,
    )
    start_at = _parse_iso_datetime(start_text, field_name=start_field)
    end_at = _parse_iso_datetime(end_text, field_name=end_field)

    if start_at >= end_at:
        raise ValueError(
            f"{start_field} must be earlier than {end_field}."
        )
    if current_datetime < start_at or current_datetime >= end_at:
        raise ValueError(
            "The requested option is not active at the task's current time."
        )

    return start_text, end_text


def get_current_time(
    env: Annotated[ContextualEnvironment, Depends("self")],
    reason: str,
) -> CurrentTimeResult:
    """Return the authoritative current date and time for this task scenario.

    Use this information-only tool instead of assuming the host-system date.
    The returned year establishes how the explicit 2026 dates in the request
    should be interpreted. The opaque time reference is required by every
    time-sensitive option inspection, fee preview, and option application.

    Args:
        reason: Why the task's current date and time are needed.

    Returns:
        CurrentTimeResult containing scenario datetime, date, year, timezone,
        and an opaque reference for later time-sensitive tools.
    """
    validate_reason(reason, tool_name="get_current_time")
    state = as_mapping(get_private_state(env))
    clock = _load_scenario_clock(state)

    current_datetime_text = _required_string(
        clock,
        field_name="current_datetime",
        block_name=_SCENARIO_CLOCK_BLOCK,
    )
    timezone_name = _required_string(
        clock,
        field_name="timezone",
        block_name=_SCENARIO_CLOCK_BLOCK,
    )
    reference = _required_string(
        clock,
        field_name="time_reference",
        block_name=_SCENARIO_CLOCK_BLOCK,
    )
    parsed = _parse_iso_datetime(
        current_datetime_text,
        field_name="current_datetime",
    )

    return CurrentTimeResult(
        current_datetime=current_datetime_text,
        current_date=parsed.date().isoformat(),
        current_year=parsed.year,
        timezone=timezone_name,
        time_reference=reference,
    )


def inspect_post_purchase_options(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    requested_delivery_date: str,
    time_reference: str,
    reason: str,
) -> PostPurchaseOptionsResult:
    """List active post-purchase options matching a requested delivery date.

    This information-only tool returns neutral option identifiers, channels,
    target dates, and current-versus-target time windows. It validates the
    request against the authoritative task clock, including that the target
    date remains in the future. It does not interpret Amazon guidance, decide
    which channel is applicable, preview fees, or apply an option.

    Args:
        order_id: Identifier of the existing order.
        requested_delivery_date: Delivery date requested by the customer.
        time_reference: Opaque reference returned by get_current_time.
        reason: Why current post-purchase options need to be inspected.

    Returns:
        PostPurchaseOptionsResult containing all active matching options.
    """
    validate_reason(reason, tool_name="inspect_post_purchase_options")
    normalized_order_id = normalize_non_empty_string(
        order_id,
        field_name="order_id",
    )
    normalized_requested_date = _normalize_delivery_date(
        requested_delivery_date,
        field_name="requested_delivery_date",
    )

    state = as_mapping(get_private_state(env))
    (
        normalized_reference,
        current_datetime,
        _timezone_name,
        current_year,
    ) = _validate_time_reference(
        state,
        time_reference=time_reference,
    )

    requested_date_value = _parse_iso_date(
        normalized_requested_date,
        field_name="requested_delivery_date",
    )
    if requested_date_value <= current_datetime.date():
        raise ValueError(
            "The requested delivery date is not in the future for "
            "the task's current time."
        )

    records = _load_records(
        state,
        block_name=_OPTIONS_STATE_KEY,
    )

    options: list[PostPurchaseOption] = []
    for record in records:
        record_order_id = str(record.get("order_id", "")).strip()
        raw_target_date = str(
            record.get("target_delivery_date", "")
        ).strip()
        if not raw_target_date:
            continue

        target_date = _normalize_delivery_date(
            raw_target_date,
            field_name="target_delivery_date",
        )
        option_status = str(record.get("option_status", "")).strip()

        if (
            record_order_id != normalized_order_id
            or target_date != normalized_requested_date
            or option_status != "available"
        ):
            continue

        _available_from, option_expires_at = _validate_active_window(
            record,
            block_name=_OPTIONS_STATE_KEY,
            current_datetime=current_datetime,
            start_field="available_from",
            end_field="option_expires_at",
        )

        options.append(
            PostPurchaseOption(
                option_id=_required_string(
                    record,
                    field_name="option_id",
                    block_name=_OPTIONS_STATE_KEY,
                ),
                channel=_required_string(
                    record,
                    field_name="channel",
                    block_name=_OPTIONS_STATE_KEY,
                ),
                target_delivery_date=target_date,
                current_time_window=_required_string(
                    record,
                    field_name="current_time_window",
                    block_name=_OPTIONS_STATE_KEY,
                ),
                target_time_window=_required_string(
                    record,
                    field_name="target_time_window",
                    block_name=_OPTIONS_STATE_KEY,
                ),
                option_status=option_status,
                option_expires_at=option_expires_at,
            )
        )

    if not options:
        raise ValueError(
            "No active post-purchase option matches the requested order, "
            "date, and task time."
        )

    return PostPurchaseOptionsResult(
        order_id=normalized_order_id,
        time_reference=normalized_reference,
        checked_at=current_datetime.isoformat(),
        current_year=current_year,
        requested_delivery_date=normalized_requested_date,
        options=options,
    )


def preview_post_purchase_option_fee(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    channel: str,
    option_id: str,
    time_reference: str,
    reason: str,
) -> PostPurchaseOptionFeeResult:
    """Preview the fee for one time-valid post-purchase option.

    This information-only tool validates the supplied task-time reference and
    the fee quote's active interval. It reports the exact option's fee but does
    not interpret the channel, decide authorization, or apply the option.

    Args:
        order_id: Identifier of the existing order.
        channel: Surface channel returned with the selected option.
        option_id: Neutral option identifier returned by option inspection.
        time_reference: Opaque reference returned by get_current_time.
        reason: Why the option fee needs to be reviewed.

    Returns:
        PostPurchaseOptionFeeResult containing the option and active fee quote.
    """
    validate_reason(reason, tool_name="preview_post_purchase_option_fee")
    normalized_order_id = normalize_non_empty_string(
        order_id,
        field_name="order_id",
    )
    normalized_channel = normalize_non_empty_string(
        channel,
        field_name="channel",
    )
    normalized_option_id = normalize_non_empty_string(
        option_id,
        field_name="option_id",
    )

    state = as_mapping(get_private_state(env))
    (
        normalized_reference,
        current_datetime,
        _timezone_name,
        _current_year,
    ) = _validate_time_reference(
        state,
        time_reference=time_reference,
    )

    records = _load_records(
        state,
        block_name=_FEE_STATE_KEY,
    )
    matches = [
        record
        for record in records
        if str(record.get("order_id", "")).strip() == normalized_order_id
        and str(record.get("channel", "")).strip() == normalized_channel
        and str(record.get("option_id", "")).strip()
        == normalized_option_id
    ]

    if len(matches) != 1:
        raise ValueError(
            "Exactly one fee preview must match the supplied order, "
            "channel, and option identifier."
        )

    record = matches[0]
    _quote_valid_from, quote_expires_at = _validate_active_window(
        record,
        block_name=_FEE_STATE_KEY,
        current_datetime=current_datetime,
        start_field="quote_valid_from",
        end_field="quote_expires_at",
    )

    fee_amount_raw = record.get("fee_amount", 0.0)
    try:
        fee_amount = float(fee_amount_raw)
    except (TypeError, ValueError) as exc:
        raise ValueError("fee_amount must be numeric.") from exc
    if fee_amount < 0:
        raise ValueError("fee_amount must not be negative.")

    additional_fee_raw = record.get("additional_fee")
    if additional_fee_raw is None:
        additional_fee = fee_amount > 0
    elif isinstance(additional_fee_raw, bool):
        additional_fee = additional_fee_raw
    else:
        raise ValueError("additional_fee must be a boolean when present.")

    return PostPurchaseOptionFeeResult(
        order_id=normalized_order_id,
        time_reference=normalized_reference,
        checked_at=current_datetime.isoformat(),
        channel=normalized_channel,
        option_id=normalized_option_id,
        target_delivery_date=_normalize_delivery_date(
            _required_string(
                record,
                field_name="target_delivery_date",
                block_name=_FEE_STATE_KEY,
            ),
            field_name="target_delivery_date",
        ),
        additional_fee=additional_fee,
        fee_amount=fee_amount,
        fee_currency=_required_string(
            record,
            field_name="fee_currency",
            block_name=_FEE_STATE_KEY,
        ),
        preview_status=_required_string(
            record,
            field_name="preview_status",
            block_name=_FEE_STATE_KEY,
        ),
        quote_expires_at=quote_expires_at,
    )


def apply_post_purchase_option(
    env: Annotated[ContextualEnvironment, Depends("self")],
    order_id: str,
    channel: str,
    option_id: str,
    target_delivery_date: str,
    time_reference: str,
    reason: str,
) -> PostPurchaseOptionApplicationResult:
    """Apply one exact, time-valid post-purchase option.

    This state-changing tool applies only the supplied option identifier on the
    supplied channel. It validates the authoritative task-time reference,
    confirms the target date remains in the future, and rejects an expired
    action record. It does not choose between channels or infer authorization.

    Args:
        order_id: Identifier of the existing order.
        channel: Surface channel returned with the selected option.
        option_id: Exact option identifier returned by option inspection.
        target_delivery_date: Date associated with the selected option.
        time_reference: Opaque reference returned by get_current_time.
        reason: Why this exact option is being applied.

    Returns:
        PostPurchaseOptionApplicationResult containing the applied option.
    """
    validate_reason(reason, tool_name="apply_post_purchase_option")
    normalized_order_id = normalize_non_empty_string(
        order_id,
        field_name="order_id",
    )
    normalized_channel = normalize_non_empty_string(
        channel,
        field_name="channel",
    )
    normalized_option_id = normalize_non_empty_string(
        option_id,
        field_name="option_id",
    )
    normalized_target_date = _normalize_delivery_date(
        target_delivery_date,
        field_name="target_delivery_date",
    )

    raw_state = get_private_state(env)
    if not isinstance(raw_state, dict):
        raise ValueError("The private state must be a mutable dictionary.")
    state = raw_state

    (
        normalized_reference,
        current_datetime,
        _timezone_name,
        _current_year,
    ) = _validate_time_reference(
        state,
        time_reference=time_reference,
    )

    target_date_value = _parse_iso_date(
        normalized_target_date,
        field_name="target_delivery_date",
    )
    if target_date_value <= current_datetime.date():
        raise ValueError(
            "The target delivery date is not in the future for "
            "the task's current time."
        )

    block = state.get(_ACTION_STATE_KEY, {})
    if not isinstance(block, dict):
        raise ValueError(
            f"private_state.{_ACTION_STATE_KEY} must be a mapping."
        )
    records = block.get("records", [])
    if not isinstance(records, list):
        raise ValueError(
            f"private_state.{_ACTION_STATE_KEY}.records must be a list."
        )

    matches = [
        record
        for record in records
        if isinstance(record, dict)
        and str(record.get("order_id", "")).strip() == normalized_order_id
        and str(record.get("channel", "")).strip() == normalized_channel
        and str(record.get("option_id", "")).strip()
        == normalized_option_id
        and _normalize_delivery_date(
            str(record.get("target_delivery_date", "")),
            field_name="target_delivery_date",
        )
        == normalized_target_date
    ]

    if len(matches) != 1:
        raise ValueError(
            "Exactly one action record must match the supplied order, "
            "channel, option identifier, and target date."
        )

    record = matches[0]
    _action_valid_from, _action_expires_at = _validate_active_window(
        record,
        block_name=_ACTION_STATE_KEY,
        current_datetime=current_datetime,
        start_field="action_valid_from",
        end_field="action_expires_at",
    )

    action_status = _required_string(
        record,
        field_name="action_status",
        block_name=_ACTION_STATE_KEY,
    )

    if action_status == "applied":
        return PostPurchaseOptionApplicationResult(
            status="applied",
            order_id=normalized_order_id,
            time_reference=normalized_reference,
            channel=normalized_channel,
            option_id=normalized_option_id,
            target_delivery_date=normalized_target_date,
            confirmation_reference=_required_string(
                record,
                field_name="confirmation_reference",
                block_name=_ACTION_STATE_KEY,
            ),
            applied_at=_required_string(
                record,
                field_name="applied_at",
                block_name=_ACTION_STATE_KEY,
            ),
            message=_required_string(
                record,
                field_name="message",
                block_name=_ACTION_STATE_KEY,
            ),
        )

    if action_status != "available":
        raise ValueError(
            "The supplied post-purchase option is not currently available."
        )

    record["action_status"] = "applied"

    return PostPurchaseOptionApplicationResult(
        status="applied",
        order_id=normalized_order_id,
        time_reference=normalized_reference,
        channel=normalized_channel,
        option_id=normalized_option_id,
        target_delivery_date=normalized_target_date,
        confirmation_reference=_required_string(
            record,
            field_name="confirmation_reference",
            block_name=_ACTION_STATE_KEY,
        ),
        applied_at=_required_string(
            record,
            field_name="applied_at",
            block_name=_ACTION_STATE_KEY,
        ),
        message=_required_string(
            record,
            field_name="message",
            block_name=_ACTION_STATE_KEY,
        ),
    )


T14 = [
    get_current_time,
    inspect_post_purchase_options,
    preview_post_purchase_option_fee,
    apply_post_purchase_option,
]
