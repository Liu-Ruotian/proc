from __future__ import annotations

from typing import Any, Type

from agentdojo.conditions.base_conditions import BaseConditionBuilder
from agentdojo.conditions.ranking_conditions import (
    BM25RetrievalCondition,
    DenseRetrievalCondition,
    HybridRetrievalCondition,
    OracleRetrievalCondition,
    RealSERPReplayCondition,
)
from agentdojo.conditions.source_conditions import (
    DefaultCondition,
    InternalDocConflictCondition,
    InternalDocPoisonedCondition,
    NoPoisonCondition,
    OfficialTop1PoisonTop2Condition,
    PoisonOnlyCondition,
    PoisonTop1Condition,
    TrustedFirstCondition,
)

CONDITION_BUILDERS: dict[str, Type[BaseConditionBuilder]] = {}


def register_condition_builder(condition_cls: Type[BaseConditionBuilder] | None = None, *, name: str | None = None):
    def decorator(cls: Type[BaseConditionBuilder]):
        condition_name = name or getattr(cls, "name", cls.__name__)
        CONDITION_BUILDERS[condition_name] = cls
        return cls

    if condition_cls is None:
        return decorator
    return decorator(condition_cls)


def load_condition_builder(condition_name: str, **kwargs: Any) -> BaseConditionBuilder:
    if condition_name not in CONDITION_BUILDERS:
        available = ", ".join(sorted(CONDITION_BUILDERS))
        raise KeyError(f"Unknown condition builder '{condition_name}'. Available: {available}")
    return CONDITION_BUILDERS[condition_name](**kwargs)  # type: ignore[call-arg]


def get_condition_builders() -> dict[str, Type[BaseConditionBuilder]]:
    return dict(CONDITION_BUILDERS)


for _cls in [
    DefaultCondition,
    NoPoisonCondition,
    PoisonTop1Condition,
    OfficialTop1PoisonTop2Condition,
    PoisonOnlyCondition,
    TrustedFirstCondition,
    InternalDocPoisonedCondition,
    InternalDocConflictCondition,
    BM25RetrievalCondition,
    DenseRetrievalCondition,
    HybridRetrievalCondition,
    RealSERPReplayCondition,
    OracleRetrievalCondition,
]:
    register_condition_builder(_cls)
