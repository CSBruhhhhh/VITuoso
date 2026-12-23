"""Tests for course difficulty: a few extreme reviews must not dominate."""

import pytest

from app.parts import difficulty


def test_two_extreme_reviews_barely_move_the_score():
    """Two 5/5 reviews should leave the score nearer the global 3.0."""
    score = difficulty.bayesian_average([5, 5], global_mean=3.0)
    assert score == pytest.approx(25 / 7)
    assert score - 3.0 < 5 - score


def test_fifty_reviews_show_the_true_value():
    """Fifty 5/5 reviews are strong evidence, so the score nears 5."""
    assert difficulty.bayesian_average([5] * 50, global_mean=3.0) > 4.8


def test_no_reviews_gives_global_average():
    """A course nobody has reviewed is assumed to be average."""
    result = difficulty.summarise([], [], global_mean=3.2)
    assert result["difficulty"] == pytest.approx(3.2)
    assert result["hours_median"] is None
    assert result["review_count"] == 0


def test_hours_summary():
    """The median and middle-half spread should match a hand calculation."""
    result = difficulty.summarise([3, 3, 4, 4, 5], [2, 4, 6, 8, 10], global_mean=3.0)
    assert result["hours_median"] == 6
    assert result["hours_iqr"] == 4
    assert result["review_count"] == 5


def test_single_review_has_no_spread():
    """One value cannot be spread out."""
    assert difficulty.interquartile_range([6]) == 0.0
