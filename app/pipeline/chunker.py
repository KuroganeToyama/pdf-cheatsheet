from __future__ import annotations

import re
import uuid

from app.config import CHUNK_TARGET_CHARS, CHUNK_OVERLAP_CHARS
from app.models import ChunkRecord, PageRecord
from app.utils.logging import get_logger

logger = get_logger(__name__)

# Matches Markdown-style headings (# … ####)
_MD_HEADING_RE = re.compile(r"(?=^#{1,4}\s)", re.MULTILINE)
# Matches page boundary markers injected during concatenation
_PAGE_MARKER_RE = re.compile(r"(?=^--- Page \d+ ---)", re.MULTILINE)
_PAGE_NUM_RE = re.compile(r"--- Page (\d+) ---")


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def build_chunks(
    page_records: list[PageRecord],
    pdf_name: str,
    order_index: int,
) -> list[ChunkRecord]:
    """Convert a list of PageRecords into retrieval-friendly ChunkRecords.

    Strategy
    --------
    1. Concatenate page texts with ``--- Page N ---`` boundary markers.
    2. Split by Markdown headings and page markers to get natural segments.
    3. Merge small segments and split oversized ones to hit the target size.
    4. Attach metadata (page range, extraction mode, order index).
    """
    if not page_records:
        return []

    # Build full concatenated text with page markers
    parts: list[str] = []
    page_boundaries: list[tuple[int, int]] = []  # (start_offset, page_number)
    offset = 0

    for rec in page_records:
        marker_line = f"--- Page {rec.page_number} ---\n"
        content = f"{marker_line}{rec.raw_text}\n\n"
        page_boundaries.append((offset, rec.page_number))
        parts.append(content)
        offset += len(content)

    full_text = "".join(parts)

    # Split into natural segments by headings and page markers
    segments = _split_into_segments(full_text)

    # Merge/split segments to target size
    raw_chunks = _size_segments(segments, CHUNK_TARGET_CHARS, CHUNK_OVERLAP_CHARS)

    # Build ChunkRecord objects
    chunks: list[ChunkRecord] = []
    for text in raw_chunks:
        if not text.strip():
            continue
        pages = _extract_page_numbers(text)
        chunk_id = uuid.uuid4().hex[:8]
        extraction_mode = _infer_mode(pages, page_records)
        chunks.append(
            ChunkRecord(
                chunk_id=chunk_id,
                pdf_name=pdf_name,
                page_start=pages[0] if pages else 0,
                page_end=pages[-1] if pages else 0,
                text=text.strip(),
                topics_hint=_extract_topic_hints(text),
                order_index=order_index,
                metadata={
                    "extraction_mode": extraction_mode,
                    "char_length": len(text),
                },
            )
        )

    logger.info(
        f"  [{pdf_name}] {len(page_records)} pages → {len(chunks)} chunks"
    )
    return chunks


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _split_into_segments(text: str) -> list[str]:
    """Split text by Markdown headings and page marker lines."""
    # Split by headings
    by_heading = _MD_HEADING_RE.split(text)
    # Further split each heading-block by page markers
    result: list[str] = []
    for block in by_heading:
        result.extend(_PAGE_MARKER_RE.split(block))
    return [s for s in result if s.strip()]


def _size_segments(
    segments: list[str], target: int, overlap: int
) -> list[str]:
    """Merge small segments and split large ones to produce target-sized chunks."""
    chunks: list[str] = []
    current = ""

    for seg in segments:
        if not seg.strip():
            continue
        if len(current) + len(seg) <= target:
            current = (current + "\n\n" + seg).lstrip()
        else:
            if current:
                chunks.append(current)
                # Carry an overlap tail into the next chunk
                tail = current[-overlap:] if len(current) > overlap else current
                current = tail + "\n\n" + seg
            else:
                # Segment alone exceeds target — split by paragraph
                paragraphs = seg.split("\n\n")
                temp = ""
                for para in paragraphs:
                    if len(temp) + len(para) + 2 <= target:
                        temp = (temp + "\n\n" + para).lstrip()
                    else:
                        if temp:
                            chunks.append(temp)
                        temp = para
                current = temp

    if current.strip():
        chunks.append(current)

    return chunks


def _extract_page_numbers(text: str) -> list[int]:
    """Extract all page numbers mentioned in chunk boundary markers."""
    return [int(n) for n in _PAGE_NUM_RE.findall(text)]


def _extract_topic_hints(text: str) -> list[str]:
    """Return up to five Markdown heading texts found in the chunk."""
    headings = re.findall(r"^(#{1,4}\s+.+)$", text, re.MULTILINE)
    return [h.lstrip("#").strip() for h in headings[:5]]


def _infer_mode(pages: list[int], page_records: list[PageRecord]) -> str:
    """Return the extraction mode for this chunk ('text', 'vision', 'mixed')."""
    if not pages:
        return "text"
    page_set = set(pages)
    modes = {rec.extraction_mode for rec in page_records if rec.page_number in page_set}
    if len(modes) == 1:
        return modes.pop()
    return "mixed" if modes else "text"
