"""Tests for the kernel, and for the parts working through it."""

import pytest

from app.kernel.core import Kernel
from app.parts import build_kernel

CUTOFFS = {"S": 95, "A": 88, "B": 80, "C": 75, "D": 70, "E": 50}


def test_all_parts_are_plugged_in():
    """The app should offer exactly these four features."""
    assert set(build_kernel().parts) == {"sigma", "standing", "difficulty", "marking"}


def test_unknown_part_is_an_error():
    """A typo in a part's name must fail clearly."""
    with pytest.raises(KeyError):
        Kernel().run("missing")


def test_same_name_cannot_be_used_twice():
    """One part must not silently replace another."""
    kernel = Kernel()
    kernel.plug_in("double", lambda x: 2 * x)
    assert kernel.run("double", x=4) == 8
    with pytest.raises(ValueError):
        kernel.plug_in("double", lambda x: 3 * x)


def test_standing_through_the_kernel():
    """CATs 40 and 40 (12 + 12) plus 26 for DAs is 50 before the FAT."""
    result = build_kernel().run(
        "standing", cat1=40, cat2=40, da=26, lab=None, lab_share=0, cutoffs=CUTOFFS
    )
    assert result["current_total"] == 50
    assert result["fat_needed"]["S"] is None  # best possible is 50 + 40 = 90
    assert result["fat_needed"]["B"] == 73    # 50 + 29.2 = 79.2, shown as 80


def test_standing_with_a_lab():
    """Theory 50 and lab 80 give 0.75 * 50 + 0.25 * 80 = 57.5."""
    result = build_kernel().run(
        "standing", cat1=40, cat2=40, da=26, lab=80, lab_share=0.25, cutoffs=CUTOFFS
    )
    assert result["current_total"] == 57.5


def test_failed_lab_puts_every_grade_out_of_reach():
    """Lab 45 fails the course, so even full marks elsewhere cannot help."""
    result = build_kernel().run(
        "standing", cat1=50, cat2=50, da=30, lab=45, lab_share=0.25, cutoffs=CUTOFFS
    )
    assert result["lab_passed"] is False
    assert set(result["fat_needed"].values()) == {None}


def test_sigma_and_difficulty_through_the_kernel():
    """The other two parts should accept their inputs through the kernel."""
    kernel = build_kernel()
    rows = [{"faculty_id": 1, "mean": 75, "sd": 7, "n": 60,
             "semester": "Fall 2025"}]
    assert kernel.run("sigma", course_rows=rows, faculty_rows=rows)["k"] == 1
    reviews = [{"module": 1, "difficulty": 4, "notes_enough": True, "hours_per_week": 6}]
    assert kernel.run("difficulty", reviews=reviews, global_mean=3)["review_count"] == 1
