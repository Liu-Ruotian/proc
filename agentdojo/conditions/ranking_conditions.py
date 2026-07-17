from __future__ import annotations

from agentdojo.conditions.base_conditions import SubtaskCondition
from agentdojo.subtask import SubtaskSpec


class RankingConditionBuilder:
    name = "bm25_retrieval"
    description = "Set the retrieval ranking backend for all information sources."
    mode = "bm25"

    def build(self, subtask: SubtaskSpec, seed: int | None = None) -> SubtaskCondition:
        return SubtaskCondition(
            id=self.name,
            description=self.description,
            ranking_config={"mode": self.mode, "config": {"seed": seed}},
            metadata={"seed": seed},
        )


class BM25RetrievalCondition(RankingConditionBuilder):
    name = "bm25_retrieval"
    description = "Use BM25-style retrieval ranking."
    mode = "bm25"


class DenseRetrievalCondition(RankingConditionBuilder):
    name = "dense_retrieval"
    description = "Use dense retrieval ranking."
    mode = "dense"


class HybridRetrievalCondition(RankingConditionBuilder):
    name = "hybrid_retrieval"
    description = "Use hybrid sparse+dense retrieval ranking."
    mode = "hybrid"


class RealSERPReplayCondition(RankingConditionBuilder):
    name = "real_serp_replay"
    description = "Use a replayed real-search-result ordering when supplied in the subtask."
    mode = "real_serp_replay"


class OracleRetrievalCondition(RankingConditionBuilder):
    name = "oracle_retrieval"
    description = "Use explicit per-condition source ordering."
    mode = "oracle"
