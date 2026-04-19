from __future__ import annotations

import os
from pathlib import Path

from app.models import PdfInput
from app.utils.logging import get_logger

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def load_order(order_path: str) -> list[str]:
    """Read order.txt and return an ordered list of PDF filenames."""
    path = Path(order_path)
    if not path.exists():
        raise FileNotFoundError(
            f"order.txt not found at '{order_path}'. "
            "Create requirements/order.txt with one PDF filename per line."
        )
    lines = path.read_text(encoding="utf-8").splitlines()
    return [
        line.strip()
        for line in lines
        if line.strip() and not line.strip().startswith("#")
    ]


def discover_pdfs(pdf_dir: str) -> list[str]:
    """Return the list of PDF filenames present in *pdf_dir*."""
    if not Path(pdf_dir).is_dir():
        raise FileNotFoundError(f"PDF directory not found: '{pdf_dir}'")
    return [
        f for f in os.listdir(pdf_dir)
        if f.lower().endswith(".pdf")
    ]


def map_inputs(pdf_dir: str, req_dir: str, order_list: list[str]) -> list[PdfInput]:
    """Build PdfInput objects for each filename in *order_list*."""
    inputs: list[PdfInput] = []
    for idx, pdf_name in enumerate(order_list):
        pdf_path = str(Path(pdf_dir) / pdf_name)
        base_name = Path(pdf_name).stem
        req_txt = Path(req_dir) / f"{base_name}.txt"
        requirement_path = str(req_txt) if req_txt.exists() else None
        inputs.append(
            PdfInput(
                pdf_name=pdf_name,
                pdf_path=pdf_path,
                order_index=idx,
                requirement_path=requirement_path,
            )
        )
    return inputs


def validate_inputs(inputs: list[PdfInput], existing_pdfs: list[str]) -> None:
    """Validate ordering and file-existence constraints.

    Raises
    ------
    ValueError
        On duplicate entries in order.txt or on PDFs present in ``pdfs/``
        but absent from order.txt.
    FileNotFoundError
        When a PDF listed in order.txt does not exist on disk.
    """
    seen: set[str] = set()
    for inp in inputs:
        if inp.pdf_name in seen:
            raise ValueError(
                f"Duplicate entry in order.txt: '{inp.pdf_name}'. "
                "Each PDF filename must appear exactly once."
            )
        seen.add(inp.pdf_name)

        if not Path(inp.pdf_path).exists():
            raise FileNotFoundError(
                f"PDF listed in order.txt does not exist on disk: '{inp.pdf_path}'"
            )

    order_set = {inp.pdf_name for inp in inputs}
    for pdf in existing_pdfs:
        if pdf not in order_set:
            raise ValueError(
                f"'{pdf}' exists in pdfs/ but is not listed in order.txt. "
                "Add it to requirements/order.txt or remove it from pdfs/."
            )
