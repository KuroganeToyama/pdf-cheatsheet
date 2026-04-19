from __future__ import annotations

import base64

import fitz  # PyMuPDF
from openai import OpenAI
from tenacity import retry, stop_after_attempt, wait_exponential

from app.config import OPENAI_VISION_MODEL, PAGE_RENDER_SCALE, PROMPTS_DIR
from app.utils.fs import read_text_file
from app.utils.logging import get_logger

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def render_page_to_image(pdf_path: str, page_index: int, out_path: str) -> str:
    """Render a single PDF page to a PNG file and return the output path."""
    doc = fitz.open(pdf_path)
    try:
        page = doc[page_index]
        mat = fitz.Matrix(PAGE_RENDER_SCALE, PAGE_RENDER_SCALE)
        pix = page.get_pixmap(matrix=mat)
        pix.save(out_path)
    finally:
        doc.close()
    return out_path


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=2, min=10, max=60))
def extract_text_from_page_image(image_path: str) -> str:
    """Send a rendered page image to the OpenAI vision model and return the
    extracted text faithful to the page content."""
    prompt = read_text_file(str(PROMPTS_DIR / "extract_page_from_image.txt"))

    with open(image_path, "rb") as fh:
        image_b64 = base64.b64encode(fh.read()).decode("utf-8")

    client = OpenAI()
    response = client.chat.completions.create(
        model=OPENAI_VISION_MODEL,
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/png;base64,{image_b64}",
                            "detail": "high",
                        },
                    },
                ],
            }
        ],
        max_tokens=4096,
        temperature=0,
    )
    return response.choices[0].message.content or ""


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=2, min=10, max=60))
def extract_supplement_from_page_image(image_path: str) -> str:
    """Extract only visual/structural content (figures, tables, formulas) from
    a page image to supplement an existing text extraction.

    Returns an empty string if the model reports no visual content.
    """
    prompt = read_text_file(str(PROMPTS_DIR / "extract_page_image_supplement.txt"))

    with open(image_path, "rb") as fh:
        image_b64 = base64.b64encode(fh.read()).decode("utf-8")

    client = OpenAI()
    response = client.chat.completions.create(
        model=OPENAI_VISION_MODEL,
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/png;base64,{image_b64}",
                            "detail": "high",
                        },
                    },
                ],
            }
        ],
        max_tokens=2048,
        temperature=0,
    )
    result = response.choices[0].message.content or ""
    if result.strip() == "[NO VISUAL CONTENT]":
        return ""
    return result


