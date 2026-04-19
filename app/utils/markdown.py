from __future__ import annotations

import re


def clean_markdown(text: str) -> str:
    """Normalise excessive blank lines and strip trailing whitespace."""
    text = re.sub(r"\n{3,}", "\n\n", text)
    lines = [line.rstrip() for line in text.splitlines()]
    return "\n".join(lines)
