"""Sigma: predicts grade cutoffs for a course + faculty from past classes.

The idea: a faculty with one past class should not be trusted as much as one
with six. So each prediction is a weighted average of the faculty's own history
and the whole course's history, and the faculty's weight grows with more data.
This is called empirical-Bayes shrinkage.

Recent semesters count more than old ones, because a faculty's marking can change.

Reports of a faculty's marking style can nudge the starting guess for the class mean.
The nudge fades as the faculty gets more past classes.

A student who already knows their class can also say if it is a chill or a cracked one.
That is about this one class and not the faculty, so it is added at the very end.

Every "row" is one past class with the keys: faculty_id, semester, mean, sd, n.
"""

import math
from statistics import fmean, mean, median, variance

from app.kernel import grading
from app.parts.marking import style_shift

DEFAULT_VARIANCE = 4.0  # used when there is too little data to measure a variance
MIN_VARIANCE = 0.01     # stops a division by zero when all past classes are identical
Z_90 = 1.645            # 90% of a bell curve lies within 1.645 SDs of its centre
MIN_SD = 1.0            # a class SD below 1 is not realistic
RECENCY = 0.9           # each semester back counts 0.9 times as much as the next one

# How many marks each type of class is above or below the predicted average.
# ASSUMPTION (owner's estimate): to be learned from real class data later
CLASS_SHIFT = {
    "chill": -5,    # a relaxed class with lower marks, so the cutoffs are lower
    "normal": 0,
    "cracked": 8,   # nearly everyone scores high, so the cutoffs are higher
}


def semester_number(semester):
    """Turn "Fall 2025" into a number that goes up by 1 each semester.

    Why: we need to know how many semesters apart two classes are. In one year,
    Winter (January) comes before Fall (July).
    """
    season, year = semester.split()
    return 2 * int(year) + (1 if season == "Fall" else 0)


def recency_weights(rows, newest):
    """Return how much each class counts: 1 for the newest semester, then 0.9, 0.81...

    Why multiply instead of subtracting 0.1: the weight keeps shrinking but never
    reaches 0, so an old class always counts for something.
    """
    return [RECENCY ** (newest - semester_number(row["semester"])) for row in rows]


def group_by_faculty(rows, column):
    """Return one list of values per faculty, e.g. {1: [80, 82], 2: [75]}.

    Why: both variances below need to know which classes share a faculty.
    """
    groups = {}
    for row in rows:
        groups.setdefault(row["faculty_id"], []).append(row[column])
    return groups


def between_faculty_variance(groups):
    """Return tau2: how much faculty averages differ from each other.

    Why: if faculty differ a lot, knowing the faculty matters more.
    """
    if len(groups) < 2:
        return DEFAULT_VARIANCE
    averages = [mean(values) for values in groups.values()]
    return max(MIN_VARIANCE, variance(averages))


def within_faculty_variance(groups):
    """Return s2: how much one faculty's classes vary between semesters.

    Why: if this is large, a single past class is weak evidence. It is pooled,
    meaning every faculty with 2 or more classes contributes to one estimate.
    """
    squared_gaps = 0.0
    degrees_of_freedom = 0
    for values in groups.values():
        if len(values) >= 2:
            average = mean(values)
            squared_gaps += sum((value - average) ** 2 for value in values)
            degrees_of_freedom += len(values) - 1
    if degrees_of_freedom == 0:
        return DEFAULT_VARIANCE
    return max(MIN_VARIANCE, squared_gaps / degrees_of_freedom)


def shrink(course_rows, faculty_rows, column, newest, shift=0, spread=0):
    """Predict one column ("mean" or "sd") for the faculty's next class.

    Why it is separate: the class mean and the class SD go through exactly the
    same steps, so predict() calls this once for each.
    shift and spread come from the marking style. They are 0 when it is not used.
    """
    groups = group_by_faculty(course_rows, column)

    # Step 1: the course prior, which is our guess before looking at the faculty.
    # fmean is an average where some values can count more than others.
    m0 = fmean([row[column] for row in course_rows], recency_weights(course_rows, newest))
    prior_mean = m0 + shift
    tau2 = between_faculty_variance(groups)

    # Step 2: the faculty's own data. An old class counts as less than one class,
    # so k is the sum of the weights, e.g. 1 + 0.9 + 0.81 = 2.71 for three classes.
    faculty_weights = recency_weights(faculty_rows, newest)
    k = sum(faculty_weights)
    s2 = within_faculty_variance(groups)

    # Step 3: the shrinkage weight. No classes gives 0; many classes approach 1.
    w = k / (k + s2 / tau2)

    # Step 4: blend the faculty's average with the prior.
    if k == 0:
        estimate = prior_mean
    else:
        mf = fmean([row[column] for row in faculty_rows], faculty_weights)
        estimate = w * mf + (1 - w) * prior_mean

    # Step 5: doubt about the faculty + normal semester-to-semester wobble + doubt
    # about the style if reports disagree. Both doubts fade as w approaches 1.
    var_hat = (1 - w) * tau2 + s2 + (1 - w) * spread
    margin = Z_90 * math.sqrt(var_hat)

    return {
        "low": estimate - margin,
        "mid": estimate,
        "high": estimate + margin,
        "w": w,
    }


def confidence_label(k):
    """Return "high", "medium" or "low" from the number of past classes.

    Why: most students will read a word faster than a weight like 0.83.
    """
    if k >= 4:
        return "high"
    if k >= 2:
        return "medium"
    return "low"


def predict(course_rows, faculty_rows, style_counts=None, class_type="normal"):
    """Predict the cutoff range for each grade, with a confidence label.

    course_rows: every past class of the course, including this faculty's.
    faculty_rows: only the chosen faculty's past classes (may be empty).
    style_counts: marking reports per style, e.g. {"strict": 6}. Optional.
    class_type: "chill", "normal" or "cracked", for a student who knows their class.
    """
    if not course_rows:
        raise ValueError("This course has no past classes to predict from.")

    newest = max(semester_number(row["semester"]) for row in course_rows)

    # Steps 1-5 for the class mean, starting from the marking style if we know it.
    shift, spread = style_shift(style_counts or {})
    mu = shrink(course_rows, faculty_rows, "mean", newest, shift, spread)
    for key in ("low", "mid", "high"):
        mean_guess = mu[key] + CLASS_SHIFT[class_type]
        mu[key] = min(100, max(0, mean_guess))  # a class mean cannot leave 0-100

    # Step 6: the same steps for the class SD, which is kept at 1 or more. The style
    # is not used, because it says how high marks are, not how spread out they are.
    sd = shrink(course_rows, faculty_rows, "sd", newest)
    for key in ("low", "mid", "high"):
        sd[key] = max(MIN_SD, sd[key])

    # Step 7: turn a low, middle and high class mean into cutoffs.
    typical_n = round(median([row["n"] for row in course_rows]))
    low = grading.cutoffs(mu["low"], sd["mid"], typical_n)
    mid = grading.cutoffs(mu["mid"], sd["mid"], typical_n)
    high = grading.cutoffs(mu["high"], sd["mid"], typical_n)
    ranges = {}
    for grade in grading.GRADES:
        # min and max are needed for S: when nobody reaches the S line, the top-3
        # rule takes over, so a higher class mean can give a lower S cutoff.
        options = [low[grade], mid[grade], high[grade]]
        ranges[grade] = {
            "low": min(options),
            "mid": mid[grade],
            "high": max(options),
        }

    # Step 8: say how much data is behind the prediction.
    k = len(faculty_rows)
    return {
        "cutoffs": ranges,
        "mean": mu,
        "sd": sd,
        "typical_n": typical_n,
        "k": k,
        "effective_k": sum(recency_weights(faculty_rows, newest)),
        "w": mu["w"],
        "course_classes": len(course_rows),
        "confidence": confidence_label(k),
    }
