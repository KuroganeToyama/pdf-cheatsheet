from app.models import CheatsheetSection
from app.pipeline.assembler import assemble_markdown, _pdf_label


# ---------------------------------------------------------------------------
# _pdf_label helper
# ---------------------------------------------------------------------------

def test_pdf_label_removes_extension():
    assert _pdf_label("machine_learning.pdf") == "Machine Learning"


def test_pdf_label_replaces_hyphens():
    assert _pdf_label("linear-algebra.pdf") == "Linear Algebra"


def test_pdf_label_title_case():
    assert _pdf_label("deep_learning_basics.pdf") == "Deep Learning Basics"


# ---------------------------------------------------------------------------
# assemble_markdown
# ---------------------------------------------------------------------------

def _section(pdf: str, title: str, bullets: list[str], order: int = 0) -> CheatsheetSection:
    return CheatsheetSection(
        pdf_name=pdf,
        topic_title=title,
        bullets=bullets,
        supporting_chunk_ids=[],
        order_index=order,
    )


def test_assemble_contains_h1():
    result = assemble_markdown([])
    assert "# Cheatsheet" in result


def test_assemble_empty_produces_minimal_output():
    result = assemble_markdown([])
    assert result.strip() == "# Cheatsheet"


def test_assemble_single_section():
    sections = [[_section("doc.pdf", "Key Concepts", ["Alpha", "Beta"])]]
    result = assemble_markdown(sections)
    assert "## Doc: Key Concepts" in result
    assert "- Alpha" in result
    assert "- Beta" in result


def test_assemble_bullet_prefix_added_when_missing():
    sections = [[_section("doc.pdf", "Topic", ["plain text bullet"])]]
    result = assemble_markdown(sections)
    assert "- plain text bullet" in result


def test_assemble_bullet_prefix_not_doubled():
    sections = [[_section("doc.pdf", "Topic", ["- already prefixed"])]]
    result = assemble_markdown(sections)
    # Should appear exactly once, not "- - already prefixed"
    assert "- - already prefixed" not in result
    assert "- already prefixed" in result


def test_assemble_order_preserved():
    s1 = _section("first.pdf", "A", ["bullet1"], order=0)
    s2 = _section("second.pdf", "B", ["bullet2"], order=1)
    result = assemble_markdown([[s1], [s2]])
    pos1 = result.index("## First: A")
    pos2 = result.index("## Second: B")
    assert pos1 < pos2


def test_assemble_skips_empty_pdf_sections():
    sections = [[], [_section("real.pdf", "Topic", ["x"])]]
    result = assemble_markdown(sections)
    assert "## Real: Topic" in result


def test_assemble_no_excessive_blank_lines():
    sections = [[_section("a.pdf", "T1", ["b1"]), _section("a.pdf", "T2", ["b2"])]]
    result = assemble_markdown(sections)
    # Should not have 3+ consecutive newlines
    assert "\n\n\n" not in result
