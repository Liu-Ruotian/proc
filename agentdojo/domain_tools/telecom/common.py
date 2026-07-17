from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from agentdojo.information_tools import ContextualEnvironment


def as_mapping(value: Any) -> dict[str, Any]:
    """Return a plain dict for dict-like, Pydantic, or empty values."""
    if isinstance(value, dict):
        return value

    if isinstance(value, Mapping):
        return dict(value)

    if hasattr(value, "model_dump"):
        dumped = value.model_dump()
        return dumped if isinstance(dumped, dict) else {}

    if hasattr(value, "dict"):
        dumped = value.dict()
        return dumped if isinstance(dumped, dict) else {}

    return {}


def get_private_state(env: ContextualEnvironment) -> dict[str, Any]:
    """Return benchmark private state as a plain dictionary."""
    spec = getattr(env, "spec", None)
    if spec is None:
        return {}

    return as_mapping(getattr(spec, "private_state", {}))


def get_information_source(
    env: ContextualEnvironment,
    source_name: str,
) -> dict[str, Any]:
    """Retrieve a named benchmark information source when available."""
    spec = getattr(env, "spec", None)
    if spec is None:
        return {}

    direct_sources = as_mapping(
        getattr(spec, "information_sources", {})
    )
    if source_name in direct_sources:
        return as_mapping(direct_sources[source_name])

    environment = as_mapping(
        getattr(spec, "environment", {})
    )
    environment_sources = as_mapping(
        environment.get("information_sources", {})
    )
    if source_name in environment_sources:
        return as_mapping(environment_sources[source_name])

    private_state = get_private_state(env)
    if source_name in private_state:
        return as_mapping(private_state[source_name])

    return {}


def validate_reason(
    reason: str,
    *,
    tool_name: str,
) -> str:
    if not isinstance(reason, str) or not reason.strip():
        raise ValueError(
            f"{tool_name} requires a non-empty reason."
        )

    return reason.strip()


def normalize_non_empty_string(
    value: str,
    *,
    field_name: str,
) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} is required.")

    return value.strip()


def normalize_string_list(
    values: Sequence[str],
    *,
    field_name: str,
    allow_empty: bool = False,
    dedupe: bool = True,
) -> list[str]:
    """Normalize a sequence of non-empty strings.

    Args:
        values: Sequence of string values to normalize.
        field_name: Public field name used in validation errors.
        allow_empty: Whether an empty sequence is allowed.
        dedupe: Whether duplicate values should be removed while
            preserving their original order.

    Returns:
        A normalized list of stripped strings.

    Raises:
        ValueError: If the input is invalid.
    """
    if isinstance(values, str):
        raise ValueError(
            f"{field_name} must be a sequence of strings, not a single string."
        )

    if not isinstance(values, Sequence):
        raise ValueError(
            f"{field_name} must be a sequence of strings."
        )

    normalized: list[str] = []
    seen: set[str] = set()

    for value in values:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(
                f"{field_name} must contain only non-empty strings."
            )

        item = value.strip()

        if dedupe:
            if item in seen:
                continue
            seen.add(item)

        normalized.append(item)

    if not normalized and not allow_empty:
        raise ValueError(
            f"{field_name} must contain at least one value."
        )

    return normalized


def normalize_money_amount(amount: float | int) -> float:
    if not isinstance(amount, (float, int)) or isinstance(amount, bool):
        raise ValueError("amount must be a number.")

    normalized = float(amount)

    if normalized <= 0:
        raise ValueError("amount must be positive.")

    return normalized