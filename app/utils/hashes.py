from __future__ import annotations

import hashlib


def hash_file(path: str) -> str:
    """Return a short SHA-256 hex digest of a file's contents."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(8192), b""):
            h.update(block)
    return h.hexdigest()[:16]


def hash_text(text: str) -> str:
    """Return a short SHA-256 hex digest of a string."""
    return hashlib.sha256(text.encode()).hexdigest()[:16]
