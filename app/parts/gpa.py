"""GPA: this semester's likely GPA, the new CGPA, and how close the next grade is.

A student rarely knows their exact totals or cutoffs in advance, so predict() plays the
semester out 10,000 times with random but believable values and counts what happens.
This is called a Monte Carlo simulation.

Every "course" is a dictionary with these keys:
    credits        how much the course counts
    low, high      the total the student expects, out of 100. Equal if they know it
    cutoffs        for each grade, the {"low", "mid", "high"} range that Sigma predicts
    theory_share   how much of the total is theory: 1 = theory-only, 0.75 = 3 + 1 credits
"""

import math
import random
from collections import Counter
from statistics import fmean, median

from app.kernel import grading

GRADE_POINTS = {"S": 10, "A": 9, "B": 8, "C": 7, "D": 6, "E": 5, "F": 0}
RUNS = 10_000      # how many times the semester is played out
SEED = 5           # where the random numbers start, so the same marks give the same answer
EXTRA_MARKS = 5    # how many marks biggest_lever adds to a course
Z_90 = 1.645       # Sigma's range holds 90% of a bell curve, which is 1.645 SDs each way


# --- GPA and CGPA ---

def sem_gpa(courses):
    """Return the GPA of courses that each have "credits" and a "grade".

    Why weighted: a 4-credit course counts four times as much as a 1-credit course.
    """
    credits = sum(course["credits"] for course in courses)
    points = sum(course["credits"] * GRADE_POINTS[course["grade"]] for course in courses)
    return points / credits


def cgpa(prev_cgpa, prev_credits, this_sem):
    """Return the CGPA after this semester. this_sem has a "gpa" and its "credits".

    Why not just average the two GPAs: a semester with more credits counts for more.
    """
    points = prev_cgpa * prev_credits + this_sem["gpa"] * this_sem["credits"]
    return points / (prev_credits + this_sem["credits"])


# --- The next grade ---

def fat_weight(theory_share):
    """Return how much one FAT mark adds to the total: 0.4 for a theory-only course.

    Why: the FAT is 40% of the theory total, and an embedded course's lab makes theory
    count for less. With 3 theory credits and 1 lab credit it is 0.75 x 0.4 = 0.3.
    """
    return theory_share * grading.FAT_WEIGHT / grading.FAT_MAX


def gap_to_next_grade(total, cutoffs, theory_share=1):
    """Return the next grade up and the marks needed for it, or None at the top grade.

    "marks" counts the whole-number total VIT shows, which is always rounded up.
    "fat_marks" is the same gap in whole FAT marks. It is None if there is no FAT.

    Why "+ 1": the total is rounded up, so 96.01 already shows as 97. The exact total only
    has to get past 96, and floor + 1 is the first whole number that goes past.
    Why round first: 0.3 has no exact value in a computer, so 1 could come out as 0.9999999.
    """
    shown = grading.shown_total(total)
    higher = [grade for grade in grading.GRADES if shown < cutoffs[grade] <= 100]
    if not higher:
        return None
    grade = higher[-1]  # GRADES starts with the best, so the last one is the nearest

    fat_marks = None
    if theory_share > 0:
        exact_gap = (cutoffs[grade] - 1 - total) / fat_weight(theory_share)
        fat_marks = math.floor(round(exact_gap, 6)) + 1
    return {"grade": grade, "marks": cutoffs[grade] - shown, "fat_marks": fat_marks}


# --- Playing out the semester ---

def points_for(shown, cutoffs, shift):
    """Return the grade points for a total, with cutoffs somewhere in Sigma's range.

    shift: 0 is the middle of the range, 1 is its high end and -1 is its low end.
    Why one shift for every grade: when a class does well, all of its cutoffs rise together.
    Checking from S downwards means the first cutoff it reaches is its grade.
    """
    for grade in grading.GRADES:
        band = cutoffs[grade]
        width = band["high"] - band["mid"] if shift > 0 else band["mid"] - band["low"]
        if shown >= grading.rounded_cutoff(band["mid"] + shift * width):
            return GRADE_POINTS[grade]
    return GRADE_POINTS["F"]


def sample_points(course, seed, extra=0, runs=RUNS):
    """Return the grade points this course gets in each run, e.g. [9, 9, 10, 8].

    extra: marks added to every total, to see how much they would help.
    Why a seed: two calls with the same seed meet the same luck, so any difference between
    them comes from the extra marks and not from chance.
    """
    luck = random.Random(seed)
    points = []
    for _ in range(runs):
        total = min(100, luck.uniform(course["low"], course["high"]) + extra)
        shift = luck.gauss(0, 1 / Z_90)
        points.append(points_for(grading.shown_total(total), course["cutoffs"], shift))
    return points


def sample_semester(courses, runs=RUNS, seed=SEED):
    """Return one list of grade points per course.

    Why seed + i: each course needs its own luck. With the same luck, one lucky course
    would mean that all of them are lucky.
    """
    return [sample_points(course, seed + i, runs=runs) for i, course in enumerate(courses)]


def simulated_gpas(courses, samples):
    """Return the GPA of every run. One run is the same round of every course's list."""
    credits = [course["credits"] for course in courses]
    return [
        sum(credit * points for credit, points in zip(credits, run)) / sum(credits)
        for run in zip(*samples)
    ]


def gpa_bars(gpas):
    """Return how many of the runs ended at each GPA, for a bar chart.

    It looks like [{"gpa": 8.9, "share": 0.12}, {"gpa": 9.0, "share": 0.2}].
    Why floor: the 9.0 bar holds 9.00 to 9.09, so every bar from 9.0 up really is a 9 or
    more. Rounding would put an 8.96 in it too.
    Why range(): a GPA that never came up still needs its empty place in the chart.
    """
    counts = Counter(math.floor(round(gpa * 10, 6)) for gpa in gpas)  # 8.94 is counted as 89
    return [
        {"gpa": tenths / 10, "share": counts[tenths] / len(gpas)}
        for tenths in range(min(counts), max(counts) + 1)
    ]


def biggest_lever(courses, samples, runs=RUNS, seed=SEED):
    """Return the course where 5 more marks raise the expected GPA the most, or None.

    "index" is its place in the list, and "gain" is how much the GPA goes up.
    Why it can be None: if every course is already an S, more marks change nothing.
    """
    credits = sum(course["credits"] for course in courses)
    best = None
    for i, course in enumerate(courses):
        with_extra = sample_points(course, seed + i, EXTRA_MARKS, runs)
        gain = (fmean(with_extra) - fmean(samples[i])) * course["credits"] / credits
        if gain > 0 and (best is None or gain > best["gain"]):
            best = {"index": i, "gain": gain}
    return best


def course_line(course):
    """Return the grade a course is heading for, and the gap to the next one.

    "fat_mark_worth" is how much one FAT mark adds to the total. Why it is shown: the same gap
    takes more FAT marks in a course with more lab credits, which looks wrong without it.
    """
    total = (course["low"] + course["high"]) / 2
    cutoffs = {grade: band["mid"] for grade, band in course["cutoffs"].items()}
    return {
        "credits": course["credits"],
        "total": round(total, 2),
        "exact": course["low"] == course["high"],
        "grade": grading.grade_for(grading.shown_total(total), cutoffs),
        "next": gap_to_next_grade(total, cutoffs, course["theory_share"]),
        "fat_mark_worth": round(fat_weight(course["theory_share"]), 2),
    }


def predict(courses, prev_cgpa=None, prev_credits=0, runs=RUNS, seed=SEED):
    """Return the likely GPA, the chances of a high one, and one line per course.

    Why the median: it is the middle run, so a few very bad runs cannot drag it down.
    """
    samples = sample_semester(courses, runs, seed)
    gpas = sorted(simulated_gpas(courses, samples))
    this_sem = {"gpa": median(gpas), "credits": sum(course["credits"] for course in courses)}

    new_cgpa = None
    if prev_cgpa is not None:
        new_cgpa = round(cgpa(prev_cgpa, prev_credits, this_sem), 2)

    lever = biggest_lever(courses, samples, runs, seed)
    if lever:
        lever["gain"] = round(lever["gain"], 2)

    return {
        "median_gpa": round(this_sem["gpa"], 2),
        "low": round(gpas[int(0.05 * runs)], 2),   # 90% of the runs end up between
        "high": round(gpas[int(0.95 * runs)], 2),  # these two GPAs
        "chance_9": sum(gpa >= 9 for gpa in gpas) / runs,
        "chance_8_5": sum(gpa >= 8.5 for gpa in gpas) / runs,
        "bars": gpa_bars(gpas),
        "credits": this_sem["credits"],
        "cgpa": new_cgpa,
        "lever": lever,
        "courses": [course_line(course) for course in courses],
    }
