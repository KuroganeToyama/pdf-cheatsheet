from __future__ import annotations

import json
import re
from pathlib import Path

from openai import OpenAI
from tenacity import retry, stop_after_attempt, wait_exponential

from app.config import OPENAI_CHAT_MODEL, PROMPTS_DIR
from app.models import RequirementIntent
from app.utils.fs import read_text_file
from app.utils.logging import get_logger

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def parse_requirement_file(path: str | None, pdf_name: str) -> RequirementIntent:
    """Parse a requirement file (or return a permissive default if absent)."""
    if path is None or not Path(path).exists():
        return RequirementIntent(
            pdf_name=pdf_name,
            raw_text=None,
            include_text=None,
            exclude_text=None,
            include_intent_summary=None,
            exclude_intent_summary=None,
            structured_rules=_default_rules(),
        )

    raw_text = read_text_file(path)
    if not raw_text.strip():
        return RequirementIntent(
            pdf_name=pdf_name,
            raw_text=raw_text,
            include_text=None,
            exclude_text=None,
            include_intent_summary=None,
            exclude_intent_summary=None,
            structured_rules=_default_rules(),
        )

    include_text, exclude_text = split_include_exclude(raw_text)
    return normalize_requirement_intent(pdf_name, raw_text, include_text, exclude_text)


def split_include_exclude(raw_text: str) -> tuple[str | None, str | None]:
    """Use regex to detect explicit Include: / Exclude: sections."""
    # Match "Include: ..." up until "Exclude:" or end-of-string
    include_match = re.search(
        r"(?im)^include\s*:\s*(.*?)(?=^exclude\s*:|$)",
        raw_text,
        re.DOTALL,
    )
    exclude_match = re.search(
        r"(?im)^exclude\s*:\s*(.*?)(?=^include\s*:|$)",
        raw_text,
        re.DOTALL,
    )

    include_text = include_match.group(1).strip() if include_match else None
    exclude_text = exclude_match.group(1).strip() if exclude_match else None

    # If no structured sections found, treat the whole text as include guidance
    if include_text is None and exclude_text is None:
        stripped = raw_text.strip()
        include_text = stripped if stripped else None

    return include_text, exclude_text


def normalize_requirement_intent(
    pdf_name: str,
    raw_text: str,
    include_text: str | None,
    exclude_text: str | None,
) -> RequirementIntent:
    """Call OpenAI to produce structured intent; fall back gracefully."""
    try:
        intent_data = _call_openai_for_intent(raw_text, include_text, exclude_text)
        return RequirementIntent(
            pdf_name=pdf_name,
            raw_text=raw_text,
            include_text=include_text,
            exclude_text=exclude_text,
            include_intent_summary=intent_data.get("include_intent_summary"),
            exclude_intent_summary=intent_data.get("exclude_intent_summary"),
            structured_rules=intent_data.get("structured_rules", _default_rules()),
        )
    except Exception as exc:
        logger.warning(
            f"[{pdf_name}] Requirement intent normalisation failed ({exc}). "
            "Using raw text as fallback."
        )
        return RequirementIntent(
            pdf_name=pdf_name,
            raw_text=raw_text,
            include_text=include_text,
            exclude_text=exclude_text,
            include_intent_summary=include_text,
            exclude_intent_summary=exclude_text,
            structured_rules=_default_rules(),
        )


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def _call_openai_for_intent(
    raw_text: str,
    include_text: str | None,
    exclude_text: str | None,
) -> dict:
    prompt_template = read_text_file(str(PROMPTS_DIR / "parse_requirements.txt"))
    prompt = prompt_template.format(
        raw_text=raw_text or "",
        include_text=include_text or "(none)",
        exclude_text=exclude_text or "(none)",
    )
    client = OpenAI()
    response = client.chat.completions.create(
        model=OPENAI_CHAT_MODEL,
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
        temperature=0,
    )
    return json.loads(response.choices[0].message.content)


def _default_rules() -> dict:
    return {
        "must_include": [],
        "must_exclude": [],
        "prioritize_topics": [],
        "ignore_sections": [],
        "focus_on_examples": False,
        "focus_on_definitions": False,
        "focus_on_formulas": False,
        "focus_on_algorithms": False,
    }
