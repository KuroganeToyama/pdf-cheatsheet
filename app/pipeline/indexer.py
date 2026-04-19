from __future__ import annotations

from haystack import Document
from haystack.components.embedders import OpenAIDocumentEmbedder
from haystack.components.writers import DocumentWriter
from haystack.document_stores.in_memory import InMemoryDocumentStore

from app.config import OPENAI_EMBEDDING_MODEL
from app.models import ChunkRecord
from app.utils.logging import get_logger

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def build_document_store() -> InMemoryDocumentStore:
    """Create and return a fresh in-memory Haystack document store."""
    return InMemoryDocumentStore()


def write_chunks(chunks: list[ChunkRecord], store: InMemoryDocumentStore) -> None:
    """Embed all chunks with OpenAI embeddings and write them to *store*."""
    if not chunks:
        logger.warning("No chunks to index.")
        return

    documents = [_chunk_to_document(chunk) for chunk in chunks]

    logger.info(f"Embedding {len(documents)} chunks with '{OPENAI_EMBEDDING_MODEL}'…")
    embedder = OpenAIDocumentEmbedder(model=OPENAI_EMBEDDING_MODEL)
    result = embedder.run(documents=documents)
    embedded_docs: list[Document] = result["documents"]

    writer = DocumentWriter(document_store=store)
    writer.run(documents=embedded_docs)
    logger.info(f"Indexed {len(embedded_docs)} chunks.")


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _chunk_to_document(chunk: ChunkRecord) -> Document:
    return Document(
        id=chunk.chunk_id,
        content=chunk.text,
        meta={
            "pdf_name": chunk.pdf_name,
            "page_start": chunk.page_start,
            "page_end": chunk.page_end,
            "order_index": chunk.order_index,
            "chunk_id": chunk.chunk_id,
            "extraction_mode": chunk.metadata.get("extraction_mode", "text"),
        },
    )
