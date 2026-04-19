import pytest

from app.models import PdfInput
from app.pipeline.discovery import validate_inputs


def _make_input(name: str, idx: int, path: str | None = None) -> PdfInput:
    return PdfInput(
        pdf_name=name,
        pdf_path=path or f"/fake/pdfs/{name}",
        order_index=idx,
        requirement_path=None,
    )


def test_validate_duplicate_raises(tmp_path):
    # Create actual files so the existence check passes
    f = tmp_path / "a.pdf"
    f.write_bytes(b"%PDF")
    inputs = [
        PdfInput("a.pdf", str(f), 0, None),
        PdfInput("a.pdf", str(f), 1, None),
    ]
    with pytest.raises(ValueError, match="Duplicate"):
        validate_inputs(inputs, ["a.pdf"])


def test_validate_pdf_missing_from_order(tmp_path):
    a = tmp_path / "a.pdf"
    a.write_bytes(b"%PDF")
    inputs = [PdfInput("a.pdf", str(a), 0, None)]
    with pytest.raises(ValueError, match="not listed in order.txt"):
        validate_inputs(inputs, ["a.pdf", "b.pdf"])


def test_validate_pdf_not_on_disk(tmp_path):
    inputs = [PdfInput("ghost.pdf", str(tmp_path / "ghost.pdf"), 0, None)]
    with pytest.raises(FileNotFoundError, match="does not exist on disk"):
        validate_inputs(inputs, ["ghost.pdf"])


def test_validate_passes_for_correct_set(tmp_path):
    for name in ["a.pdf", "b.pdf"]:
        f = tmp_path / name
        f.write_bytes(b"%PDF")
    inputs = [
        PdfInput("a.pdf", str(tmp_path / "a.pdf"), 0, None),
        PdfInput("b.pdf", str(tmp_path / "b.pdf"), 1, None),
    ]
    # Should not raise
    validate_inputs(inputs, ["a.pdf", "b.pdf"])


def test_load_order_missing_file(tmp_path):
    from app.pipeline.discovery import load_order

    with pytest.raises(FileNotFoundError):
        load_order(str(tmp_path / "nonexistent_order.txt"))


def test_load_order_reads_lines(tmp_path):
    from app.pipeline.discovery import load_order

    order_file = tmp_path / "order.txt"
    order_file.write_text("alpha.pdf\nbeta.pdf\n\ngamma.pdf\n", encoding="utf-8")
    result = load_order(str(order_file))
    assert result == ["alpha.pdf", "beta.pdf", "gamma.pdf"]
