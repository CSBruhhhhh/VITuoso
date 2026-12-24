"""Tests for the backtest, so that the numbers in the README can be trusted."""

import backtest
from app.kernel import grading


def make_class(id, faculty_id, mean, semester="Fall 2025", sd=6, n=60):
    """Build one past class."""
    return {"id": id, "faculty_id": faculty_id, "semester": semester, "mean": mean, "sd": sd, "n": n}


def test_the_hidden_class_is_really_hidden():
    """If the hidden class leaked into the guess, this unusual one would look easy to predict."""
    usual = [make_class(i, faculty_id=1, mean=75, semester=f"Fall {2020 + i}") for i in range(4)]
    results = backtest.backtest(usual + [make_class(9, faculty_id=2, mean=90)])
    assert results[-1]["own_classes"] == 0
    assert results[-1]["course average"] == 15  # exactly 90 - 75


def test_a_perfect_guess_has_no_error():
    """Identical classes are predicted exactly by every method."""
    same = [make_class(i, faculty_id=1, mean=75, semester=f"Fall {2020 + i}") for i in range(3)]
    for result in backtest.backtest(same):
        assert result["sigma"] == result["course average"] == result["faculty average"] == 0


def test_error_is_the_average_over_a_to_d():
    """S and E are left out on purpose, so they cannot change the error."""
    truth = grading.cutoffs(75, 6, 60)
    guess = {grade: mark + 2 for grade, mark in truth.items()}
    assert backtest.cutoff_error(guess, truth) == 2
    assert backtest.cutoff_error({**guess, "S": 0, "E": 0}, truth) == 2


def test_sigma_beats_the_course_average():
    """The claim in the README: on the demo data, Sigma's error is about a third smaller."""
    summary = backtest.summarise(backtest.backtest_database())
    assert summary["sigma"] < 0.7 * summary["course average"]
    assert summary["sigma"] <= summary["faculty average"]
    assert summary["in_range"] > 0.8
