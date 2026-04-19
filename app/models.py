from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class PdfInput:
    pdf_name: str
    pdf_path: str
    order_index: int
    requirement_path: Optional[str]


@dataclass
class RequirementIntent:
    pdf_name: str
    raw_text: Optional[str]
    include_text: Optional[str]
    exclude_text: Optional[str]
    include_intent_summary: Optional[str]
    exclude_intent_summary: Optional[str]
    structured_rules: dict = field(default_factory=dict)


@dataclass
class PageRecord:
    pdf_name: str
    page_number: int
    extraction_mode: str  # "text" or "vision"
    raw_text: str
    text_length: int
    extraction_quality_flags: list[str]
    source_image_path: Optional[str]


@dataclass
class ChunkRecord:
    chunk_id: str
    pdf_name: str
    page_start: int
    page_end: int
    text: str
    topics_hint: list[str]
    order_index: int
    metadata: dict = field(default_factory=dict)


@dataclass
class CheatsheetSection:
    pdf_name: str
    topic_title: str
    bullets: list[str]
    supporting_chunk_ids: list[str]
    order_index: int


@dataclass
class BulletVerdict:
    bullet: str
    verdict: str          # "PASS" | "CLEAR_VIOLATION" | "BORDERLINE"
    rule_violated: Optional[str]  # "include" | "exclude" | None
    reason: str
    pdf_name: str = ""
    topic_title: str = ""
