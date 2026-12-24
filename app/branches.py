"""VIT's schools and branches, and the courses each one usually takes first.

The course codes come from VIT's own curricula for 2025-26 and 2026-27. Those do not say
which semester a course is in, so "usually first" is an ASSUMPTION based on one branch,
CSE (Data Science). Students can change the list on the page.
"""

# Maths, English, Basic Engineering and Python: the same in every curriculum we found.
COMMON = ["BAMAT101", "BAENG101", "BAEEE101", "BACSE101"]

SCHOOLS = [
    # school, its chemistry course (None = we could not find the school's list), branches
    ("SCOPE", "BACHY105", [
        "CSE", "CSE (Data Science)", "CSE (AI and Machine Learning)",
        "CSE (Bioinformatics)", "CSE and Business Systems",
    ]),
    ("SCORE", None, [
        "CSE (Cyber Security)", "CSE (AI and Data Engineering)", "Information Technology",
    ]),
    ("SELECT", "BACHY106", [
        "EEE", "Electronics and Instrumentation", "Electrical and Computer Science",
    ]),
    ("SENSE", "BACHY107", ["ECE", "VLSI Design", "Electronics and Computer"]),
    ("SMEC", "BACHY109", ["Mechanical"]),
    ("SCE", "BACHY103", ["Civil"]),
    ("SCHEME", None, ["Chemical"]),
    ("SBST", None, ["Biotechnology"]),
    ("SHINE", None, ["Health Sciences"]),
]

# ASSUMPTION: second-semester courses, based on the same one branch.
SECOND_SEMESTER = ["BACSE103", "BACSE104", "BACSE105", "BACSE106", "BAMAT205", "BAPHY105"]


def usual_semester(code):
    """Return the semester a course is usually taken in: 1, 2, or None if we don't know.

    Why not a database column: it is our own guess, not a fact from VIT, so it stays
    here with the other guesses.
    """
    if code in SECOND_SEMESTER:
        return 2
    first = COMMON + [chemistry for _, chemistry, _ in SCHOOLS]
    return 1 if code in first else None


def get_branches():
    """Return every branch with its starting courses, in the order shown on the page.

    Why "checked": the page warns students when we did not find their school's list,
    instead of guessing a chemistry course for them.
    """
    return [
        {
            "name": f"{school}: {branch}",
            "courses": COMMON + ([chemistry] if chemistry else []),
            "checked": chemistry is not None,
        }
        for school, chemistry, branches in SCHOOLS
        for branch in branches
    ]
