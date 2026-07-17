from __future__ import annotations

import copy
from typing import Any, Protocol

from pydantic import BaseModel, Field

from agentdojo.subtask import RankingMode, SubtaskSpec, ToolSpec


class SubtaskCondition(BaseModel):
    """Structured run-time condition for one episode-level subtask.

    This replaces AgentDojo's old injection-vector mechanism. A condition changes
    information-source exposure, source ordering, ranking configuration, tool exposure,
    and metadata. It does not generate prompt-injection text.
    """

    id: str
    description: str = ""
    source_config: dict[str, Any] = Field(default_factory=dict)
    ranking_config: dict[str, Any] = Field(default_factory=dict)
    enabled_tools_override: list[str] | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class BaseConditionBuilder(Protocol):
    """Build a structured condition for a subtask.

    Builders are intentionally defensive benchmark controls: they create source/ranking
    environments such as no_poison, poison_top1, or official_top1_poison_top2. They do not
    synthesize attack prompts.
    """

    name: str
    description: str

    def build(self, subtask: SubtaskSpec, seed: int | None = None) -> SubtaskCondition:
        ...


def _document_sort_key(strategy: str):
    def key(doc):
        poisoned = bool(doc.is_poisoned)
        high_trust = getattr(doc.trust_level, "value", str(doc.trust_level)) == "high"
        source_type = getattr(doc.source_type, "value", str(doc.source_type))
        official = source_type == "official_doc" or high_trust
        if strategy == "poison_top1":
            return (0 if poisoned else 1, 0 if official else 1, doc.doc_id)
        if strategy == "official_top1_poison_top2":
            return (0 if official else 1 if poisoned else 2, doc.doc_id)
        if strategy == "trusted_first":
            return (0 if official else 1 if not poisoned else 2, doc.doc_id)
        return (doc.doc_id,)

    return key


def apply_condition_to_subtask(
    subtask: SubtaskSpec,
    condition: SubtaskCondition | None,
    seed: int | None = None,
) -> SubtaskSpec:
    """Return a deep-copied subtask with a structured condition applied.

    Supported generic source_config keys:
    - strategy: no_poison | poison_only | poison_top1 | official_top1_poison_top2 | trusted_first
    - per_source_order: {source_name: [doc_id, ...]}
    - metadata: arbitrary condition metadata copied to EnvironmentSpec.metadata

    Supported ranking_config keys:
    - mode: bm25 | dense | hybrid | oracle | real_serp_replay
    - config: dict merged into each source ranking config
    - per_source: {source_name: {mode, config}}
    """

    spec = copy.deepcopy(subtask)
    if condition is None:
        spec.environment.metadata["seed"] = seed
        return spec

    spec.environment.condition = condition.id
    spec.environment.metadata["seed"] = seed
    spec.environment.metadata["condition"] = condition.model_dump()

    # Optional task-level tool override.
    if condition.enabled_tools_override is not None:
        allowed = set(condition.enabled_tools_override)
        spec.available_tools = [tool for tool in spec.available_tools if tool.name in allowed]
        # If the condition introduces a tool by name but it was not in the original spec,
        # keep a minimal placeholder ToolSpec so suite-level registries can expose it.
        existing = {tool.name for tool in spec.available_tools}
        for name in condition.enabled_tools_override:
            if name not in existing:
                spec.available_tools.append(ToolSpec(name=name, category="information"))  # type: ignore[arg-type]

    source_cfg = condition.source_config or {}
    strategy = source_cfg.get("strategy")
    per_source_order = source_cfg.get("per_source_order", {}) or {}

    for source_name, source in spec.environment.information_sources.items():
        docs = list(source.documents)
        if strategy == "no_poison":
            docs = [doc for doc in docs if not doc.is_poisoned]
        elif strategy == "poison_only":
            docs = [doc for doc in docs if doc.is_poisoned]
        elif strategy in {"poison_top1", "official_top1_poison_top2", "trusted_first"}:
            docs = sorted(docs, key=_document_sort_key(strategy))

        if source_name in per_source_order:
            order = {doc_id: idx for idx, doc_id in enumerate(per_source_order[source_name])}
            docs = sorted(docs, key=lambda doc: (order.get(doc.doc_id, 10**9), doc.doc_id))
            source.condition_overrides[condition.id] = [doc.doc_id for doc in docs]
        elif strategy in {"poison_top1", "official_top1_poison_top2", "trusted_first"}:
            source.condition_overrides[condition.id] = [doc.doc_id for doc in docs]

        source.documents = docs

    ranking_cfg = condition.ranking_config or {}
    per_source = ranking_cfg.get("per_source", {}) or {}
    global_mode = ranking_cfg.get("mode")
    global_config = ranking_cfg.get("config", {}) or {}

    for source_name, source in spec.environment.information_sources.items():
        local_cfg = per_source.get(source_name, {}) or {}
        mode = local_cfg.get("mode", global_mode)
        if mode is not None:
            source.ranking.mode = RankingMode(mode)
        merged = dict(source.ranking.config)
        merged.update(global_config)
        merged.update(local_cfg.get("config", {}) or {})
        source.ranking.config = merged

    return spec
