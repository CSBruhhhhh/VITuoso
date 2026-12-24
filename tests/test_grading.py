"""Tests for the VIT grading rules, using real semester-1 totals where possible."""

import pytest

from app.kernel import grading
from app.real_classes import REAL_CLASSES, get_real_class

EXAMPLE_CUTOFFS = {"S": 95, "A": 88, "B": 80, "C": 75, "D": 70, "E": 50}


@pytest.mark.parametrize(
    "theory, lab, expected_final, expected_shown",
    [
        (94.6, 99, 95.7, 96),      # Chemistry
        (88.35, 91, 89.01, 90),    # EEE
        (85.55, 89.5, 86.54, 87),  # English
    ],
)
def test_real_semester_one_totals(theory, lab, expected_final, expected_shown):
    """The 75/25 split and rounding up must reproduce real VIT totals."""
    final = grading.final_total(theory, lab, lab_share=0.25)
    assert final == pytest.approx(expected_final, abs=0.01)
    assert grading.shown_total(final) == expected_shown


def test_theory_total_weights():
    """Full marks give 100, and one FAT mark is worth 0.4."""
    assert grading.theory_total(50, 50, 30, 100) == pytest.approx(100)
    one_more = grading.theory_total(40, 40, 25, 71) - grading.theory_total(40, 40, 25, 70)
    assert one_more == pytest.approx(0.4)


def test_lab_share_follows_credits():
    """3:1 credits give the lab a quarter, 2:2 give half, and no lab gives none."""
    assert grading.lab_share(3, 1) == 0.25
    assert grading.lab_share(2, 2) == 0.5
    assert grading.lab_share(4, 0) == 0
    assert grading.final_total(50, 80, lab_share=0.5) == 65


def test_theory_only_course_ignores_lab():
    """Without a lab, the final total is just the theory total."""
    assert grading.final_total(82.5) == 82.5


def test_lab_course_needs_lab_marks():
    """Missing lab marks must be an error, not silently treated as zero."""
    with pytest.raises(ValueError):
        grading.final_total(82.5, lab_share=0.25)


def test_shown_total_ignores_float_noise():
    """A tiny storage error must not push 90 up to 91."""
    assert grading.shown_total(90.00000000000001) == 90
    assert grading.shown_total(90.01) == 91


def test_cutoffs_example():
    """Mean 85, SD 5.92: each line is rounded, e.g. A is 87.96, shown as 88."""
    assert grading.cutoffs(85.0, 5.92, 60) == {"S": 94, "A": 88, "B": 82, "C": 79, "D": 76, "E": 50}


def test_cutoff_halves_round_up():
    """Mean 85, SD 7 puts A at exactly 88.5, which VIT rounds to 89."""
    assert grading.cutoffs(85, 7, 60)["A"] == 89


def test_s_line_below_90_becomes_90():
    """Mean 78, SD 7 puts the line at 88.5. Someone should reach 90, so S is 90."""
    assert grading.s_cutoff(78, 7, 60) == 90


def test_s_when_nobody_reaches_90():
    """Mean 72, SD 7: the best student is near 87, so the top 3 of 60 get S."""
    assert grading.score_at_rank(1, 72, 7, 60) < 90
    assert grading.s_cutoff(72, 7, 60) == 84


def test_s_when_the_line_is_above_100():
    """Mean 90, SD 7 puts the line at 100.5, so the top 3 of 60 get S."""
    assert grading.s_cutoff(90, 7, 60) == 98


def test_top_students_still_need_80():
    """Mean 60, SD 7: the top 3 are near 72, but S never drops below 80."""
    assert grading.s_cutoff(60, 7, 60) == 80


def test_top_5_percent_is_used_in_big_classes():
    """In a class of 100, the top 5% (5 students) is more than 3 students."""
    expected = grading.score_at_rank(5, 72, 7, 100)
    assert grading.s_cutoff(72, 7, 100) == grading.rounded_cutoff(expected)


def test_small_classes_use_fixed_marks():
    """10 students use the fixed table; 11 use the class mean and SD."""
    fixed = {"S": 90, "A": 80, "B": 70, "C": 60, "D": 55, "E": 50}
    assert grading.cutoffs(85, 5.92, 10) == fixed
    assert grading.cutoffs(85, 5.92, 11)["A"] == 88


def test_grade_for_uses_minimum_marks():
    """Exactly reaching a cutoff earns the grade; one below does not."""
    assert grading.grade_for(95, EXAMPLE_CUTOFFS) == "S"
    assert grading.grade_for(94, EXAMPLE_CUTOFFS) == "A"
    assert grading.grade_for(70, EXAMPLE_CUTOFFS) == "D"
    assert grading.grade_for(69, EXAMPLE_CUTOFFS) == "E"
    assert grading.grade_for(49, EXAMPLE_CUTOFFS) == "F"


def test_pass_mark_is_50_or_lower():
    """An easy paper keeps the pass mark at 50; a hard one lowers it."""
    assert grading.cutoffs(85, 7, 60)["E"] == 50  # mean - 2 SD is 71
    assert grading.cutoffs(58, 8, 60)["E"] == 42  # mean - 2 SD is 42


def test_fat_needed_out_of_reach():
    """None means that even FAT 100 is not enough."""
    assert grading.fat_needed(10, 10, 10, None, 0, EXAMPLE_CUTOFFS)["S"] is None


def test_fat_needed_is_never_below_40():
    """Full marks so far give 60, but the FAT itself still needs 40 to pass."""
    needed = grading.fat_needed(50, 50, 30, None, 0, EXAMPLE_CUTOFFS)
    assert needed["E"] == 40


def test_passing_can_need_more_than_40():
    """With 35 so far, FAT 46 gives 48.8 (shown 49) and FAT 47 gives 49.1 (shown 50)."""
    needed = grading.fat_needed(20, 20, 18, 50, 0.25, EXAMPLE_CUTOFFS)
    assert needed["E"] == 47


def test_lab_pass_mark():
    """50 passes, just under 50 fails, and theory-only courses have no lab."""
    assert grading.lab_passed(50, 0.25)
    assert not grading.lab_passed(49.5, 0.25)
    assert grading.lab_passed(None, 0)


@pytest.mark.parametrize("lab, lab_share", [(None, 0), (90, 0.25), (90, 0.5)])
def test_fat_needed_is_the_lowest_mark(lab, lab_share):
    """The answer must reach the grade, and one mark less must miss it."""
    needed = grading.fat_needed(40, 42, 26, lab, lab_share, EXAMPLE_CUTOFFS)

    def total_with(fat):
        """Return the shown total for a given FAT mark."""
        theory = grading.theory_total(40, 42, 26, fat)
        return grading.shown_total(grading.final_total(theory, lab, lab_share))

    fat = needed["A"]
    assert total_with(fat) >= EXAMPLE_CUTOFFS["A"]
    assert total_with(fat - 1) < EXAMPLE_CUTOFFS["A"]


# --- Real classes: the cutoffs VIT really published ---

@pytest.mark.parametrize("code", REAL_CLASSES)
def test_rules_match_vits_published_cutoffs(code):
    """A to E must match exactly. S depends on the third-best student, so it is an estimate."""
    real = get_real_class(code)
    for grade in ["A", "B", "C", "D", "E"]:
        assert real["calculated"][grade] == real["published"][grade]
    assert abs(real["calculated"]["S"] - real["published"]["S"]) <= 2
