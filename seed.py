"""Fills the database with SIMULATED data. None of it describes real classes.

Run it with: python seed.py
Warning: it clears everything in the database first.
"""

import random

from app import db as database

RANDOM_SEED = 42  # the same seed always gives the same "random" data

# The credits are real, from VIT's 2026-27 B.Tech CSE curriculum:
# https://vit.ac.in/wp-content/uploads/2026/08/BAI-2026-2027.pdf
# Everything after them is invented.
COURSES = [
    # code, name, theory credits, lab credits, difficulty of modules 1-5, hours, reviewers
    ("BACSE103", "Computation Structures", 3, 1, [3.0, 3.4, 3.9, 3.6, 4.1], 6, 12),
    ("BACSE104", "Object Oriented Programming", 2, 2, [2.4, 3.6, 2.9, 3.2, 3.3], 5, 14),
    ("BACSE105", "Data Structures and Algorithms", 3, 1, [3.8, 3.5, 4.2, 4.5, 4.1], 8, 20),
    ("BACSE106", "Operating Systems", 3, 1, [2.6, 3.9, 4.1, 3.8, 3.0], 7, 13),
    ("BAMAT205", "Discrete Mathematics", 4, 0, [2.5, 3.9, 4.1, 3.4, 3.2], 5, 9),
    ("BAPHY105", "Engineering Physics", 3, 1, [2.9, 3.9, 3.6, 3.0, 3.1], 4, 4),
]
FACULTY = [f"Faculty {letter}" for letter in "ABCDEFGH"]
# Invented marking reports: how many students picked each style, in every course.
# Chosen to fit the invented classes: H's averages are the highest, E's and G's are
# the lowest, and F's are closest to the course average.
MARKING = {
    "Faculty A": {"good_answers": 7, "lenient": 2},
    "Faculty B": {"best_answer": 8, "strict": 3},
    "Faculty C": {"best_answer": 9, "good_answers": 3},
    "Faculty D": {"best_answer": 3},  # below 5 reports, so Sigma ignores it
    "Faculty E": {"strict": 8, "steady_average": 2},
    "Faculty F": {"steady_average": 6, "best_answer": 1},
    "Faculty G": {"strict": 7, "best_answer": 1},
    "Faculty H": {"lenient": 8, "good_answers": 1},
}
SEMESTERS = [
    "Fall 2023", "Winter 2024", "Fall 2024", "Winter 2025", "Fall 2025", "Winter 2026",
]


def clamp(value, low, high):
    """Keep a value between low and high, so random extremes stay realistic."""
    return max(low, min(high, value))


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
                hours_per_week=clamp(round(rng.gauss(hours, 1.5) * 2) / 2, 0, 40),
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


def fill(db):
    """Clear the database and fill it with simulated data.

    Why its own random generators: tests get exactly the same data as the demo, and
    changing the invented reviews does not change the invented classes.
    Why the tables are dropped: an older database file may have different columns.
    """
    class_rng = random.Random(RANDOM_SEED)
    review_rng = random.Random(RANDOM_SEED + 1)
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
            [course[:4] for course in COURSES],
        )
    for code, _, _, _, module_difficulty, hours, reviewers in COURSES:
        add_classes(db, class_rng, code)
        add_reviews(db, review_rng, code, module_difficulty, hours, reviewers)
        add_marking_counts(db, code)


def print_summary(db):
    """Print what was created, so it is obvious that seeding worked."""
    print("Filled vituoso.db with SIMULATED data (no real classes or people):")
    for course in database.get_courses(db):
        code = course["code"]
        print(
            f"  {code}: {len(database.get_course_faculty(db, code))} faculty, "
            f"{len(database.get_class_stats(db, code))} past classes, "
            f"{len(database.get_reviews(db, code))} module reviews"
        )


if __name__ == "__main__":
    connection = database.connect()
    fill(connection)
    print_summary(connection)
    connection.close()
