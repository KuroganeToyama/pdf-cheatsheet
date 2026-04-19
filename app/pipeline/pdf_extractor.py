from __future__ import annotations

import re
from pathlib import Path

import fitz  # PyMuPDF

from app.config import CACHE_DIR
from app.models import PageRecord, PdfInput
from app.pipeline.page_classifier import should_use_vision, classify_extraction_quality
from app.utils.fs import ensure_dir
from app.utils.logging import get_logger

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def extract_pdf(pdf_input: PdfInput) -> list[PageRecord]:
    """Extract text from every page of a PDF, falling back to vision as needed."""
    from app.pipeline.vision_extractor import (
        render_page_to_image,
        extract_text_from_page_image,
        extract_supplement_from_page_image,
    )

    image_dir = CACHE_DIR / "rendered_pages" / Path(pdf_input.pdf_name).stem
    ensure_dir(image_dir)

    records: list[PageRecord] = []
    doc = fitz.open(pdf_input.pdf_path)
    try:
        for page_idx in range(len(doc)):
            page = doc[page_idx]
            page_number = page_idx + 1
            raw_text = extract_page_text(page)
            norm_text = normalize_extracted_text(raw_text)

            if should_use_vision(norm_text):
                image_path = str(image_dir / f"page_{page_number}.png")
                try:
                    render_page_to_image(pdf_input.pdf_path, page_idx, image_path)
                    vision_text = extract_text_from_page_image(image_path)
                    records.append(PageRecord(
                        pdf_name=pdf_input.pdf_name,
                        page_number=page_number,
                        extraction_mode="vision",
                        raw_text=vision_text,
                        text_length=len(vision_text),
                        extraction_quality_flags=["vision_fallback"],
                        source_image_path=image_path,
                    ))
                except Exception as exc:
                    logger.warning(
                        f"  [{pdf_input.pdf_name}] Page {page_number}: "
                        f"vision extraction failed ({exc}). Using raw text."
                    )
                    flags = classify_extraction_quality(norm_text) + ["vision_failed"]
                    records.append(PageRecord(
                        pdf_name=pdf_input.pdf_name,
                        page_number=page_number,
                        extraction_mode="text",
                        raw_text=norm_text,
                        text_length=len(norm_text),
                        extraction_quality_flags=flags,
                        source_image_path=None,
                    ))
            else:
                # Sufficient text — also extract visual elements from the image
                # and combine them so diagrams/tables/formulas are not lost.
                image_path = str(image_dir / f"page_{page_number}.png")
                combined_text = norm_text
                flags = classify_extraction_quality(norm_text)
                extraction_mode = "text"
                try:
                    render_page_to_image(pdf_input.pdf_path, page_idx, image_path)
                    supplement = extract_supplement_from_page_image(image_path)
                    if supplement:
                        combined_text = norm_text + "\n\n--- Vision Supplement ---\n" + supplement
                        extraction_mode = "combined"
                except Exception as exc:
                    logger.warning(
                        f"  [{pdf_input.pdf_name}] Page {page_number}: "
                        f"vision supplement failed ({exc}). Using text only."
                    )
                    image_path = None
                records.append(PageRecord(
                    pdf_name=pdf_input.pdf_name,
                    page_number=page_number,
                    extraction_mode=extraction_mode,
                    raw_text=combined_text,
                    text_length=len(combined_text),
                    extraction_quality_flags=flags,
                    source_image_path=image_path if extraction_mode == "combined" else None,
                ))
    finally:
        doc.close()

    return records


def extract_page_text(page) -> str:
    """Extract text from a PyMuPDF page object."""
    return page.get_text("text")


def normalize_extracted_text(text: str) -> str:
    """Normalise line endings and collapse excessive whitespace."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
