"""Course difficulty from anonymous reviews, as pure functions with no database."""

from statistics import median, quantiles

PRIOR_WEIGHT = 5  # C: the global average counts as much as 5 extra reviews


def bayesian_average(values, global_mean):
    """Return the average rating, pulled towards the average of all courses.

    Why: two people rating a course 5/5 is weak evidence, so the score should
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


def summarise(difficulties, hours, global_mean):
    """Return the difficulty score, typical hours per week and review count.

    Why hours are None with no reviews: we have nothing to report, and showing
    0 hours would look like a real answer.
    """
    has_reviews = len(hours) > 0
    return {
        "difficulty": bayesian_average(difficulties, global_mean),
        "hours_median": median(hours) if has_reviews else None,
        "hours_iqr": interquartile_range(hours) if has_reviews else None,
        "review_count": len(difficulties),
    }
