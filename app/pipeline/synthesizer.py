from __future__ import annotations

import json

from openai import OpenAI
from tenacity import retry, stop_after_attempt, wait_exponential

from app.config import FINAL_BULLET_MAX_PER_TOPIC, OPENAI_CHAT_MODEL, PROMPTS_DIR
from app.models import CheatsheetSection, ChunkRecord, RequirementIntent
from app.utils.fs import read_text_file
from app.utils.logging import get_logger

logger = get_logger(__name__)

# Maximum number of characters sent to the synthesis prompt to stay within
# context limits while still providing ample evidence.
_MAX_CONTENT_CHARS = 48_000


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def synthesize_pdf_sections(
    pdf_name: str,
    chunks: list[ChunkRecord],
    requirement: RequirementIntent,
    violation_feedback: str | None = None,
) -> list[CheatsheetSection]:
    """Turn a filtered set of chunks into typed cheatsheet sections.

    When *violation_feedback* is supplied (a retry attempt), it is appended to
    the synthesis prompt so the model avoids repeating previous violations.

    Returns an empty list if no chunks are provided or if the API call fails
    after retries.
    """
    if not chunks:
        logger.warning(f"[{pdf_name}] No chunks to synthesize.")
        return []

    order_index = chunks[0].order_index
    content = _format_chunks(chunks)
    include_hint = requirement.include_intent_summary or "include all details and facts — be comprehensive"
    exclude_hint = requirement.exclude_intent_summary or "nothing specific"

    try:
        raw_sections = _call_synthesis_api(
            pdf_name, content, include_hint, exclude_hint,
            FINAL_BULLET_MAX_PER_TOPIC, violation_feedback
        )
    except Exception as exc:
        logger.error(f"[{pdf_name}] Synthesis failed: {exc}")
        return []

    sections: list[CheatsheetSection] = []
    for item in raw_sections:
        topic_title = item.get("topic_title", "Topic")
        bullets = [b.strip() for b in item.get("bullets", []) if b.strip()]
        supporting_ids = item.get("supporting_chunk_ids", [])
        if not bullets:
            continue
        sections.append(
            CheatsheetSection(
                pdf_name=pdf_name,
                topic_title=topic_title,
                bullets=bullets,
                supporting_chunk_ids=supporting_ids,
                order_index=order_index,
            )
        )

    logger.info(f"[{pdf_name}] Synthesised {len(sections)} sections.")
    return sections


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _format_chunks(chunks: list[ChunkRecord]) -> str:
    """Concatenate chunks into a single context string for the prompt."""
    parts: list[str] = []
    total = 0
    for chunk in chunks:
        header = f"[Chunk {chunk.chunk_id} | Pages {chunk.page_start}-{chunk.page_end}]"
        block = f"{header}\n{chunk.text}"
        if total + len(block) > _MAX_CONTENT_CHARS:
            break
        parts.append(block)
        total += len(block)
    return "\n\n---\n\n".join(parts)


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def _call_synthesis_api(
    pdf_name: str,
    content: str,
    include_hint: str,
    exclude_hint: str,
    max_bullets: int,
    violation_feedback: str | None = None,
) -> list[dict]:
    prompt_template = read_text_file(str(PROMPTS_DIR / "topic_synthesis.txt"))
    prompt = prompt_template.format(
        pdf_name=pdf_name,
        content=content,
        include_hint=include_hint,
        exclude_hint=exclude_hint,
        max_bullets=max_bullets,
    )
    if violation_feedback:
        prompt = prompt + "\n\n--- PREVIOUS VIOLATIONS TO AVOID ---\n" + violation_feedback

    client = OpenAI()
    response = client.chat.completions.create(
        model=OPENAI_CHAT_MODEL,
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
        temperature=0,
    )
    data = json.loads(response.choices[0].message.content)
    return data.get("sections", [])
