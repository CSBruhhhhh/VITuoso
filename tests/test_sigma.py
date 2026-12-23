"""Tests for Sigma's shrinkage: more past classes should mean more trust."""

import pytest

from app.parts import sigma


def make_rows(faculty_id, means, sd=7.0, n=60, semester="Fall 2025"):
    """Build past classes for one faculty, so each test only lists the means.

    They share one semester by default, so recency only matters in tests about it.
    """
    return [
        {"faculty_id": faculty_id, "mean": m, "sd": sd, "n": n, "semester": semester}
        for m in means
    ]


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


def test_semesters_are_numbered_in_order():
    """Fall 2025 is followed by Winter 2026, then Fall 2026."""
    order = ["Winter 2025", "Fall 2025", "Winter 2026", "Fall 2026"]
    numbers = [sigma.semester_number(semester) for semester in order]
    assert numbers == list(range(numbers[0], numbers[0] + 4))


def test_older_classes_count_less():
    """The weights are 1 for the newest semester, then 0.9, then 0.81."""
    rows = [
        {"semester": "Fall 2025"}, {"semester": "Winter 2025"}, {"semester": "Fall 2024"},
    ]
    newest = sigma.semester_number("Fall 2025")
    assert sigma.recency_weights(rows, newest) == pytest.approx([1, 0.9, 0.81])


def test_prediction_leans_towards_recent_marking():
    """Falling from 84 to 78 must predict lower than rising from 78 to 84."""
    def predicted(old, new):
        """Predict for a faculty whose class mean moved from old to new."""
        faculty = (make_rows(4, [old], semester="Fall 2023")
                   + make_rows(4, [81], semester="Fall 2024")
                   + make_rows(4, [new], semester="Fall 2025"))
        return sigma.predict(OTHER_FACULTY + faculty, faculty)["mean"]["mid"]

    assert predicted(old=84, new=78) < predicted(old=78, new=84)


def test_old_history_is_trusted_less():
    """One class from years ago earns a lower w than one from last semester."""
    old = make_rows(4, [80], semester="Fall 2022")
    recent = make_rows(4, [80], semester="Fall 2025")
    w_old = sigma.predict(OTHER_FACULTY + old, old)["w"]
    w_recent = sigma.predict(OTHER_FACULTY + recent, recent)["w"]
    assert w_old < w_recent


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
