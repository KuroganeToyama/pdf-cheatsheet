from __future__ import annotations

import json
from typing import Callable

from openai import OpenAI
from tenacity import retry, stop_after_attempt, wait_exponential

from app.config import OPENAI_CHAT_MODEL, PROMPTS_DIR
from app.models import BulletVerdict, CheatsheetSection, ChunkRecord, RequirementIntent
from app.utils.fs import read_text_file
from app.utils.logging import get_logger

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def verify_section(
    section: CheatsheetSection,
    requirement: RequirementIntent,
) -> list[BulletVerdict]:
    """Return a per-bullet verdict list for *section*.

    Falls back to PASS for all bullets if the API call fails, so the pipeline
    can continue.
    """
    if not section.bullets:
        return []
    try:
        verdicts = _call_verify_api(section, requirement)
    except Exception as exc:
        logger.error(f"[{section.pdf_name}] Verification API failed: {exc}")
        verdicts = [
            BulletVerdict(
                bullet=b,
                verdict="PASS",
                rule_violated=None,
                reason="verification skipped due to API error",
                pdf_name=section.pdf_name,
                topic_title=section.topic_title,
            )
            for b in section.bullets
        ]
    else:
        # Stamp pdf_name / topic_title onto verdicts returned by the model
        for v in verdicts:
            v.pdf_name = section.pdf_name
            v.topic_title = section.topic_title
    return verdicts


def verify_and_retry(
    pdf_name: str,
    filtered_chunks: list[ChunkRecord],
    requirement: RequirementIntent,
    sections: list[CheatsheetSection],
    synthesize_fn: Callable,
) -> tuple[list[CheatsheetSection], list[BulletVerdict]]:
    """Verify *sections* bullet-by-bullet; retry synthesis once on violations.

    Args:
        pdf_name:        Source PDF identifier for logging.
        filtered_chunks: The filtered chunks used to produce *sections*. Passed
                         back into *synthesize_fn* on a retry.
        requirement:     Include / exclude rules for this PDF.
        sections:        Synthesised sections to verify.
        synthesize_fn:   Callable with the same signature as
                         ``synthesize_pdf_sections`` (accepts an optional
                         ``violation_feedback`` keyword argument).

    Returns:
        A tuple of (final_sections, all_verdicts) where *all_verdicts* covers
        the result that was ultimately kept (original or retry).
    """
    all_verdicts = _verify_all_sections(sections, requirement)

    violations = [v for v in all_verdicts if v.verdict == "CLEAR_VIOLATION"]
    borderlines = [v for v in all_verdicts if v.verdict == "BORDERLINE"]

    for v in borderlines:
        logger.warning(
            f"[{pdf_name}] BORDERLINE bullet in '{v.topic_title}': "
            f"'{v.bullet[:80]}' — {v.reason}"
        )

    if not violations:
        logger.info(
            f"[{pdf_name}] All {len(all_verdicts)} bullets passed verification."
        )
        return sections, all_verdicts

    logger.warning(
        f"[{pdf_name}] {len(violations)} CLEAR_VIOLATION(s) — retrying synthesis."
    )

    feedback = _format_violation_feedback(violations)
    try:
        retry_sections = synthesize_fn(
            pdf_name, filtered_chunks, requirement, violation_feedback=feedback
        )
    except Exception as exc:
        logger.error(f"[{pdf_name}] Retry synthesis failed: {exc}. Keeping original.")
        return sections, all_verdicts

    retry_verdicts = _verify_all_sections(retry_sections, requirement)
    retry_violations = [v for v in retry_verdicts if v.verdict == "CLEAR_VIOLATION"]

    if len(retry_violations) <= len(violations):
        logger.info(
            f"[{pdf_name}] Retry improved: "
            f"{len(violations)} → {len(retry_violations)} violation(s)."
        )
        return retry_sections, retry_verdicts
    else:
        logger.warning(
            f"[{pdf_name}] Retry did not improve "
            f"({len(retry_violations)} violation(s)). Keeping original."
        )
        return sections, all_verdicts


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _verify_all_sections(
    sections: list[CheatsheetSection],
    requirement: RequirementIntent,
) -> list[BulletVerdict]:
    verdicts: list[BulletVerdict] = []
    for section in sections:
        verdicts.extend(verify_section(section, requirement))
    return verdicts


def _format_violation_feedback(violations: list[BulletVerdict]) -> str:
    lines = [
        "A previous synthesis attempt produced the following rule violations.",
        "Do NOT reproduce these bullets. Revise or omit them entirely.",
        "",
    ]
    for i, v in enumerate(violations, 1):
        rule = v.rule_violated or "unknown"
        lines.append(f"  {i}. Violated [{rule}]: '{v.bullet}' — {v.reason}")
    return "\n".join(lines)


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def _call_verify_api(
    section: CheatsheetSection,
    requirement: RequirementIntent,
) -> list[BulletVerdict]:
    prompt_template = read_text_file(str(PROMPTS_DIR / "verify_bullets.txt"))

    include_hint = requirement.include_intent_summary or "include all details and facts — be comprehensive"
    exclude_hint = requirement.exclude_intent_summary or "nothing specific"
    bullets_text = "\n".join(f"  - {b}" for b in section.bullets)

    prompt = prompt_template.format(
        topic_title=section.topic_title,
        bullets=bullets_text,
        include_hint=include_hint,
        exclude_hint=exclude_hint,
    )

    client = OpenAI()
    response = client.chat.completions.create(
        model=OPENAI_CHAT_MODEL,
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
        temperature=0,
    )
    data = json.loads(response.choices[0].message.content)

    verdicts: list[BulletVerdict] = []
    for item in data.get("verdicts", []):
        rule = item.get("rule_violated")
        if rule == "null":
            rule = None
        verdicts.append(
            BulletVerdict(
                bullet=item.get("bullet", ""),
                verdict=item.get("verdict", "PASS"),
                rule_violated=rule,
                reason=item.get("reason", ""),
            )
        )
    return verdicts
