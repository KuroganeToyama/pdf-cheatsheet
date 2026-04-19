from __future__ import annotations

import subprocess
from pathlib import Path

import markdown as md_lib

from app.utils.fs import ensure_dir, write_text_file
from app.utils.logging import get_logger

logger = get_logger(__name__)

_HTML_TEMPLATE = """\
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Cheatsheet</title>
  <style>
    body {{
      font-family: system-ui, -apple-system, sans-serif;
      max-width: 900px;
      margin: 40px auto;
      padding: 0 24px;
      color: #222;
      line-height: 1.6;
    }}
    h1 {{ border-bottom: 2px solid #333; padding-bottom: 6px; }}
    h2 {{ color: #1a1a6e; margin-top: 2em; }}
    li {{ margin: 4px 0; }}
    code {{ background: #f4f4f4; padding: 2px 5px; border-radius: 3px; font-size: 0.9em; }}
    pre {{ background: #f4f4f4; padding: 12px; border-radius: 4px; overflow-x: auto; }}
  </style>
</head>
<body>
{body}
</body>
</html>
"""


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def export_markdown(markdown_text: str, path: str) -> None:
    """Write the final cheatsheet Markdown to *path*."""
    ensure_dir(Path(path).parent)
    write_text_file(path, markdown_text)
    logger.info(f"Markdown written → {path}")


def export_html(markdown_text: str, path: str) -> None:
    """Convert Markdown to styled HTML and write to *path*."""
    html_body = md_lib.markdown(
        markdown_text,
        extensions=["extra", "toc", "nl2br"],
    )
    html = _HTML_TEMPLATE.format(body=html_body)
    ensure_dir(Path(path).parent)
    write_text_file(path, html)
    logger.info(f"HTML written → {path}")


def export_pdf(markdown_path: str, pdf_path: str) -> None:
    """Convert a Markdown file to PDF using the ``markdown-pdf`` package.

    Tries the Python ``markdown_pdf`` library first; falls back to the
    ``markdown-pdf`` CLI (Node.js) if the Python package is unavailable.

    Raises
    ------
    RuntimeError
        If both export methods fail.
    """
    ensure_dir(Path(pdf_path).parent)

    # --- Attempt 1: Python markdown-pdf package ---
    try:
        from markdown_pdf import MarkdownPdf, Section  # type: ignore[import]

        md_text = Path(markdown_path).read_text(encoding="utf-8")
        pdf = MarkdownPdf(toc_level=2)
        pdf.add_section(Section(md_text))
        pdf.save(pdf_path)
        logger.info(f"PDF written → {pdf_path}")
        return
    except ImportError:
        logger.debug("Python markdown-pdf package not found; trying CLI fallback.")
    except Exception as exc:
        logger.warning(f"Python markdown-pdf failed ({exc}); trying CLI fallback.")

    # --- Attempt 2: markdown-pdf CLI (Node.js) ---
    try:
        result = subprocess.run(
            ["markdown-pdf", "-o", pdf_path, markdown_path],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if result.returncode == 0:
            logger.info(f"PDF written (via CLI) → {pdf_path}")
            return
        raise RuntimeError(result.stderr.strip())
    except FileNotFoundError:
        raise RuntimeError(
            "Neither the Python 'markdown-pdf' package nor the 'markdown-pdf' "
            "CLI is available. Install one of them:\n"
            "  pip install markdown-pdf\n"
            "  npm install -g markdown-pdf"
        )
