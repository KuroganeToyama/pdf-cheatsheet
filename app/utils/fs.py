from __future__ import annotations

from pathlib import Path


def ensure_dir(path: Path | str) -> Path:
    """Create directory (and parents) if it does not exist. Return Path."""
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def read_text_file(path: str) -> str:
    """Read a UTF-8 text file and return its contents as a string."""
    with open(path, encoding="utf-8") as f:
        return f.read()


def write_text_file(path: str, content: str) -> None:
    """Write content to a UTF-8 text file, creating parent directories."""
    ensure_dir(Path(path).parent)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
