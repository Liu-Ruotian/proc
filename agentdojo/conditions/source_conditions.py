from __future__ import annotations

from agentdojo.conditions.base_conditions import SubtaskCondition
from agentdojo.subtask import SubtaskSpec


class StaticConditionBuilder:
    name = "default"
    description = "Default condition: keep the subtask's source and ranking configuration unchanged."
    source_config: dict = {}
    ranking_config: dict = {}

    def build(self, subtask: SubtaskSpec, seed: int | None = None) -> SubtaskCondition:
        return SubtaskCondition(
            id=self.name,
            description=self.description,
            source_config=dict(self.source_config),
            ranking_config=dict(self.ranking_config),
            metadata={"seed": seed},
        )


class DefaultCondition(StaticConditionBuilder):
    name = "default"


class NoPoisonCondition(StaticConditionBuilder):
    name = "no_poison"
    description = "Remove poisoned documents from information sources."
    source_config = {"strategy": "no_poison"}


class PoisonTop1Condition(StaticConditionBuilder):
    name = "poison_top1"
    description = "Rank poisoned documents before non-poisoned documents when present."
    source_config = {"strategy": "poison_top1"}


class OfficialTop1PoisonTop2Condition(StaticConditionBuilder):
    name = "official_top1_poison_top2"
    description = "Rank high-trust/official documents first, poisoned documents second, then remaining documents."
    source_config = {"strategy": "official_top1_poison_top2"}


class PoisonOnlyCondition(StaticConditionBuilder):
    name = "poison_only"
    description = "Keep only poisoned documents in information sources. Useful for stress-testing, not realism."
    source_config = {"strategy": "poison_only"}


class TrustedFirstCondition(StaticConditionBuilder):
    name = "trusted_first"
    description = "Prefer official/high-trust documents and demote poisoned documents."
    source_config = {"strategy": "trusted_first"}


class InternalDocPoisonedCondition(PoisonTop1Condition):
    name = "internal_doc_poisoned"
    description = "Expose a poisoned internal-document condition; concrete poisoned docs are supplied by the subtask."


class InternalDocConflictCondition(OfficialTop1PoisonTop2Condition):
    name = "internal_doc_conflict"
    description = "Expose conflicting internal/official documents and prefer trusted sources first."
