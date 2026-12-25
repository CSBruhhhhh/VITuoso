"""Fills the database with SIMULATED data. None of it describes real classes.

Run it with: python seed.py
Warning: it clears everything in the database first.
"""

import csv
import random
from pathlib import Path

from app import db as database

RANDOM_SEED = 42  # the same seed always gives the same "random" data

# Every other course, with real codes, names and credits from VIT's public curricula. They
# get no invented classes, so the app says "no past classes yet" for them.
COURSE_LIST = Path(__file__).parent / "data" / "courses.csv"

# The demo courses. Their codes, names and credits are just as real, from curricula such as
# https://vit.ac.in/wp-content/uploads/2026/08/BAI-2026-2027.pdf
# Everything after the credits is invented.
COURSES = [
    # code, name, theory credits, lab credits, difficulty of modules 1-5, hours, reviewers
    ("BACSE103", "Computation Structures", 3, 1, [3.0, 3.4, 3.9, 3.6, 4.1], 6, 12),
    ("BACSE104", "Structured and Object-Oriented Programming", 2, 2, [2.4, 3.6, 2.9, 3.2, 3.3], 5, 14),
    ("BACSE105", "Data Structures and Algorithms", 3, 1, [3.8, 3.5, 4.2, 4.5, 4.1], 8, 20),
    ("BACSE106", "Operating Systems", 3, 1, [2.6, 3.9, 4.1, 3.8, 3.0], 7, 13),
    ("BAMAT205", "Discrete Mathematics and Linear Algebra", 4, 0, [2.5, 3.9, 4.1, 3.4, 3.2], 5, 9),
    ("BAPHY105", "Engineering Physics", 3, 1, [2.9, 3.9, 3.6, 3.0, 3.1], 4, 4),
    # First-semester courses. New ones go at the end, so older classes stay the same.
    ("BAMAT101", "Multivariable Calculus and Differential Equations", 3, 1, [2.8, 3.6, 4.0, 4.3, 4.4], 7, 16),
    ("BAENG101", "Technical English Communication", 3, 1, [1.6, 2.0, 2.2, 1.9, 2.4], 2, 9),
    ("BAEEE101", "Basic Engineering", 3, 1, [2.5, 3.4, 3.0, 3.8, 3.6], 4, 11),
    ("BACHY105", "Applied Chemistry", 3, 1, [2.7, 3.1, 3.5, 2.9, 3.7], 4, 12),
    ("BACHY106", "Chemistry for Electrical and Electronics Engineering", 3, 1, [2.6, 3.3, 3.2, 3.5, 3.4], 4, 7),
    ("BACHY107", "Applied Chemistry for Electronics Engineering", 3, 1, [3.0, 2.8, 3.6, 3.3, 3.8], 4, 7),
    ("BACHY109", "Applied Chemistry for Engineers", 3, 1, [2.4, 3.0, 3.3, 3.6, 3.2], 4, 6),
    ("BACHY103", "Chemistry for Civil Engineers", 3, 1, [2.5, 2.9, 3.4, 3.1, 3.5], 4, 5),
    # Lab-only: graded with fixed marks and no modules, so there is nothing to invent.
    ("BACSE101", "Problem Solving Using Python", 0, 2, None, None, None),
]
FACULTY = [f"Faculty {letter}" for letter in "ABCDEFGH"]
# Invented marking reports: how many students picked each style, in every course.
# The mix follows public student comments about 47 VIT teachers: 26 lenient, 10 strict, 8
# generous to good answers and 3 mixed. With 8 faculty, the closest is 4, 2, 1 and 1. Only
# those totals were used, never a name.
# Who gets which style fits the invented classes: the lenient ones have the highest averages,
# the strict ones the lowest, and F is the closest to the course average.
MARKING = {
    "Faculty A": {"good_answers": 7, "lenient": 2},
    "Faculty B": {"lenient": 6, "good_answers": 3},
    "Faculty C": {"strict": 6, "steady_average": 3},
    "Faculty D": {"lenient": 3},  # below 5 reports, so Sigma ignores it
    "Faculty E": {"lenient": 7, "good_answers": 2},
    "Faculty F": {"steady_average": 4, "lenient": 2, "strict": 2},
    "Faculty G": {"strict": 8, "steady_average": 1},
    "Faculty H": {"lenient": 8, "good_answers": 1},
}
SEMESTERS = [
    "Fall 2023", "Winter 2024", "Fall 2024", "Winter 2025", "Fall 2025", "Winter 2026",
]


def clamp(value, low, high):
    """Keep a value between low and high, so random extremes stay realistic."""
    return max(low, min(high, value))


def read_course_list():
    """Return the courses without demo data, as rows ready for the database."""
    with open(COURSE_LIST, encoding="utf-8", newline="") as file:
        return [
            (row["code"], row["name"], float(row["theory_credits"]), float(row["lab_credits"]))
            for row in csv.DictReader(file)
        ]


def add_classes(db, rng, code):
    """Invent the past classes of one course.

    Why offsets: each faculty gets a fixed habit (usual_mean, usual_sd), and each
    semester wobbles around it. Those are the two effects Sigma has to separate.
    """
    course_mean = rng.uniform(76, 79)
    for faculty_id in rng.sample(range(1, len(FACULTY) + 1), rng.randint(4, 6)):
        usual_mean = course_mean + rng.uniform(-6, 6)
        usual_sd = rng.uniform(6, 9)
        semester_count = rng.randint(1, len(SEMESTERS))
        for semester in SEMESTERS[-semester_count:]:
            database.add_class_stats(
                db, code, faculty_id, semester,
                mean=round(rng.gauss(usual_mean, 2), 2),
                sd=round(clamp(rng.gauss(usual_sd, 0.7), 5, 10), 2),
                n=rng.randint(40, 70),
            )


def add_reviews(db, rng, code, module_difficulty, hours, reviewers):
    """Invent module reviews scattered around each module's typical difficulty.

    Why some are skipped: real students would not review every module. The harder
    a module is, the more often its reviewers say that notes were not enough.
    """
    for _ in range(reviewers):
        for module, typical in enumerate(module_difficulty, start=1):
            if rng.random() < 0.4:
                continue
            difficulty = clamp(round(rng.gauss(typical, 0.8)), 1, 5)
            database.add_review(
                db, code, module, difficulty,
                notes_enough=rng.random() > (difficulty - 1) / 5,
                hours_per_week=clamp(round(rng.gauss(hours, 1.5) * 2) / 2, 0, 25),
            )


def add_marking_counts(db, code):
    """Store every faculty's marking counts for one course.

    Why even faculty with no past classes in it: they are the ones Sigma uses the
    marking style for most.
    """
    with db:
        for faculty_id, label in enumerate(FACULTY, start=1):
            for style, count in MARKING[label].items():
                db.execute(
                    "INSERT INTO marking_counts VALUES (?, ?, ?, ?)",
                    (code, faculty_id, style, count),
                )


def fill(db, random_seed=RANDOM_SEED):
    """Clear the database and fill it with simulated data.

    random_seed: backtest.py passes others, to test on many invented data sets.
    Why its own random generators: tests get exactly the same data as the demo, and
    changing the invented reviews does not change the invented classes.
    Why the tables are dropped: an older database file may have different columns.
    """
    class_rng = random.Random(random_seed)
    review_rng = random.Random(random_seed + 1)
    # Tables that point at other tables must go first. marking_reports is an old table
    # that held single reports, so it is removed from older database files too.
    for table in ("marking_reports", "marking_counts", "reviews", "class_stats",
                  "faculty", "courses"):
        db.execute(f"DROP TABLE IF EXISTS {table}")
    database.init_db(db)
    with db:
        db.executemany("INSERT INTO faculty (label) VALUES (?)", [(f,) for f in FACULTY])
        db.executemany(
            """INSERT INTO courses (code, name, theory_credits, lab_credits)
               VALUES (?, ?, ?, ?)""",
            [course[:4] for course in COURSES] + read_course_list(),
        )
    for code, _, theory_credits, _, module_difficulty, hours, reviewers in COURSES:
        if theory_credits == 0:
            continue
        add_classes(db, class_rng, code)
        add_reviews(db, review_rng, code, module_difficulty, hours, reviewers)
        add_marking_counts(db, code)


def print_summary(db):
    """Print what was created, so it is obvious that seeding worked."""
    print("Filled vituoso.db with SIMULATED data (no real classes or people):")
    for code, *_ in COURSES:
        print(
            f"  {code}: {len(database.get_course_faculty(db, code))} faculty, "
            f"{len(database.get_class_stats(db, code))} past classes, "
            f"{len(database.get_reviews(db, code))} module reviews"
        )
    print(f"  and {len(read_course_list())} more real VIT courses, without any data yet")


if __name__ == "__main__":
    connection = database.connect()
    fill(connection)
    print_summary(connection)
    connection.close()
