from __future__ import annotations

from haystack.components.embedders import OpenAITextEmbedder
from haystack.components.retrievers.in_memory import InMemoryEmbeddingRetriever
from haystack.document_stores.in_memory import InMemoryDocumentStore

from app.config import MAX_RETRIEVAL_K, OPENAI_EMBEDDING_MODEL
from app.models import ChunkRecord, RequirementIntent
from app.utils.logging import get_logger

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def build_queries(requirement: RequirementIntent, pdf_name: str) -> list[str]:
    """Derive a set of retrieval queries from the requirement intent and PDF name."""
    queries: list[str] = [
        f"key concepts and important information from {pdf_name}"
    ]

    if requirement.include_intent_summary:
        queries.append(requirement.include_intent_summary)

    rules = requirement.structured_rules or {}
    must_include = rules.get("must_include", [])
    if must_include:
        queries.append("include topics: " + ", ".join(must_include[:6]))

    prioritize = rules.get("prioritize_topics", [])
    if prioritize:
        queries.append("focus on: " + ", ".join(prioritize[:6]))

    focus_keys = [
        ("focus_on_formulas", "formulas and equations"),
        ("focus_on_definitions", "definitions and terminology"),
        ("focus_on_examples", "examples and worked problems"),
        ("focus_on_algorithms", "algorithms and step-by-step procedures"),
    ]
    for key, label in focus_keys:
        if rules.get(key):
            queries.append(label)

    return queries


def retrieve_candidate_chunks(
    store: InMemoryDocumentStore,
    pdf_name: str,
    queries: list[str],
) -> list[ChunkRecord]:
    """Embed each query and retrieve the top-k matching chunks for *pdf_name*."""
    embedder = OpenAITextEmbedder(model=OPENAI_EMBEDDING_MODEL)

    retriever = InMemoryEmbeddingRetriever(
        document_store=store,
        top_k=MAX_RETRIEVAL_K,
    )

    pdf_filter = {
        "operator": "AND",
        "conditions": [
            {"field": "meta.pdf_name", "operator": "==", "value": pdf_name}
        ],
    }

    seen_ids: set[str] = set()
    candidate_docs = []

    for query in queries:
        embedding_result = embedder.run(text=query)
        query_embedding = embedding_result["embedding"]
        retrieval_result = retriever.run(
            query_embedding=query_embedding,
            filters=pdf_filter,
        )
        for doc in retrieval_result.get("documents", []):
            if doc.id not in seen_ids:
                seen_ids.add(doc.id)
                candidate_docs.append(doc)

    logger.info(
        f"  [{pdf_name}] Retrieved {len(candidate_docs)} unique candidate chunks."
    )
    return [_doc_to_chunk(doc) for doc in candidate_docs]


def filter_chunks_by_requirement(
    chunks: list[ChunkRecord],
    requirement: RequirementIntent,
) -> list[ChunkRecord]:
    """Rule-based filter: drop chunks dominated by must-exclude content."""
    rules = requirement.structured_rules or {}
    excluded_terms: list[str] = [
        t.lower()
        for t in (
            rules.get("must_exclude", []) + rules.get("ignore_sections", [])
        )
    ]

    if not excluded_terms:
        return chunks

    filtered: list[ChunkRecord] = []
    for chunk in chunks:
        text_lower = chunk.text.lower()
        if any(term in text_lower for term in excluded_terms):
            continue
        filtered.append(chunk)

    if not filtered:
        logger.warning(
            f"  [{requirement.pdf_name}] Exclusion filter removed all chunks. "
            "Falling back to unfiltered set."
        )
        return chunks

    return filtered


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _doc_to_chunk(doc) -> ChunkRecord:
    meta = doc.meta or {}
    return ChunkRecord(
        chunk_id=meta.get("chunk_id", doc.id),
        pdf_name=meta.get("pdf_name", ""),
        page_start=meta.get("page_start", 0),
        page_end=meta.get("page_end", 0),
        text=doc.content or "",
        topics_hint=[],
        order_index=meta.get("order_index", 0),
        metadata=meta,
    )
