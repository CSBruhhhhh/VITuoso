"""Marking style: turns anonymous report counts into a small nudge for Sigma.

It describes marking only. It is not a rating of the faculty or their teaching,
and it is never shown on the page. Sigma uses it only as a starting point.
"""

# How many marks a style moves the expected class mean, up or down.
# ASSUMPTION (owner's estimate): to be learned from real class data later
STYLE_SHIFT = {
    "lenient": 1.5,         # gives marks easily, even for average answers
    "good_answers": 0.5,    # generous only when an answer is good
    "best_answer": 0.0,     # compares every paper with the best one
    "steady_average": 0.0,  # easy in some parts, strict in others
    "strict": -1.5,         # full marks are rare, small mistakes cost marks
}

MIN_REPORTS = 5  # below this, one or two people could decide the result


def style_shift(counts):
    """Return (shift, spread) from one faculty's report counts.

    counts looks like {"lenient": 4, "strict": 1}.
    shift: how many marks to move the starting guess. It is an average of the
    STYLE_SHIFT values, where a style with more reports counts more.
    spread: how much the reports disagree. It is 0 if everyone picked the same
    style. Why: if students disagree, Sigma should be less sure.
    """
    total = sum(counts.values())
    if total < MIN_REPORTS:
        return 0.0, 0.0

    shift = sum(count * STYLE_SHIFT[style] for style, count in counts.items()) / total
    spread = sum(
        count * (STYLE_SHIFT[style] - shift) ** 2 for style, count in counts.items()
    ) / total
    return shift, spread
