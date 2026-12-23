"""Tests for marking styles: only claim a style when enough students agree."""

from app.parts import marking


def test_clear_majority_names_the_style():
    """Four of six reports is more than half."""
    result = marking.summarise(["strict"] * 4 + ["lenient"] * 2)
    assert result["style"] == "strict"
    assert (result["agree"], result["report_count"]) == (4, 6)


def test_too_few_reports_name_nothing():
    """Four students agreeing is still too few to judge someone's marking."""
    result = marking.summarise(["strict"] * 4)
    assert result["style"] is None
    assert result["label"] == "Not enough reports yet"
    assert marking.summarise([])["report_count"] == 0


def test_exactly_half_is_not_agreement():
    """A 3-3 split must not pick a winner."""
    result = marking.summarise(["strict"] * 3 + ["lenient"] * 3)
    assert result["style"] is None
    assert result["label"] == "Students disagree"
