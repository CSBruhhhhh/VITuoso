"""Marking style: how a faculty marks papers, according to anonymous reports.

It describes marking only. It is not a rating of the faculty or their teaching.
"""

STYLES = {
    "lenient": {
        "label": "Lenient",
        "advice": "Gives marks easily, even for average answers.",
    },
    "good_answers": {
        "label": "Rewards good answers",
        "advice": "Generous when an answer is good, careful when it is not.",
    },
    "best_answer": {
        "label": "Compares with the best answer",
        "advice": "Full marks are possible, but if someone wrote a better answer, "
                  "expect a mark or two less, like 48 or 49 out of 50.",
    },
    "steady_average": {
        "label": "Keeps the average steady",
        "advice": "Easy in some parts and strict in others, like easy CATs but a "
                  "strict FAT, so the class average stays about the same.",
    },
    "strict": {
        "label": "Strict",
        "advice": "Full marks are rare, and small mistakes cost marks.",
    },
}

MIN_REPORTS = 5  # below this, one or two people could decide the result


def summarise(reports):
    """Return the marking style most students reported, if they agree enough.

    reports is a list of style names, e.g. ["strict", "lenient", "strict"].
    Why more than half is needed: with votes split between styles, naming a
    winner would sound more certain than the reports really are.
    """
    total = len(reports)
    result = {"style": None, "agree": 0, "report_count": total}

    if total < MIN_REPORTS:
        result["label"] = "Not enough reports yet"
        result["advice"] = f"At least {MIN_REPORTS} reports are needed to show a style."
        return result

    top_style = max(STYLES, key=reports.count)
    result["agree"] = reports.count(top_style)
    if result["agree"] <= total / 2:
        result["label"] = "Students disagree"
        result["advice"] = "No single style was picked by more than half of the reports."
        return result

    result["style"] = top_style
    result["label"] = STYLES[top_style]["label"]
    result["advice"] = STYLES[top_style]["advice"]
    return result
