"""Tests for the marking-style nudge: how far it moves, and how sure it is."""

import pytest

from app.parts.marking import style_shift


def test_everyone_agreeing_gives_the_full_shift():
    """Six "strict" reports move the guess down by 1.5, with no disagreement."""
    assert style_shift({"strict": 6}) == (-1.5, 0)


def test_mixed_reports_are_averaged():
    """Four lenient and two strict: (4 * 1.5 - 2 * 1.5) / 6 = 0.5."""
    shift, spread = style_shift({"lenient": 4, "strict": 2})
    assert shift == pytest.approx(0.5)
    assert spread == pytest.approx(2)  # (4 * 1.0**2 + 2 * 2.0**2) / 6


def test_an_even_split_cancels_out_but_shows_doubt():
    """Half lenient and half strict gives no shift, but a clear spread."""
    assert style_shift({"lenient": 5, "strict": 5}) == (0, 2.25)


def test_too_few_reports_do_nothing():
    """Four reports are ignored, and the fifth makes them count."""
    assert style_shift({}) == (0, 0)
    assert style_shift({"strict": 4}) == (0, 0)
    assert style_shift({"strict": 5}) == (-1.5, 0)
