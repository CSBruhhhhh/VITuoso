"""Tests for module-wise difficulty and the way modules are weighted."""

import pytest

from app.parts import difficulty


def make_reviews(module, rating, count=50, notes_enough=True, hours=6):
    """Build identical reviews of one module."""
    return [
        {"module": module, "difficulty": rating, "notes_enough": notes_enough,
         "hours_per_week": hours}
    ] * count


def course_with_hard_module(hard_module, notes_enough, slot=None):
    """Return the difficulty of a course where one module is 5/5 and the rest 3/5."""
    reviews = []
    for module in difficulty.EXAMS:
        if module == hard_module:
            reviews += make_reviews(module, 5, notes_enough=notes_enough)
        else:
            reviews += make_reviews(module, 3)
    return difficulty.summarise(reviews, global_mean=3, slot=slot)["difficulty"]


def test_two_extreme_reviews_barely_move_the_score():
    """Two 5/5 reviews should leave the score nearer the global 3.0."""
    score = difficulty.bayesian_average([5, 5], global_mean=3.0)
    assert score == pytest.approx(25 / 7)
    assert score - 3.0 < 5 - score


def test_fifty_reviews_show_the_true_value():
    """Fifty 5/5 reviews are strong evidence, so the score nears 5."""
    assert difficulty.bayesian_average([5] * 50, global_mean=3.0) > 4.8


def test_hard_module_1_beats_hard_module_3_when_notes_help():
    """CAT-2 is open book, so good notes soften a hard Module 3."""
    module_1 = course_with_hard_module(1, notes_enough=True)
    module_3 = course_with_hard_module(3, notes_enough=True)
    assert module_1 > module_3


def test_hard_module_3_is_slightly_worse_when_notes_fail():
    """Without help from notes they are nearly equal, tilted towards Module 3."""
    module_1 = course_with_hard_module(1, notes_enough=False)
    module_3 = course_with_hard_module(3, notes_enough=False)
    assert module_1 < module_3 < module_1 + 0.1


def test_hard_late_modules_are_the_worst():
    """Modules 4 and 5 arrive with every subject's finals, so they hurt most."""
    module_3 = course_with_hard_module(3, notes_enough=False)
    module_4 = course_with_hard_module(4, notes_enough=False)
    module_5 = course_with_hard_module(5, notes_enough=False)
    assert module_3 < module_4 < module_5


def test_early_fat_slots_make_late_modules_harder():
    """A1's FAT comes first, so it adds the most. G2's comes last and adds nothing."""
    assert difficulty.early_fat_extra(5, "A1") == pytest.approx(0.5)
    assert difficulty.early_fat_extra(4, "A1") == pytest.approx(0.25)
    assert difficulty.early_fat_extra(5, "G2") == 0
    assert difficulty.early_fat_extra(5, None) == 0
    assert difficulty.early_fat_extra(1, "A1") == 0


def test_early_slot_visibly_raises_the_course_score():
    """The change must be big enough to see on a score with one decimal."""
    early = course_with_hard_module(3, notes_enough=True, slot="A1")
    late = course_with_hard_module(3, notes_enough=True, slot="G2")
    assert early - late > 0.1


def test_difficulty_never_passes_5():
    """A 5/5 module cannot become 5.5 because of an early slot."""
    result = difficulty.summarise(make_reviews(5, 5, count=500), global_mean=5, slot="A1")
    assert result["modules"][4]["difficulty"] == 5


def test_weight_moves_gradually_with_reviewers():
    """If half say notes were not enough, the weight is halfway."""
    assert difficulty.module_weight(3, 0) == pytest.approx(0.8)
    assert difficulty.module_weight(3, 0.5) == pytest.approx(0.95)
    assert difficulty.module_weight(3, 1) == pytest.approx(1.1)


def test_module_2_sits_between_modules_1_and_3():
    """It is often split between both CATs, so its weight is the average."""
    assert difficulty.module_weight(1, 0) == 1
    assert difficulty.module_weight(2, 0) == pytest.approx(0.9)


def test_no_reviews_gives_global_average():
    """A course nobody has reviewed is assumed to be average."""
    result = difficulty.summarise([], global_mean=3.2)
    assert result["difficulty"] == pytest.approx(3.2)
    assert result["hours_median"] is None
    assert result["review_count"] == 0
    assert len(result["modules"]) == 5
    assert result["modules"][0]["notes_enough_percent"] is None


def test_hours_summary():
    """The median and middle-half spread should match a hand calculation."""
    reviews = []
    for hours in [2, 4, 6, 8, 10]:
        reviews += make_reviews(1, 3, count=1, hours=hours)
    result = difficulty.summarise(reviews, global_mean=3.0)
    assert result["hours_median"] == 6
    assert result["hours_iqr"] == 4
    assert result["review_count"] == 5


def test_single_review_has_no_spread():
    """One value cannot be spread out."""
    assert difficulty.interquartile_range([6]) == 0.0
