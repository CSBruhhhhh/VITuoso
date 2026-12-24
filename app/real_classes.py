"""Four REAL classes: the project owner's own, from their first semester at VIT.

Everything else in this project is simulated. These are only class totals and VIT's
published cutoffs, with no faculty and no student's marks. They are used to check the
grading rules, and the GPA tab offers their cutoffs. They are never mixed into the
simulated data, so Sigma does not learn from them.
"""

from app.kernel import grading

SEMESTER = "Fall 2026"
REAL_CLASSES = {
    # course: class average, SD, size, and the cutoffs VIT published for it
    "BACHY105": {"mean": 89.82, "sd": 6.05, "n": 56,
                 "published": {"S": 97, "A": 93, "B": 87, "C": 84, "D": 81, "E": 50}},
    "BAEEE101": {"mean": 85.0, "sd": 5.92, "n": 56,
                 "published": {"S": 93, "A": 88, "B": 82, "C": 79, "D": 76, "E": 50}},
    "BAENG101": {"mean": 82.93, "sd": 4.40, "n": 58,
                 "published": {"S": 89, "A": 85, "B": 81, "C": 79, "D": 76, "E": 50}},
    "BAMAT101": {"mean": 85.80, "sd": 10.04, "n": 56,
                 "published": {"S": 97, "A": 91, "B": 81, "C": 76, "D": 71, "E": 50}},
}


def get_real_class(code):
    """Return one real class with VIT's published cutoffs and ours, or None.

    Why both: comparing them is the only test of the grading rules on numbers that
    really happened, instead of ones we invented to suit the rules.
    """
    if code not in REAL_CLASSES:
        return None
    real = REAL_CLASSES[code]
    ours = grading.cutoffs(real["mean"], real["sd"], real["n"])
    return {"course": code, "semester": SEMESTER, **real, "calculated": ours}
