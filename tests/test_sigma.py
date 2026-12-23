"""Tests for Sigma's shrinkage: more past classes should mean more trust."""

import pytest

from app.parts import sigma


def make_rows(faculty_id, means, sd=7.0, n=60):
    """Build past classes for one faculty, so each test only lists the means."""
    return [{"faculty_id": faculty_id, "mean": m, "sd": sd, "n": n} for m in means]


# Three ordinary faculty who all average 75 but vary between semesters.
OTHER_FACULTY = (
    make_rows(1, [72, 75, 78])
    + make_rows(2, [71, 75, 79])
    + make_rows(3, [73, 75, 77])
)


def test_unknown_faculty_gets_course_average():
    """With no faculty history, the only fair guess is the course average."""
    result = sigma.predict(OTHER_FACULTY, [])
    assert result["mean"]["mid"] == pytest.approx(75)
    assert result["w"] == 0
    assert result["k"] == 0
    assert result["confidence"] == "low"


def test_six_classes_are_trusted():
    """Six classes averaging 80 should keep the prediction close to 80."""
    faculty = make_rows(4, [78, 80, 82, 79, 81, 80])
    result = sigma.predict(OTHER_FACULTY + faculty, faculty)
    assert result["w"] > 0.7
    assert abs(result["mean"]["mid"] - 80) < 1
    assert result["confidence"] == "high"


def test_one_class_is_pulled_back():
    """One class at 80 should end up nearer the course average than to 80."""
    faculty = make_rows(4, [80])
    rows = OTHER_FACULTY + faculty
    result = sigma.predict(rows, faculty)
    course_average = sum(row["mean"] for row in rows) / len(rows)
    predicted = result["mean"]["mid"]
    assert result["w"] < 0.5
    assert predicted - course_average < 80 - predicted
    assert result["confidence"] == "low"


def test_interval_narrows_with_more_classes():
    """With the same course data, each extra class must narrow the interval."""
    faculty = make_rows(4, [78, 80, 82, 79, 81, 80])
    rows = OTHER_FACULTY + faculty
    widths = []
    for k in range(7):
        interval = sigma.predict(rows, faculty[:k])["mean"]
        widths.append(interval["high"] - interval["low"])
    assert widths == sorted(widths, reverse=True)
    assert widths[-1] < widths[0]


def test_confidence_labels():
    """The labels change at 2 and 4 past classes."""
    labels = [sigma.confidence_label(k) for k in range(6)]
    assert labels == ["low", "low", "medium", "medium", "high", "high"]


def test_each_range_is_in_order():
    """Every grade must have low <= mid <= high."""
    result = sigma.predict(OTHER_FACULTY, OTHER_FACULTY[:3])
    for cutoff in result["cutoffs"].values():
        assert cutoff["low"] <= cutoff["mid"] <= cutoff["high"]


def test_s_range_stays_in_order_when_the_rule_switches():
    """Near 100 a higher mean can lower S, but low <= mid <= high must hold."""
    rows = make_rows(1, [87, 89, 91]) + make_rows(2, [88, 90, 89])
    s_range = sigma.predict(rows, rows[:3])["cutoffs"]["S"]
    assert s_range["low"] <= s_range["mid"] <= s_range["high"] <= 100


def test_single_class_uses_defaults():
    """One past class cannot give a variance, so the defaults must step in."""
    rows = make_rows(1, [80])
    result = sigma.predict(rows, rows)
    assert result["w"] == pytest.approx(0.5)
    assert result["mean"]["mid"] == pytest.approx(80)


def test_identical_classes_do_not_crash():
    """Zero variance must not cause a division by zero."""
    rows = make_rows(1, [75, 75]) + make_rows(2, [75, 75])
    assert sigma.predict(rows, rows[:2])["mean"]["mid"] == pytest.approx(75)


def test_sd_stays_at_least_one():
    """A predicted class SD below 1 would be unrealistic."""
    rows = make_rows(1, [75, 76], sd=0.5)
    assert sigma.predict(rows, rows)["sd"]["low"] == 1.0


def test_course_without_history_is_an_error():
    """With no data at all, refuse to guess."""
    with pytest.raises(ValueError):
        sigma.predict([], [])
