"""Tests for working out which semesters exist."""

from datetime import date

from app.semesters import has_started, recent_semesters


def test_recent_semesters_go_back_one_at_a_time():
    """Winter comes before Fall in the same year."""
    assert recent_semesters(date(2026, 12, 24), count=4) == [
        "Fall 2026", "Winter 2026", "Fall 2025", "Winter 2025",
    ]
    assert recent_semesters(date(2027, 1, 5), count=2) == ["Winter 2027", "Fall 2026"]


def test_future_semesters_have_not_started():
    """Winter 2027 starts in January, so it does not count in December 2026."""
    today = date(2026, 12, 24)
    assert has_started("Fall 2026", today)
    assert has_started("Fall 2019", today)
    assert not has_started("Winter 2027", today)
    assert not has_started("Fall 2099", today)
