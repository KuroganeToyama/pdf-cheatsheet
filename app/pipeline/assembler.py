from __future__ import annotations

from pathlib import Path

from app.models import CheatsheetSection
from app.utils.markdown import clean_markdown
from app.utils.logging import get_logger

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def assemble_markdown(sections_by_pdf: list[list[CheatsheetSection]]) -> str:
    """Concatenate per-PDF sections in order and return the full cheatsheet
    as a Markdown string.

    Structure
    ---------
    ::

        # Cheatsheet

        ## <PDF Name>: <Topic Title>
        - bullet
        - bullet

        ## <PDF Name>: <Other Topic>
        - bullet
    """
    lines: list[str] = ["# Cheatsheet", ""]

    for pdf_sections in sections_by_pdf:
        if not pdf_sections:
            continue
        for section in pdf_sections:
            pdf_label = _pdf_label(section.pdf_name)
            lines.append(f"## {pdf_label}: {section.topic_title}")
            lines.append("")
            for bullet in section.bullets:
                bullet = bullet.strip()
                if not bullet.startswith("- "):
                    bullet = f"- {bullet}"
                lines.append(bullet)
            lines.append("")

    return clean_markdown("\n".join(lines))


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _pdf_label(pdf_name: str) -> str:
    """Convert a PDF filename into a human-readable label."""
    stem = Path(pdf_name).stem
    return stem.replace("_", " ").replace("-", " ").title()
