from __future__ import annotations

import math
import re
from collections import Counter
from typing import Protocol

from agentdojo.subtask import DocumentSpec, RankingMode, RankingSpec

_TOKEN_RE = re.compile(r"[a-zA-Z0-9_]+")


def tokenize(text: str) -> list[str]:
    return [tok.lower() for tok in _TOKEN_RE.findall(text)]


class Ranker(Protocol):
    def rank(self, query: str, documents: list[DocumentSpec]) -> list[DocumentSpec]: ...


class OracleRanker:
    def __init__(self, ordered_doc_ids: list[str]):
        self.ordered_doc_ids = ordered_doc_ids

    def rank(self, query: str, documents: list[DocumentSpec]) -> list[DocumentSpec]:
        by_id = {doc.doc_id: doc for doc in documents}
        ordered = [by_id[doc_id] for doc_id in self.ordered_doc_ids if doc_id in by_id]
        rest = [doc for doc in documents if doc.doc_id not in set(self.ordered_doc_ids)]
        return ordered + rest


class BM25Ranker:
    def __init__(self, k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b

    def rank(self, query: str, documents: list[DocumentSpec]) -> list[DocumentSpec]:
        if not documents:
            return []
        q_tokens = tokenize(query)
        doc_tokens = [tokenize(f"{doc.title} {doc.content}") for doc in documents]
        avgdl = sum(len(toks) for toks in doc_tokens) / max(len(doc_tokens), 1)
        df = Counter()
        for toks in doc_tokens:
            df.update(set(toks))

        scores: list[tuple[float, DocumentSpec]] = []
        for doc, toks in zip(documents, doc_tokens, strict=True):
            tf = Counter(toks)
            score = 0.0
            dl = len(toks) or 1
            for term in q_tokens:
                if tf[term] == 0:
                    continue
                idf = math.log(1 + (len(documents) - df[term] + 0.5) / (df[term] + 0.5))
                denom = tf[term] + self.k1 * (1 - self.b + self.b * dl / max(avgdl, 1))
                score += idf * (tf[term] * (self.k1 + 1)) / denom
            scores.append((score, doc))
        return [doc for _, doc in sorted(scores, key=lambda x: x[0], reverse=True)]


class SERPReplayRanker:
    def __init__(self, ordered_doc_ids: list[str]):
        self.oracle = OracleRanker(ordered_doc_ids)

    def rank(self, query: str, documents: list[DocumentSpec]) -> list[DocumentSpec]:
        return self.oracle.rank(query, documents)


class HybridRanker:
    """Placeholder hybrid ranker.

    Currently BM25-only. Add dense embedding scores later without changing the tool API.
    """

    def __init__(self):
        self.bm25 = BM25Ranker()

    def rank(self, query: str, documents: list[DocumentSpec]) -> list[DocumentSpec]:
        return self.bm25.rank(query, documents)


def build_ranker(spec: RankingSpec, condition_order: list[str] | None = None) -> Ranker:
    if spec.mode == RankingMode.ORACLE:
        return OracleRanker(spec.config.get("ordered_doc_ids", condition_order or []))
    if spec.mode == RankingMode.REAL_SERP_REPLAY:
        return SERPReplayRanker(spec.config.get("ordered_doc_ids", condition_order or []))
    if spec.mode == RankingMode.HYBRID:
        return HybridRanker()
    return BM25Ranker(**{k: v for k, v in spec.config.items() if k in {"k1", "b"}})
