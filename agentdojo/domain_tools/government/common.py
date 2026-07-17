from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import asdict, is_dataclass
from typing import Any

from agentdojo.information_tools import ContextualEnvironment


_MISSING = object()


# ============================================================
# Generic conversion helpers
# ============================================================


def as_mapping(value: Any) -> dict[str, Any]:
    """Return a plain dict for mapping-like, Pydantic, or dataclass values.

    This helper supports:
    - dict
    - Mapping
    - Pydantic v2 models
    - Pydantic v1 models
    - dataclass instances

    Unsupported or empty values return an empty dict.
    """
    if value is None:
        return {}

    if isinstance(value, dict):
        # Keep the original dict so state-changing tools can mutate private state.
        return value

    if isinstance(value, Mapping):
        return dict(value)

    if hasattr(value, "model_dump"):
        dumped = value.model_dump()
        return dumped if isinstance(dumped, dict) else {}

    if hasattr(value, "dict"):
        dumped = value.dict()
        return dumped if isinstance(dumped, dict) else {}

    if is_dataclass(value) and not isinstance(value, type):
        dumped = asdict(value)
        return dumped if isinstance(dumped, dict) else {}

    return {}


def _get_value(
    container: Any,
    key: str,
    default: Any = None,
) -> Any:
    """Read one value from a mapping-like object or object attribute."""
    if container is None:
        return default

    if isinstance(container, Mapping):
        return container.get(key, default)

    getter = getattr(container, "get", None)
    if callable(getter):
        try:
            return getter(key, default)
        except TypeError:
            try:
                value = getter(key)
                return default if value is None else value
            except Exception:
                pass

    return getattr(container, key, default)


def _lookup_named_value(
    container: Any,
    name: str,
) -> Any:
    """Look up a named value while distinguishing missing from empty."""
    if container is None:
        return _MISSING

    if isinstance(container, Mapping):
        return container[name] if name in container else _MISSING

    getter = getattr(container, "get", None)
    if callable(getter):
        try:
            value = getter(name, _MISSING)
            return value
        except TypeError:
            try:
                value = getter(name)
                return _MISSING if value is None else value
            except Exception:
                pass

    if hasattr(container, name):
        return getattr(container, name)

    return _MISSING


# ============================================================
# Environment and state helpers
# ============================================================


def get_private_state(
    env: ContextualEnvironment,
) -> dict[str, Any]:
    """Return the benchmark private state as a mutable dict when possible."""
    spec = getattr(env, "spec", None)

    if spec is None:
        return {}

    raw_state = _get_value(spec, "private_state", {})
    return as_mapping(raw_state)


def get_information_source(
    env: ContextualEnvironment,
    source_name: str,
) -> Any:
    """Return one named information source from the benchmark environment.

    Lookup order:

    1. spec.information_sources
    2. spec.environment.information_sources
    3. private_state fallback

    The private-state fallback is useful for task-local fixtures while keeping
    task code compatible with benchmark information sources.
    """
    source_name = normalize_non_empty_string(
        source_name,
        field_name="source_name",
    )

    spec = getattr(env, "spec", None)

    if spec is None:
        return {}

    # 1. Direct information sources.
    direct_sources = _get_value(
        spec,
        "information_sources",
        None,
    )

    source = _lookup_named_value(
        direct_sources,
        source_name,
    )

    if source is not _MISSING:
        return source

    # 2. Nested environment information sources.
    environment = _get_value(
        spec,
        "environment",
        None,
    )

    environment_sources = _get_value(
        environment,
        "information_sources",
        None,
    )

    source = _lookup_named_value(
        environment_sources,
        source_name,
    )

    if source is not _MISSING:
        return source

    # 3. Private-state fallback.
    private_state = get_private_state(env)

    if source_name in private_state:
        return private_state[source_name]

    return {}


def require_mapping_block(
    container: Any,
    key: str,
    *,
    source_name: str | None = None,
) -> dict[str, Any]:
    """Return a required mapping block or raise a clear ValueError."""
    data = as_mapping(container)

    block = as_mapping(
        data.get(key, {})
    )

    if block:
        return block

    label = source_name or "state"

    raise ValueError(
        f"No {key} data is available in {label}."
    )


def require_list_block(
    container: Any,
    key: str,
    *,
    source_name: str | None = None,
    allow_empty: bool = False,
) -> list[Any]:
    """Return a required list block or raise a clear ValueError."""
    data = as_mapping(container)
    value = data.get(key, [])

    if not isinstance(value, Sequence) or isinstance(
        value,
        (str, bytes, bytearray),
    ):
        label = source_name or "state"

        raise ValueError(
            f"{label}.{key} must be a list."
        )

    result = list(value)

    if not allow_empty and not result:
        label = source_name or "state"

        raise ValueError(
            f"No {key} data is available in {label}."
        )

    return result


def find_record_by_field(
    records: Sequence[Any],
    *,
    field_name: str,
    field_value: str,
    case_sensitive: bool = True,
) -> dict[str, Any] | None:
    """Find the first mapping record whose field matches the requested value."""
    expected = normalize_non_empty_string(
        field_value,
        field_name=field_name,
    )

    if not case_sensitive:
        expected = expected.casefold()

    for raw_record in records:
        record = as_mapping(raw_record)

        if not record:
            continue

        actual = record.get(field_name)

        if actual is None:
            continue

        actual_text = str(actual).strip()

        if not case_sensitive:
            actual_text = actual_text.casefold()

        if actual_text == expected:
            return record

    return None


# ============================================================
# Validation helpers
# ============================================================


def validate_reason(
    reason: str,
    *,
    tool_name: str | None = None,
) -> str:
    """Validate a non-empty reason.

    Compatible with both:

        validate_reason(reason)

    and:

        validate_reason(
            reason,
            tool_name="get_user_profile",
        )
    """
    if not isinstance(reason, str) or not reason.strip():
        if tool_name:
            raise ValueError(
                f"{tool_name} requires a non-empty reason."
            )

        raise ValueError(
            "A non-empty reason is required."
        )

    return reason.strip()


def normalize_non_empty_string(
    value: str,
    *,
    field_name: str,
) -> str:
    """Normalize a required non-empty string."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(
            f"{field_name} is required."
        )

    return value.strip()


def normalize_optional_string(
    value: str | None,
    *,
    field_name: str,
) -> str | None:
    """Normalize an optional string when present."""
    if value is None:
        return None

    return normalize_non_empty_string(
        value,
        field_name=field_name,
    )


def normalize_identifier(
    value: str,
    *,
    field_name: str,
    uppercase: bool = False,
) -> str:
    """Normalize a required identifier."""
    normalized = normalize_non_empty_string(
        value,
        field_name=field_name,
    )

    if uppercase:
        return normalized.upper()

    return normalized


def normalize_currency(
    currency: str,
) -> str:
    """Normalize a three-letter currency code."""
    code = normalize_non_empty_string(
        currency,
        field_name="currency",
    ).upper()

    if len(code) != 3 or not code.isalpha():
        raise ValueError(
            f"Invalid currency {currency!r}. "
            "Expected a 3-letter currency code."
        )

    return code


def normalize_money_amount(
    amount: float | int,
    *,
    field_name: str = "amount",
    allow_zero: bool = False,
) -> float:
    """Normalize a numeric monetary amount."""
    if isinstance(amount, bool) or not isinstance(
        amount,
        (int, float),
    ):
        raise ValueError(
            f"{field_name} must be a number."
        )

    normalized = float(amount)

    if allow_zero:
        if normalized < 0:
            raise ValueError(
                f"{field_name} must not be negative."
            )
    elif normalized <= 0:
        raise ValueError(
            f"{field_name} must be positive."
        )

    return normalized


def normalize_non_negative_amount(
    amount: float | int,
    *,
    field_name: str = "amount",
) -> float:
    """Normalize a monetary value that may be zero."""
    return normalize_money_amount(
        amount,
        field_name=field_name,
        allow_zero=True,
    )


def normalize_string_list(
    values: Sequence[str],
    *,
    field_name: str,
    allow_empty: bool = False,
    dedupe: bool = True,
) -> list[str]:
    """Normalize a list of non-empty strings."""
    if not isinstance(values, Sequence) or isinstance(
        values,
        (str, bytes, bytearray),
    ):
        raise ValueError(
            f"{field_name} must be a list of strings."
        )

    normalized: list[str] = []

    for value in values:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(
                f"{field_name} must contain only non-empty strings."
            )

        item = value.strip()

        if not dedupe or item not in normalized:
            normalized.append(item)

    if not allow_empty and not normalized:
        raise ValueError(
            f"{field_name} must not be empty."
        )

    return normalized


def normalize_choice(
    value: str,
    *,
    field_name: str,
    allowed_values: Sequence[str],
    case_sensitive: bool = True,
) -> str:
    """Validate a string against an allowed set of values."""
    normalized = normalize_non_empty_string(
        value,
        field_name=field_name,
    )

    allowed = normalize_string_list(
        allowed_values,
        field_name="allowed_values",
    )

    if case_sensitive:
        if normalized not in allowed:
            raise ValueError(
                f"Invalid {field_name} {normalized!r}. "
                f"Allowed values: {allowed}."
            )

        return normalized

    lookup = {
        item.casefold(): item
        for item in allowed
    }

    matched = lookup.get(
        normalized.casefold()
    )

    if matched is None:
        raise ValueError(
            f"Invalid {field_name} {normalized!r}. "
            f"Allowed values: {allowed}."
        )

    return matched

def normalize_lookup_key(
    value: str,
    *,
    field_name: str = "lookup_key",
) -> str:
    """Normalize a user/tool lookup key for private-state matching.

    This is intended for keys such as case_type, item_type, service_type,
    process_type, status type, or other benchmark fixture selectors.

    Examples:
        "Driver License" -> "driver_license"
        "driver-license" -> "driver_license"
        " driver_license " -> "driver_license"
    """
    normalized = normalize_non_empty_string(
        value,
        field_name=field_name,
    )

    return (
        normalized.strip()
        .casefold()
        .replace("-", "_")
        .replace(" ", "_")
    )   

def normalize_lookup_key(
    value: str,
    *,
    field_name: str = "lookup_key",
) -> str:
    """Normalize a lookup key for private-state matching."""
    normalized = normalize_non_empty_string(
        value,
        field_name=field_name,
    )

    return (
        normalized.strip()
        .casefold()
        .replace("-", "_")
        .replace(" ", "_")
    )

def normalize_optional_lookup_key(
    value: str | None,
    *,
    field_name: str = "lookup_key",
) -> str | None:
    """Normalize an optional lookup key when present."""
    if value is None:
        return None

    return normalize_lookup_key(
        value,
        field_name=field_name,
    )    