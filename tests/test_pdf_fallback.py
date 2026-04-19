from app.pipeline.page_classifier import should_use_vision, classify_extraction_quality


# ---------------------------------------------------------------------------
# should_use_vision
# ---------------------------------------------------------------------------

def test_empty_text_triggers_vision():
    assert should_use_vision("") is True


def test_whitespace_only_triggers_vision():
    assert should_use_vision("   \n  ") is True


def test_short_text_triggers_vision():
    # 10 characters — well below MIN_TEXT_THRESHOLD (120)
    assert should_use_vision("Short txt.") is True


def test_normal_text_does_not_trigger_vision():
    # 200+ chars, mostly alphanumeric — should pass all checks
    text = "word " * 60  # 300 chars, alpha ratio = 240/300 = 0.8
    assert should_use_vision(text) is False


def test_high_garbage_triggers_vision():
    # Control characters dominate → high garbage score
    text = "\x01\x02\x03\x04" * 50  # 200 chars, 0 alphanumeric
    assert should_use_vision(text) is True


def test_low_alpha_ratio_triggers_vision():
    # 200 chars but mostly symbols — low alpha ratio
    text = "!!!???---***" * 20  # 240 chars, no alphanumeric
    assert should_use_vision(text) is True


def test_borderline_text_length():
    # Exactly at threshold with good quality
    text = "a" * 120  # exactly 120 chars, alpha ratio = 1.0
    assert should_use_vision(text) is False


# ---------------------------------------------------------------------------
# classify_extraction_quality
# ---------------------------------------------------------------------------

def test_classify_empty_returns_flags():
    flags = classify_extraction_quality("")
    assert "low_text_length" in flags


def test_classify_good_text_returns_no_flags():
    text = "word " * 60
    flags = classify_extraction_quality(text)
    assert flags == []


def test_classify_multi_issue_text():
    # Short AND garbage-heavy
    text = "\x00" * 10
    flags = classify_extraction_quality(text)
    assert "low_text_length" in flags
