"""Course difficulty, worked out module by module from anonymous reviews.

The overall score is a weighted average of the five module scores. A module
counts more when its difficulty is more likely to cost you marks.
"""

from statistics import fmean, median, quantiles

# ASSUMPTION (owner's estimate): to be replaced by values learned from reviews
PRIOR_WEIGHT = 5  # C: the global average counts as much as 5 extra reviews

# Which exams usually test each module, based on real first-semester CAT portions.
# This can vary by course and faculty.
# ASSUMPTION (owner's estimate): to be replaced by values learned from reviews
EXAMS = {
    1: "CAT-1 + FAT",
    2: "Either CAT + FAT",
    3: "CAT-2 + FAT",
    4: "CAT-2 + FAT",
    5: "FAT only",
}

# FATs happen in this order, about one slot a day.
SLOTS = ["A1", "A2", "B1", "B2", "C1", "C2", "D1", "D2", "E1", "E2", "F1", "F2", "G1", "G2"]

# ASSUMPTION (owner's estimate): to be replaced by values learned from reviews
CAT_1_WEIGHT = 1.0

# CAT-2 is usually open book, so good notes can save you.
# ASSUMPTION (owner's estimate): to be replaced by values learned from reviews
CAT_2_WEIGHT_NOTES_HELP = 0.8

# Notes don't help, and mid-semester is busier.
# ASSUMPTION (owner's estimate): to be replaced by values learned from reviews
CAT_2_WEIGHT_NOTES_FAIL = 1.1

# Learnt just before the FATs, when every subject piles up.
# ASSUMPTION (owner's estimate): to be replaced by values learned from reviews
RUSH_WEIGHT = 1.3

# How much harder a late module gets when your FAT comes first (slot A1). Module 4
# gets half of it, because it is often tested in CAT-2 before the rush.
# ASSUMPTION (owner's estimate): to be replaced by values learned from reviews
EARLY_FAT_EXTRA = {4: 0.25, 5: 0.5}

MAX_DIFFICULTY = 5  # the top of the 1 to 5 scale, not an estimate


def bayesian_average(values, global_mean):
    """Return the average rating, pulled towards the average of all courses.

    Why: two people rating a module 5/5 is weak evidence, so the score should
    stay near the global average until more reviews arrive.
    """
    return (PRIOR_WEIGHT * global_mean + sum(values)) / (PRIOR_WEIGHT + len(values))


def interquartile_range(values):
    """Return the spread of the middle half of the values (Q3 - Q1).

    Why: unlike max - min, one person claiming 40 hours a week barely changes it.
    """
    if len(values) < 2:
        return 0.0
    q1, _, q3 = quantiles(values, n=4, method="inclusive")
    return q3 - q1


def early_fat_extra(module, slot):
    """Return how much harder a module gets because of the student's FAT slot.

    Why: A1's FAT comes first and G2's comes last, so A1 leaves the least time to
    catch up on the late modules. With no slot chosen, nothing is added.
    """
    if slot is None or module not in EARLY_FAT_EXTRA:
        return 0
    closeness = 1 - SLOTS.index(slot) / (len(SLOTS) - 1)  # A1 gives 1, G2 gives 0
    return closeness * EARLY_FAT_EXTRA[module]


def cat_2_weight(notes_fail_share):
    """Return the weight of a module tested in CAT-2.

    notes_fail_share is the share of reviewers, from 0 to 1, who said good notes
    were not enough.
    Why it matters: CAT-2 is usually open book. If notes help, a hard Module 3
    hurts less than a hard Module 1. If they don't, it hurts slightly more,
    because it comes when events, clubs and projects pile up.
    """
    extra = CAT_2_WEIGHT_NOTES_FAIL - CAT_2_WEIGHT_NOTES_HELP
    return CAT_2_WEIGHT_NOTES_HELP + notes_fail_share * extra


def module_weight(module, notes_fail_share):
    """Return how much a module counts towards the overall difficulty.

    Why Modules 2 and 4 are averages: Module 2 is often split between both CATs.
    Module 4 is usually in CAT-2, but sometimes only in the FAT.
    """
    cat_2 = cat_2_weight(notes_fail_share)
    weights = {
        1: CAT_1_WEIGHT,
        2: (CAT_1_WEIGHT + cat_2) / 2,
        3: cat_2,
        4: (cat_2 + RUSH_WEIGHT) / 2,
        5: RUSH_WEIGHT,
    }
    return weights[module]


def summarise_module(module, reviews, global_mean, slot):
    """Return one module's difficulty, weight and review count.

    reviews: only the reviews of this module.
    """
    notes_failed = [review for review in reviews if not review["notes_enough"]]
    notes_fail_share = len(notes_failed) / len(reviews) if reviews else 0
    ratings = [review["difficulty"] for review in reviews]
    score = bayesian_average(ratings, global_mean) + early_fat_extra(module, slot)
    return {
        "module": module,
        "exams": EXAMS[module],
        "difficulty": min(MAX_DIFFICULTY, score),
        "weight": module_weight(module, notes_fail_share),
        "notes_enough_percent": round(100 * (1 - notes_fail_share)) if reviews else None,
        "review_count": len(reviews),
    }


def summarise(reviews, global_mean, slot=None):
    """Return a course's overall difficulty, its modules and its weekly hours.

    Each review is about one module and has the keys: module, difficulty,
    notes_enough, hours_per_week. slot is the student's FAT slot, like "A1".
    Why hours are None with no reviews: we have nothing to report, and showing
    0 hours would look like a real answer.
    """
    modules = []
    for module in EXAMS:
        module_reviews = [review for review in reviews if review["module"] == module]
        modules.append(summarise_module(module, module_reviews, global_mean, slot))

    hours = [review["hours_per_week"] for review in reviews]
    return {
        "difficulty": fmean(
            [module["difficulty"] for module in modules],
            [module["weight"] for module in modules],
        ),
        "modules": modules,
        "hours_median": median(hours) if hours else None,
        "hours_iqr": interquartile_range(hours) if hours else None,
        "review_count": len(reviews),
    }
