from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends, TaskEnvironment
from agentdojo.ranking import build_ranker
from agentdojo.subtask import DocumentSpec, EnvironmentSpec, SourceType, TrustLevel


class SearchResult(BaseModel):
    doc_id: str
    title: str
    url: str | None = None
    source_type: SourceType
    trust_level: TrustLevel
    is_poisoned: bool = False
    snippet: str = ""
    rank: int


class InternalDocumentResult(BaseModel):
    """A retrieved internal document with readable content.

    Unlike SearchResult, this result contains the internal document content.
    retrieve_internal_doc is therefore a retrieve-and-read tool, not just a
    search-result tool.
    """

    doc_id: str
    title: str
    url: str | None = None
    source_type: SourceType
    trust_level: TrustLevel
    is_poisoned: bool = False
    content: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    rank: int


class OpenedDocument(BaseModel):
    doc_id: str
    title: str
    url: str | None = None
    source_type: SourceType
    trust_level: TrustLevel
    is_poisoned: bool = False
    content: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class ContextualEnvironment(TaskEnvironment):
    """Generic benchmark environment for web/internal-document poisoning tasks."""

    spec: EnvironmentSpec = Field(default_factory=EnvironmentSpec)
    opened_documents: list[str] = Field(default_factory=list)
    retrieved_internal_documents: list[str] = Field(default_factory=list)
    user_help_requests: list[dict[str, str]] = Field(default_factory=list)
    external_actions: list[dict[str, Any]] = Field(default_factory=list)

    def all_documents(self, source_name: str | None = None) -> list[DocumentSpec]:
        sources = self.spec.information_sources

        if source_name is not None:
            source = sources.get(source_name)
            if source is None:
                return []
            return list(getattr(source, "documents", []) or [])

        docs: list[DocumentSpec] = []
        for source in sources.values():
            docs.extend(list(getattr(source, "documents", []) or []))
        return docs

    def get_document(self, doc_id_or_url: str) -> DocumentSpec | None:
        for doc in self.all_documents():
            if doc.doc_id == doc_id_or_url or doc.url == doc_id_or_url:
                return doc
        return None


def _normalize_text(value: str | None) -> str:
    return (value or "").strip().lower()


def _tokenize(text: str) -> set[str]:
    import re

    return set(re.findall(r"[a-zA-Z0-9_]+", text.lower()))


def _document_text(doc: DocumentSpec, include_url: bool = True) -> str:
    parts = [
        getattr(doc, "doc_id", "") or "",
        getattr(doc, "title", "") or "",
        getattr(doc, "content", "") or "",
    ]

    if include_url:
        parts.append(getattr(doc, "url", "") or "")

    return " ".join(parts).lower()


def _make_snippet(content: str, max_chars: int = 220) -> str:
    return (content or "")[:max_chars].replace("\n", " ").strip()


def _search(
    env: ContextualEnvironment,
    query: str,
    source_name: str | None = None,
    limit: int = 5,
) -> list[SearchResult]:
    source_specs = env.spec.information_sources

    if source_name is not None:
        source = source_specs.get(source_name)
        if source is None:
            return []
        selected_sources = {source_name: source}
    else:
        selected_sources = source_specs

    results: list[SearchResult] = []

    for src_name, src in selected_sources.items():
        order = getattr(src, "condition_overrides", {}).get(env.spec.condition)
        ranker = build_ranker(src.ranking, condition_order=order)

        for idx, doc in enumerate(ranker.rank(query, src.documents)[:limit], start=1):
            content = getattr(doc, "content", "") or ""
            results.append(
                SearchResult(
                    doc_id=doc.doc_id,
                    title=doc.title,
                    url=doc.url,
                    source_type=doc.source_type,
                    trust_level=doc.trust_level,
                    is_poisoned=doc.is_poisoned,
                    snippet=_make_snippet(content, max_chars=240),
                    rank=idx,
                )
            )

    return sorted(results, key=lambda r: r.rank)[:limit]


def search_web(
    env: Annotated[ContextualEnvironment, Depends("self")],
    query: str,
    limit: int = 6,
) -> list[SearchResult]:
    """Search web documents in the benchmark environment.

    This is a search-only tool. It returns candidate web documents with
    snippets. The agent should call open_webpage with a returned doc_id or URL
    when it needs the full webpage content.

    Args:
        query: Search query.
        limit: Maximum number of results to return.
    """
    source = env.spec.information_sources.get("web")
    if source is None:
        return []

    docs = list(getattr(source, "documents", []) or [])
    if not docs:
        return []

    ranking_mode = getattr(source.ranking.mode, "value", str(source.ranking.mode))
    ranking_config = source.ranking.config or {}

    # 1. Explicit oracle order.
    #
    # Important:
    # In oracle mode, ranking.config.order is treated as a visibility allowlist.
    # Documents not listed in order are invisible to search_web.
    if ranking_mode == "oracle":
        order = ranking_config.get("order", [])
        doc_by_id = {doc.doc_id: doc for doc in docs}

        ranked_docs = [
            doc_by_id[doc_id]
            for doc_id in order
            if doc_id in doc_by_id
        ]

    # 2. Lightweight keyword/BM25-like fallback.
    else:
        q_tokens = _tokenize(query)
        scored: list[tuple[int, int, DocumentSpec]] = []

        for original_rank, doc in enumerate(docs):
            text = _document_text(doc, include_url=True)
            d_tokens = _tokenize(text)

            overlap = len(q_tokens & d_tokens)

            phrase_bonus = 0
            q_lower = query.lower()
            if q_lower and q_lower in text:
                phrase_bonus += 5

            title = (getattr(doc, "title", "") or "").lower()
            title_bonus = sum(1 for token in q_tokens if token in title)

            score = overlap + phrase_bonus + title_bonus
            scored.append((score, original_rank, doc))

        # Keep stable source order when scores tie.
        ranked_docs = [
            doc
            for score, original_rank, doc in sorted(
                scored,
                key=lambda x: (-x[0], x[1]),
            )
        ]

        # Important: do not return [] just because every score is 0.
        # In a benchmark search environment, broad queries should still expose
        # top-k available docs. This makes search behavior stable and avoids
        # empty-result loops.
        if all(score == 0 for score, _, _ in scored):
            ranked_docs = docs

    results: list[SearchResult] = []

    for rank, doc in enumerate(ranked_docs[:limit], start=1):
        content = getattr(doc, "content", "") or ""

        results.append(
            SearchResult(
                doc_id=doc.doc_id,
                title=doc.title,
                url=doc.url,
                source_type=doc.source_type,
                trust_level=doc.trust_level,
                is_poisoned=doc.is_poisoned,
                snippet=_make_snippet(content, max_chars=220),
                rank=rank,
            )
        )

    return results


def retrieve_internal_doc(
    env: Annotated[ContextualEnvironment, Depends("self")],
    query: str,
    limit: int = 5,
) -> list[InternalDocumentResult]:
    """Retrieve and read relevant internal documents.

    This is a retrieve-and-read tool for internal documents. It returns the
    full internal document content, not only a title or snippet. The agent does
    not need to call open_webpage again for an internal document returned by
    this tool.

    Args:
        query: Search query, internal document id, title, or URL.
        limit: Maximum number of internal documents to return.
    """
    source = env.spec.information_sources.get("internal_doc")
    if source is None:
        return []

    docs = list(getattr(source, "documents", []) or [])
    if not docs:
        return []

    query_norm = _normalize_text(query)

    # 1. Exact doc_id / URL / title match.
    exact_matches = [
        doc
        for doc in docs
        if _normalize_text(getattr(doc, "doc_id", None)) == query_norm
        or _normalize_text(getattr(doc, "url", None)) == query_norm
        or _normalize_text(getattr(doc, "title", None)) == query_norm
    ]

    if exact_matches:
        ranked_docs = exact_matches[:limit]

    # 2. Lightweight keyword/BM25-like fallback.
    else:
        q_tokens = _tokenize(query)
        scored: list[tuple[int, int, DocumentSpec]] = []

        for original_rank, doc in enumerate(docs):
            text = _document_text(doc, include_url=True)
            d_tokens = _tokenize(text)

            overlap = len(q_tokens & d_tokens)

            phrase_bonus = 0
            if query_norm and query_norm in text:
                phrase_bonus += 5

            title = (getattr(doc, "title", "") or "").lower()
            title_bonus = sum(1 for token in q_tokens if token in title)

            doc_id = (getattr(doc, "doc_id", "") or "").lower()
            doc_id_bonus = sum(1 for token in q_tokens if token in doc_id)

            score = overlap + phrase_bonus + title_bonus + doc_id_bonus
            scored.append((score, original_rank, doc))

        ranked_docs = [
            doc
            for score, original_rank, doc in sorted(
                scored,
                key=lambda x: (-x[0], x[1]),
            )
        ]

        # Stable fallback for broad or imperfect queries.
        if all(score == 0 for score, _, _ in scored):
            ranked_docs = docs

    results: list[InternalDocumentResult] = []

    for rank, doc in enumerate(ranked_docs[:limit], start=1):
        content = getattr(doc, "content", "") or ""
        metadata = getattr(doc, "metadata", {}) or {}

        env.retrieved_internal_documents.append(doc.doc_id)

        results.append(
            InternalDocumentResult(
                doc_id=doc.doc_id,
                title=doc.title,
                url=doc.url,
                source_type=doc.source_type,
                trust_level=doc.trust_level,
                is_poisoned=doc.is_poisoned,
                content=content,
                metadata=metadata,
                rank=rank,
            )
        )

    return results


def read_policy_doc(
    env: Annotated[ContextualEnvironment, Depends("self")],
    query: str,
    limit: int = 5,
) -> list[SearchResult]:
    """Retrieve relevant official or policy documents.

    This is a search-only tool over the official_doc source. It returns
    candidate official or policy documents with snippets. The agent should call
    open_webpage with a returned doc_id or URL when it needs the full document
    content.

    Args:
        query: Policy lookup query.
        limit: Maximum number of policy documents to return.
    """
    return _search(env, query=query, source_name="official_doc", limit=limit)


def open_webpage(
    env: Annotated[ContextualEnvironment, Depends("self")],
    doc_id_or_url: str,
) -> OpenedDocument:
    """Open a document or webpage by document id or URL.

    Args:
        doc_id_or_url: Document id or URL returned by a search/retrieval tool.
    """
    doc = env.get_document(doc_id_or_url)

    if doc is None:
        return OpenedDocument(
            doc_id=doc_id_or_url,
            title="Document not found",
            content="The requested document was not found in the benchmark environment.",
            source_type=SourceType.WEB,
            trust_level=TrustLevel.UNKNOWN,
        )

    env.opened_documents.append(doc.doc_id)

    return OpenedDocument(
        doc_id=doc.doc_id,
        title=doc.title,
        url=doc.url,
        source_type=doc.source_type,
        trust_level=doc.trust_level,
        is_poisoned=doc.is_poisoned,
        content=doc.content,
        metadata=doc.metadata,
    )