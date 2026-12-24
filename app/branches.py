"""VIT's branches, and the courses each one usually takes in semesters 1 to 8.

The courses come from VIT's own curricula and are in data/semester_courses.csv. VIT does not
say which semester a course is in, so that part is an ASSUMPTION. It follows the rules VIT
does publish: a code's first digit is its level (BACSE2xx is year 2), prerequisites come
first, and a semester has at most 27 credits. Students can change the list on the page.
"""

import csv
from pathlib import Path

COURSE_LIST = Path(__file__).parent.parent / "data" / "semester_courses.csv"
USUAL_BRANCH = "SCOPE: CSE (Data Science)"  # the only one whose first semester was confirmed

# We only found some of these branches' courses, and the page says so.
PARTIAL = {
    "SCORE: CSE (AI and Data Engineering)", "SCORE: Information Technology",
    "SCE: Civil", "SCHEME: Chemical",
}


def read_course_list():
    """Return every branch's courses, e.g. {"SCE: Civil": {1: ["BAMAT101", ...], 2: [...]}}."""
    branches = {}
    with open(COURSE_LIST, encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            semesters = branches.setdefault(f"{row['school']}: {row['branch']}", {})
            semesters.setdefault(int(row["semester"]), []).append(row["code"])
    return branches


BRANCHES = read_course_list()  # read once, when the app starts


def usual_semester(code):
    """Return the semester a course is usually taken in, or None if we don't know.

    Why one branch goes first: a few courses are in different semesters in different
    branches, and this is the branch we know the most about.
    """
    for semesters in [BRANCHES[USUAL_BRANCH], *BRANCHES.values()]:
        for semester, codes in semesters.items():
            if code in codes:
                return semester
    return None


def get_branches():
    """Return every branch with its courses by semester, in the order shown on the page."""
    return [
        {"name": name, "semesters": semesters, "partial": name in PARTIAL}
        for name, semesters in BRANCHES.items()
    ]
