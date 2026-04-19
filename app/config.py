from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# Base paths
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).parent.parent

PDF_DIR = BASE_DIR / os.getenv("PDF_DIR", "pdfs")
REQUIREMENTS_DIR = BASE_DIR / os.getenv("REQUIREMENTS_DIR", "requirements")
OUTPUT_DIR = BASE_DIR / os.getenv("OUTPUT_DIR", "output")
CACHE_DIR = BASE_DIR / os.getenv("CACHE_DIR", "cache")

ORDER_FILE = REQUIREMENTS_DIR / "order.txt"

# Cache sub-directories
RENDERED_PAGES_DIR = CACHE_DIR / "rendered_pages"
EXTRACTED_PAGES_DIR = CACHE_DIR / "extracted_pages"
LLM_CACHE_DIR = CACHE_DIR / "llm"
CHUNKS_DIR = CACHE_DIR / "chunks"

# Prompts directory (inside app/)
PROMPTS_DIR = Path(__file__).parent / "prompts"

# ---------------------------------------------------------------------------
# OpenAI
# ---------------------------------------------------------------------------
OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
OPENAI_CHAT_MODEL: str = os.getenv("OPENAI_CHAT_MODEL", "gpt-4o")
OPENAI_VISION_MODEL: str = os.getenv("OPENAI_VISION_MODEL", "gpt-4o")
OPENAI_EMBEDDING_MODEL: str = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")

# ---------------------------------------------------------------------------
# Extraction thresholds
# ---------------------------------------------------------------------------
MIN_TEXT_THRESHOLD: int = int(os.getenv("MIN_TEXT_THRESHOLD", "120"))
MIN_ALPHA_RATIO: float = float(os.getenv("MIN_ALPHA_RATIO", "0.6"))
MAX_GARBAGE_SCORE: float = float(os.getenv("MAX_GARBAGE_SCORE", "0.3"))

# ---------------------------------------------------------------------------
# Chunking
# ---------------------------------------------------------------------------
CHUNK_TARGET_CHARS: int = int(os.getenv("CHUNK_TARGET_CHARS", "2400"))   # ~600 tokens × 4 chars/token
CHUNK_OVERLAP_CHARS: int = int(os.getenv("CHUNK_OVERLAP_CHARS", "320"))  # ~80 tokens × 4 chars/token

# ---------------------------------------------------------------------------
# Retrieval
# ---------------------------------------------------------------------------
MAX_RETRIEVAL_K: int = int(os.getenv("MAX_RETRIEVAL_K", "20"))

# ---------------------------------------------------------------------------
# Synthesis
# ---------------------------------------------------------------------------
FINAL_BULLET_MAX_PER_TOPIC: int = int(os.getenv("FINAL_BULLET_MAX_PER_TOPIC", "15"))

# ---------------------------------------------------------------------------
# Page rendering
# ---------------------------------------------------------------------------
PAGE_RENDER_SCALE: float = float(os.getenv("PAGE_RENDER_SCALE", "2.0"))


