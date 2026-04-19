from __future__ import annotations

from app.config import MIN_TEXT_THRESHOLD, MIN_ALPHA_RATIO, MAX_GARBAGE_SCORE


def should_use_vision(text: str) -> bool:
    """Return True when the extracted text is too poor for downstream use.

    A page is flagged for vision fallback when ANY of the following hold:

    * Extracted text length is below ``MIN_TEXT_THRESHOLD`` characters.
    * The ratio of alphanumeric characters to total characters is below
      ``MIN_ALPHA_RATIO`` (catches high-whitespace or symbol-heavy extractions).
    * The ratio of non-printable / control characters exceeds
      ``MAX_GARBAGE_SCORE`` (catches corrupt or binary-contaminated extractions).
    """
    stripped = text.strip()

    # 1. Length check
    if len(stripped) < MIN_TEXT_THRESHOLD:
        return True

    total = max(len(text), 1)

    # 2. Alphanumeric ratio check
    alpha_chars = sum(1 for c in text if c.isalnum())
    alpha_ratio = alpha_chars / total
    if alpha_ratio < MIN_ALPHA_RATIO:
        return True

    # 3. Garbage / control-character score
    garbage = sum(1 for c in text if ord(c) < 32 and c not in "\n\t\r")
    garbage_score = garbage / total
    if garbage_score > MAX_GARBAGE_SCORE:
        return True

    return False


def classify_extraction_quality(text: str) -> list[str]:
    """Return a list of quality-flag strings describing extraction issues."""
    flags: list[str] = []
    stripped = text.strip()
    total = max(len(text), 1)

    if len(stripped) < MIN_TEXT_THRESHOLD:
        flags.append("low_text_length")

    alpha_chars = sum(1 for c in text if c.isalnum())
    if alpha_chars / total < MIN_ALPHA_RATIO:
        flags.append("low_alpha_ratio")

    garbage = sum(1 for c in text if ord(c) < 32 and c not in "\n\t\r")
    if garbage / total > MAX_GARBAGE_SCORE:
        flags.append("high_garbage_score")

    return flags
