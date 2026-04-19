import pytest

from app.pipeline.requirements_parser import split_include_exclude


def test_split_both_sections():
    text = "Include: formulas and definitions\nExclude: bibliography and appendices"
    include, exclude = split_include_exclude(text)
    assert include == "formulas and definitions"
    assert exclude == "bibliography and appendices"


def test_split_include_only():
    text = "Include: definitions, algorithms, and worked examples"
    include, exclude = split_include_exclude(text)
    assert include == "definitions, algorithms, and worked examples"
    assert exclude is None


def test_split_exclude_only():
    text = "Exclude: author bio and references"
    include, exclude = split_include_exclude(text)
    # whole text treated as include since no include header
    assert include is not None
    assert exclude == "author bio and references"


def test_split_no_sections_uses_full_text_as_include():
    text = "focus on key formulas and do not include historical background"
    include, exclude = split_include_exclude(text)
    assert include == text
    assert exclude is None


def test_split_empty_string():
    include, exclude = split_include_exclude("")
    assert include is None
    assert exclude is None


def test_split_whitespace_only():
    include, exclude = split_include_exclude("   \n\t  ")
    assert include is None
    assert exclude is None


def test_split_multiline_include():
    text = (
        "Include:\n"
        "  - Core formulas\n"
        "  - Definitions\n"
        "Exclude: examples"
    )
    include, exclude = split_include_exclude(text)
    assert "Core formulas" in include
    assert "Definitions" in include
    assert exclude == "examples"


def test_split_case_insensitive():
    text = "INCLUDE: key concepts\nEXCLUDE: references"
    include, exclude = split_include_exclude(text)
    assert include == "key concepts"
    assert exclude == "references"
