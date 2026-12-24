"""VIT grading rules as pure functions: numbers in, numbers out, no database.

These live in the kernel because more than one part needs them.

Source: VIT FFCS Academic Regulations Version 5.0, sections 9.1, 9.4, 9.5 and 9.7, for
students admitted from 2025-26 onwards:
https://vit.ac.in/sites/default/files/academic/FFCS-Academic-Regulations-5.0.pdf
"""

import math
from statistics import NormalDist

# --- Theory total: each part's maximum marks and what it is worth out of 100 ---
CAT_MAX = 50
CAT_WEIGHT = 15
FAT_MAX = 100
FAT_WEIGHT = 40
# DAs / quizzes are entered already weighted (out of 30), so they need no scaling.

# --- Grade cutoffs: how many SDs above or below the class mean ---
S_OFFSET = 1.5
A_OFFSET = 0.5
B_OFFSET = -0.5
C_OFFSET = -1.0
D_OFFSET = -1.5
E_OFFSET = -2.0

# --- Extra rules for S ---
S_MINIMUM = 90         # S normally needs at least 90, however low the class mean is
S_TOP_STUDENTS = 3     # if nobody reaches the S line, S goes to the top 3 students
S_TOP_FRACTION = 0.05  # or the top 5%, whichever is more
S_TOP_MINIMUM = 80     # and those students need at least 80

# --- Classes of 10 or fewer use these fixed marks instead of the mean and SD ---
SMALL_CLASS = 10
ABSOLUTE_CUTOFFS = {"S": 90, "A": 80, "B": 70, "C": 60, "D": 55, "E": 50}

# --- Minimum marks to pass, however good the other marks are ---
FAT_PASS = 40    # out of 100
LAB_PASS = 50    # out of 100, only for courses with a lab
TOTAL_PASS = 50  # the final total, unless the class's own E line is lower

# Best grade first. grade_for() relies on this order.
GRADES = ["S", "A", "B", "C", "D", "E"]


def theory_total(cat1, cat2, da, fat):
    """Return the theory total out of 100.

    Why: the CATs and FAT are marked out of 50 and 100 but are worth 15 and 40,
    so each one is scaled to its weight before adding.
    """
    cat1_part = cat1 / CAT_MAX * CAT_WEIGHT
    cat2_part = cat2 / CAT_MAX * CAT_WEIGHT
    fat_part = fat / FAT_MAX * FAT_WEIGHT
    return cat1_part + cat2_part + da + fat_part


def lab_share(theory_credits, lab_credits):
    """Return how much of the final total comes from the lab, from 0 to 1.

    Why: VIT combines theory and lab by their credits. A course with 3 theory
    credits and 1 lab credit gives 0.25, while 2 and 2 gives 0.5.
    """
    return lab_credits / (theory_credits + lab_credits)


def final_total(theory, lab=None, lab_share=0):
    """Return the final weighted total out of 100.

    Why: a lab_share of 0 means there is no lab, so the theory total is final.
    """
    if lab_share == 0:
        return theory
    if lab is None:
        raise ValueError("Lab marks are required for a course with a lab.")
    return (1 - lab_share) * theory + lab_share * lab


def shown_total(final):
    """Return the whole-number total VIT shows, which is always rounded up.

    Why round first: computers store decimals inexactly, so a true 90 can come
    out as 90.00000000000001, and rounding that up would wrongly give 91.
    """
    return math.ceil(round(final, 6))


def rounded_cutoff(value):
    """Return a cutoff as the nearest whole number, with .5 going up.

    Why not round(): Python sends exact halves to the nearest even number, so
    round(88.5) gives 88, while VIT's rule gives 89.
    """
    return math.floor(round(value, 6) + 0.5)


def score_at_rank(rank, mean, sd, n):
    """Estimate the score of the student at this rank (1 = best in the class).

    Why: we only know the class mean, SD and size, not each student's marks, so
    we assume marks follow a bell curve. Nobody can score above 100, so only the
    part of the curve up to 100 is used; otherwise the answer could pass 100.
    """
    share_up_to_100 = NormalDist().cdf((100 - mean) / sd)
    z = NormalDist().inv_cdf((1 - rank / n) * share_up_to_100)
    return mean + sd * z


def s_line(mean, sd):
    """Return the normal S cutoff: mean + 1.5 SD, but never below 90."""
    return rounded_cutoff(max(S_MINIMUM, mean + S_OFFSET * sd))


def s_goes_by_rank(mean, sd, n):
    """Return whether S goes to the top 3 or top 5% instead of everyone above the S line.

    Why: that happens when nobody reaches the line, because it is above 100 or because
    the best student is expected to fall short.
    """
    if n <= SMALL_CLASS:
        return False
    return rounded_cutoff(score_at_rank(1, mean, sd, n)) < s_line(mean, sd)


def s_cutoff(mean, sd, n):
    """Return the S cutoff as a whole number.

    Normal rule: mean + 1.5 SD, but never below 90.
    Backup rule: if nobody reaches that line (it is above 100, or the best
    student is expected to fall short), S goes to the top 3 students or top 5%,
    as long as they scored at least 80.
    """
    if not s_goes_by_rank(mean, sd, n):
        return s_line(mean, sd)
    last_rank = max(S_TOP_STUDENTS, math.ceil(S_TOP_FRACTION * n))
    return rounded_cutoff(max(S_TOP_MINIMUM, score_at_rank(last_rank, mean, sd, n)))


def cutoffs(mean, sd, n):
    """Return the minimum shown total for each grade, e.g. {"S": 94, "A": 88}.

    Why: relative grading places each cutoff a fixed number of SDs from the mean.
    Classes of 10 or fewer are too small for that, so VIT uses fixed marks.
    A cutoff above 100 means that grade cannot be given in this class.
    E is the lowest pass. Its cutoff is 50, or mean - 2 SD if that is lower, so
    a hard paper lowers the pass mark but an easy one never raises it.
    """
    if n <= SMALL_CLASS:
        return dict(ABSOLUTE_CUTOFFS)
    raw = {
        "S": s_cutoff(mean, sd, n),
        "A": mean + A_OFFSET * sd,
        "B": mean + B_OFFSET * sd,
        "C": mean + C_OFFSET * sd,
        "D": mean + D_OFFSET * sd,
        "E": min(TOTAL_PASS, mean + E_OFFSET * sd),
    }
    return {grade: rounded_cutoff(max(0, value)) for grade, value in raw.items()}


def grade_for(total, cutoffs):
    """Return the best grade whose cutoff this total reaches, or "F" if none.

    Why: checking from S downwards means the first match is the best grade.
    Pass in the shown (rounded-up) total, since that is what VIT compares.
    """
    for grade in GRADES:
        if total >= cutoffs[grade]:
            return grade
    return "F"


def lab_passed(lab, lab_share):
    """Return whether the lab mark is enough to pass the course.

    Why: below 50 in the lab fails the whole course, whatever the FAT mark is.
    Theory-only courses have no lab to fail.
    """
    return lab_share == 0 or lab >= LAB_PASS


def fat_needed(cat1, cat2, da, lab, lab_share, cutoffs):
    """Return the lowest FAT mark (40-100) that reaches each grade.

    None means the grade is out of reach, even with FAT 100.
    Why a loop: trying every mark in turn is easy to check by hand, and it
    handles VIT's rounding up without any tricky algebra. It starts at 40
    because a lower FAT mark fails the course.
    """
    needed = {}
    for grade in GRADES:
        needed[grade] = None
        for fat in range(FAT_PASS, FAT_MAX + 1):
            theory = theory_total(cat1, cat2, da, fat)
            total = shown_total(final_total(theory, lab, lab_share))
            if total >= cutoffs[grade]:
                needed[grade] = fat
                break
    return needed
