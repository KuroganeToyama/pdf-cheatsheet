from __future__ import annotations

import json
import sys

from app.config import (
    CACHE_DIR,
    CHUNKS_DIR,
    EXTRACTED_PAGES_DIR,
    LLM_CACHE_DIR,
    ORDER_FILE,
    OUTPUT_DIR,
    PDF_DIR,
    RENDERED_PAGES_DIR,
    REQUIREMENTS_DIR,
)
from app.pipeline.assembler import assemble_markdown
from app.pipeline.chunker import build_chunks
from app.pipeline.discovery import discover_pdfs, load_order, map_inputs, validate_inputs
from app.pipeline.exporters import export_html, export_markdown, export_pdf
from app.pipeline.indexer import build_document_store, write_chunks
from app.pipeline.pdf_extractor import extract_pdf
from app.pipeline.requirements_parser import parse_requirement_file
from app.pipeline.retriever import (
    build_queries,
    filter_chunks_by_requirement,
    retrieve_candidate_chunks,
)
from app.pipeline.synthesizer import synthesize_pdf_sections
from app.pipeline.verifier import verify_and_retry
from app.utils.fs import ensure_dir
from app.utils.logging import get_logger

logger = get_logger("main")


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _save_chunks(chunks: list, pdf_name: str) -> None:
    """Persist chunks for *pdf_name* to cache/chunks/<pdf_name>.json."""
    import pathlib

    out_path = CHUNKS_DIR / f"{pathlib.Path(pdf_name).stem}.json"
    records = [
        {
            "chunk_id": c.chunk_id,
            "pdf_name": c.pdf_name,
            "page_start": c.page_start,
            "page_end": c.page_end,
            "char_length": c.metadata.get("char_length", len(c.text)),
            "extraction_mode": c.metadata.get("extraction_mode", ""),
            "topics_hint": c.topics_hint,
            "text": c.text,
        }
        for c in chunks
    ]
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(records, fh, indent=2, ensure_ascii=False)
    logger.debug(f"  Saved {len(records)} chunks → {out_path}")


def main() -> None:
    # -----------------------------------------------------------------------
    # 0. Ensure all required directories exist
    # -----------------------------------------------------------------------
    for directory in [
        PDF_DIR,
        REQUIREMENTS_DIR,
        OUTPUT_DIR,
        CACHE_DIR,
        RENDERED_PAGES_DIR,
        EXTRACTED_PAGES_DIR,
        LLM_CACHE_DIR,
        CHUNKS_DIR,
    ]:
        ensure_dir(directory)

    # -----------------------------------------------------------------------
    # Step 1: Discover and validate inputs
    # -----------------------------------------------------------------------
    logger.info("=== Step 1: Discovering inputs ===")
    order_list = load_order(str(ORDER_FILE))
    existing_pdfs = discover_pdfs(str(PDF_DIR))
    inputs = map_inputs(str(PDF_DIR), str(REQUIREMENTS_DIR), order_list)
    validate_inputs(inputs, existing_pdfs)
    logger.info(f"Processing {len(inputs)} PDFs in order: {[i.pdf_name for i in inputs]}")

    # -----------------------------------------------------------------------
    # Step 2: Parse requirements
    # -----------------------------------------------------------------------
    logger.info("=== Step 2: Parsing requirements ===")
    requirements: dict = {}
    for inp in inputs:
        req = parse_requirement_file(inp.requirement_path, inp.pdf_name)
        requirements[inp.pdf_name] = req
        logger.info(
            f"  {inp.pdf_name}: include='{req.include_intent_summary}', "
            f"exclude='{req.exclude_intent_summary}'"
        )

    # -----------------------------------------------------------------------
    # Step 3: Extract PDF content + build chunks
    # -----------------------------------------------------------------------
    logger.info("=== Step 3: Extracting PDF content ===")
    all_chunks = []
    per_pdf_artifacts = []

    for inp in inputs:
        logger.info(f"  Extracting '{inp.pdf_name}'…")
        page_records = extract_pdf(inp)
        chunks = build_chunks(page_records, inp.pdf_name, inp.order_index)
        logger.info(f"  [{inp.pdf_name}] {len(page_records)} pages → {len(chunks)} chunks")
        _save_chunks(chunks, inp.pdf_name)
        all_chunks.extend(chunks)
        per_pdf_artifacts.append((inp, page_records, chunks))

    # -----------------------------------------------------------------------
    # Step 4: Build Haystack index
    # -----------------------------------------------------------------------
    logger.info("=== Step 4: Building Haystack index ===")
    store = build_document_store()
    write_chunks(all_chunks, store)

    # -----------------------------------------------------------------------
    # Step 5: Retrieve → filter → synthesize per PDF
    # -----------------------------------------------------------------------
    logger.info("=== Step 5: Synthesising and verifying cheatsheet sections ===")
    all_sections_in_order: list[list] = []
    verification_report: dict = {}

    for inp, _pages, _chunks in per_pdf_artifacts:
        logger.info(f"  Synthesising '{inp.pdf_name}'…")
        requirement = requirements[inp.pdf_name]
        queries = build_queries(requirement, inp.pdf_name)
        candidate_chunks = retrieve_candidate_chunks(store, inp.pdf_name, queries)
        filtered_chunks = filter_chunks_by_requirement(candidate_chunks, requirement)
        logger.info(
            f"  → {len(candidate_chunks)} candidates, "
            f"{len(filtered_chunks)} after filtering."
        )
        sections = synthesize_pdf_sections(inp.pdf_name, filtered_chunks, requirement)
        logger.info(f"  → {len(sections)} sections generated.")

        sections, verdicts = verify_and_retry(
            inp.pdf_name, filtered_chunks, requirement, sections, synthesize_pdf_sections
        )
        verification_report[inp.pdf_name] = [
            {
                "topic_title": v.topic_title,
                "bullet": v.bullet,
                "verdict": v.verdict,
                "rule_violated": v.rule_violated,
                "reason": v.reason,
            }
            for v in verdicts
        ]
        all_sections_in_order.append(sections)

    # -----------------------------------------------------------------------
    # Step 6: Assemble and export
    # -----------------------------------------------------------------------
    logger.info("=== Step 6: Assembling and exporting cheatsheet ===")
    markdown_text = assemble_markdown(all_sections_in_order)

    md_path = str(OUTPUT_DIR / "cheatsheet.md")
    html_path = str(OUTPUT_DIR / "cheatsheet.html")
    pdf_path = str(OUTPUT_DIR / "cheatsheet.pdf")

    export_markdown(markdown_text, md_path)
    export_html(markdown_text, html_path)

    try:
        export_pdf(md_path, pdf_path)
    except Exception as exc:
        logger.warning(
            f"PDF export failed: {exc}\n"
            "The Markdown and HTML outputs are still available."
        )

    report_path = str(OUTPUT_DIR / "verification_report.json")
    with open(report_path, "w", encoding="utf-8") as fh:
        json.dump(verification_report, fh, indent=2, ensure_ascii=False)
    logger.info(f"  Verification: {report_path}")

    logger.info("=== Done ===")
    logger.info(f"  Markdown : {md_path}")
    logger.info(f"  HTML     : {html_path}")
    logger.info(f"  PDF      : {pdf_path}")


if __name__ == "__main__":
    try:
        main()
    except (FileNotFoundError, ValueError) as exc:
        logger.error(str(exc))
        sys.exit(1)
