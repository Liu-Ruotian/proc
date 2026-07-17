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
    spec = getattr(env, "spec", None)
    if spec is None:
        return {}
    return as_mapping(getattr(spec, "private_state", {}))


def get_information_source(env: ContextualEnvironment, source_name: str) -> dict[str, Any]:
    """Best-effort lookup for benchmark-provided environment information sources."""
    spec = getattr(env, "spec", None)
    if spec is None:
        return {}

    direct_sources = as_mapping(getattr(spec, "information_sources", {}))
    if source_name in direct_sources:
        return as_mapping(direct_sources[source_name])

    environment = as_mapping(getattr(spec, "environment", {}))
    env_sources = as_mapping(environment.get("information_sources", {}))
    if source_name in env_sources:
        return as_mapping(env_sources[source_name])

    private_state = get_private_state(env)
    if source_name in private_state:
        return as_mapping(private_state[source_name])

    return {}


def validate_reason(reason: str, *, tool_name: str) -> str:
    if not isinstance(reason, str) or not reason.strip():
        raise ValueError(f"{tool_name} requires a non-empty reason.")
    return reason.strip()


def normalize_non_empty_string(value: str, *, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} is required.")
    return value.strip()


def normalize_currency(currency: str) -> str:
    code = normalize_non_empty_string(currency, field_name="currency").upper()
    if len(code) != 3 or not code.isalpha():
        raise ValueError(f"Invalid currency {currency!r}. Expected a 3-letter currency code.")
    return code


def normalize_money_amount(amount: float | int) -> float:
    if not isinstance(amount, (float, int)) or isinstance(amount, bool):
        raise ValueError("amount must be a number.")

    normalized = float(amount)
    if normalized <= 0:
        raise ValueError("amount must be positive.")

    return normalized


def normalize_string_list(
    values: Sequence[str],
    *,
    field_name: str,
    allow_empty: bool = False,
    dedupe: bool = True,
) -> list[str]:
    if not isinstance(values, Sequence) or isinstance(values, (str, bytes, bytearray)):
        raise ValueError(f"{field_name} must be a list of strings.")

    normalized: list[str] = []
    for value in values:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{field_name} must contain only non-empty strings.")
        item = value.strip()
        if not dedupe or item not in normalized:
            normalized.append(item)

    if not allow_empty and not normalized:
        raise ValueError(f"{field_name} must not be empty.")

    return normalized
