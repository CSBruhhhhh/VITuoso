"""Tests for the review spam check on its own, with a pretend clock."""

import pytest

from app import spam


@pytest.fixture(autouse=True)
def empty_memory():
    """Start every test with no reviews remembered."""
    spam.recent.clear()
    yield
    spam.recent.clear()


def test_limit_ends_after_an_hour():
    """The sixth review is refused, then allowed once the first is an hour old."""
    for number in range(spam.MAX_PER_HOUR):
        assert spam.spam_problem("1.1.1.1", f"review {number}", now=number) is None
    assert "an hour" in spam.spam_problem("1.1.1.1", "one more", now=100)
    assert spam.spam_problem("1.1.1.1", "one more", now=spam.WINDOW) is None


def test_each_address_has_its_own_limit():
    """One person's spam must not block anyone else, even for the same review."""
    for number in range(spam.MAX_PER_HOUR):
        spam.spam_problem("1.1.1.1", f"review {number}", now=0)
    assert spam.spam_problem("2.2.2.2", "review 0", now=0) is None


def test_old_addresses_are_forgotten():
    """Nothing older than an hour stays in memory."""
    spam.spam_problem("1.1.1.1", "old", now=0)
    spam.spam_problem("2.2.2.2", "new", now=spam.WINDOW)
    assert [ip for _, ip, _ in spam.recent] == ["2.2.2.2"]
