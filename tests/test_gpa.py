"""Tests for the GPA part. The expected values were worked out by hand."""

import pytest

from app.kernel import grading
from app.parts import gpa

# The cutoffs VIT published for a real Chemistry class (see app/real_classes.py).
CHEMISTRY = {"S": 97, "A": 93, "B": 87, "C": 84, "D": 81, "E": 50}
EMBEDDED = 0.75  # 3 theory credits and 1 lab credit


def bands(cutoffs, width=0):
    """Turn exact cutoffs into the ranges Sigma gives, this many marks each way."""
    return {g: {"low": c - width, "mid": c, "high": c + width} for g, c in cutoffs.items()}


def make_course(low, high=None, credits=4, width=0, cutoffs=grading.ABSOLUTE_CUTOFFS):
    """A theory-only course with the usual fixed cutoffs, unless told otherwise."""
    return {"credits": credits, "low": low, "high": high or low,
            "cutoffs": bands(cutoffs, width), "theory_share": 1}


# --- GPA and CGPA ---

def test_sem_gpa_by_hand():
    """(4 x 10 + 3 x 9 + 1 x 7) / 8 = 74 / 8 = 9.25."""
    courses = [{"credits": 4, "grade": "S"}, {"credits": 3, "grade": "A"}, {"credits": 1, "grade": "C"}]
    assert gpa.sem_gpa(courses) == 9.25


def test_an_f_counts_as_zero():
    """(3 x 0 + 1 x 8) / 4 = 2."""
    assert gpa.sem_gpa([{"credits": 3, "grade": "F"}, {"credits": 1, "grade": "B"}]) == 2


def test_cgpa_by_hand():
    """(8.5 x 20 + 9.25 x 24) / 44 = 392 / 44 = 8.909..."""
    assert gpa.cgpa(8.5, 20, {"gpa": 9.25, "credits": 24}) == pytest.approx(8.9091, abs=0.0001)


def test_first_semester_cgpa_is_its_gpa():
    """With no credits before it, this semester is all there is."""
    assert gpa.cgpa(0, 0, {"gpa": 9.1, "credits": 20}) == pytest.approx(9.1)


# --- The gap to the next grade ---

def test_one_fat_mark():
    """0.4 of a mark in a theory-only course, and 0.75 x 0.4 = 0.3 in an embedded one."""
    assert gpa.fat_weight(1) == pytest.approx(0.4)
    assert gpa.fat_weight(EMBEDDED) == pytest.approx(0.3)


def test_chemistry_needs_two_fat_marks():
    """95.70 shows as 96. One FAT mark gives 96.00, still 96. Two give 96.30, shown as 97."""
    gap = gpa.gap_to_next_grade(95.70, CHEMISTRY, EMBEDDED)
    assert gap == {"grade": "S", "marks": 1, "fat_marks": 2}
    assert grading.shown_total(95.70 + 1 * 0.3) == 96
    assert grading.shown_total(95.70 + 2 * 0.3) == 97


@pytest.mark.parametrize("theory_share", [1, 0.75, 0.5])
def test_the_gap_is_always_the_smallest_that_works(theory_share):
    """Check the formula against simply trying it: that many marks work, one fewer does not."""
    weight = gpa.fat_weight(theory_share)
    for hundredths in range(4000, 9601, 7):  # above 96.00 it is already an S
        total = hundredths / 100
        gap = gpa.gap_to_next_grade(total, CHEMISTRY, theory_share)
        cutoff = CHEMISTRY[gap["grade"]]
        assert grading.shown_total(total + gap["fat_marks"] * weight) >= cutoff
        assert grading.shown_total(total + (gap["fat_marks"] - 1) * weight) < cutoff


@pytest.mark.parametrize("theory_share, fat_marks", [(1, 3), (0.75, 4), (0.5, 6)])
def test_the_same_gap_takes_more_fat_marks_with_more_lab(theory_share, fat_marks):
    """79 to a cutoff of 81: the exact total has to get past 80, so it needs more than 1 mark.

    One FAT mark is worth 0.4 without a lab, 0.3 with 3 + 1 credits and 0.2 with 2 + 2.
    So it takes more than 2.5, 3.33 or 5 FAT marks, which means 3, 4 or 6.
    """
    gap = gpa.gap_to_next_grade(79, {**CHEMISTRY, "B": 81, "C": 75, "D": 70}, theory_share)
    assert gap == {"grade": "B", "marks": 2, "fat_marks": fat_marks}


def test_the_gap_is_to_the_nearest_grade():
    """82 is a D here. The next grade is C, not S."""
    assert gpa.gap_to_next_grade(82, CHEMISTRY)["grade"] == "C"


def test_no_gap_at_the_top():
    """An S has no next grade, and neither does a class where S is impossible."""
    assert gpa.gap_to_next_grade(96.4, CHEMISTRY) is None
    assert gpa.gap_to_next_grade(95, {**CHEMISTRY, "S": 101}) is None


def test_a_fixed_marks_course_has_no_fat():
    """The gap is still shown in marks, but there is no FAT to get them from."""
    gap = gpa.gap_to_next_grade(88, grading.ABSOLUTE_CUTOFFS, theory_share=0)
    assert gap == {"grade": "S", "marks": 2, "fat_marks": None}


# --- The simulation ---

def test_same_seed_same_answer():
    """The luck comes from the seed, so it can be repeated exactly."""
    courses = [make_course(75, 95, width=3), make_course(60, 85, credits=3, width=2)]
    first = gpa.predict(courses, 8.5, 20, seed=1)
    assert first == gpa.predict(courses, 8.5, 20, seed=1)
    samples = [gpa.sample_semester(courses, seed=seed) for seed in (1, 1, 2)]
    assert samples[0] == samples[1] != samples[2]


def test_nothing_uncertain_gives_one_answer():
    """Known totals and cutoffs leave nothing to chance: (4 x 10 + 4 x 8) / 8 = 9."""
    result = gpa.predict([make_course(95), make_course(75)], prev_cgpa=8, prev_credits=8)
    assert result["median_gpa"] == result["low"] == result["high"] == 9
    assert result["chance_9"] == result["chance_8_5"] == 1
    assert result["cgpa"] == 8.5


def test_chance_matches_the_maths():
    """70 to 90 with an A at 80: half of the range is an A, apart from the rounding up.

    Totals above 79 show as 80 or more, so the chance is 11 out of 20.
    """
    result = gpa.predict([make_course(70, 90)])
    assert result["chance_9"] == pytest.approx(0.55, abs=0.02)


def test_unsure_cutoffs_spread_the_result():
    """A total right on the cutoff is safe if the cutoff is known, and a coin toss if not."""
    assert gpa.predict([make_course(80)])["chance_9"] == 1
    assert 0.4 < gpa.predict([make_course(80, width=4)])["chance_9"] < 0.65


def test_sigmas_range_holds_90_percent():
    """Sigma's range is a 90% range, so 5% of the runs put the cutoff above its high end."""
    course = make_course(84, width=4)  # an A unless the cutoff of 80 moves above 84
    share_below_a = gpa.sample_points(course, seed=1).count(8) / gpa.RUNS
    assert share_below_a == pytest.approx(0.035, abs=0.015)  # above 84.5, because of rounding


def test_biggest_lever_is_the_close_course():
    """5 marks turn 78 into an A, but leave 71 at a B. Credits decide between equal ones."""
    close, far = make_course(78), make_course(71)
    assert gpa.predict([far, close])["lever"] == {"index": 1, "gain": 0.5}
    small, big = make_course(78, credits=1), make_course(78, credits=3)
    assert gpa.predict([small, big])["lever"] == {"index": 1, "gain": 0.75}


def test_no_lever_when_everything_is_an_s():
    """More marks cannot raise a 10."""
    assert gpa.predict([make_course(97), make_course(99)])["lever"] is None


def test_gpa_bars_count_every_run():
    """8.96 belongs to the 8.9 bar, and a GPA that never came up keeps its empty place."""
    bars = gpa.gpa_bars([8.7, 8.96, 9.0, 9.04])
    assert [bar["gpa"] for bar in bars] == [8.7, 8.8, 8.9, 9.0]
    assert [bar["share"] for bar in bars] == [0.25, 0, 0.25, 0.5]


def test_gpa_bars_agree_with_the_chance_of_a_9():
    """The bars from 9.0 up hold exactly the runs that "GPA of 9 or more" counts."""
    course = {"credits": 4, "low": 80, "high": 95, "theory_share": 1,
              "cutoffs": {grade: {"low": mark - 3, "mid": mark, "high": mark + 3}
                          for grade, mark in zip("SABCDE", (92, 84, 76, 72, 68, 50))}}
    result = gpa.predict([course, {**course, "credits": 3}], runs=1000)
    assert sum(bar["share"] for bar in result["bars"]) == pytest.approx(1)
    nines = sum(bar["share"] for bar in result["bars"] if bar["gpa"] >= 9)
    assert nines == pytest.approx(result["chance_9"])
