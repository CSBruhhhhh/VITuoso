"""Fills the database with SIMULATED data. None of it describes real classes.

Run it with: python seed.py
Warning: it clears the existing courses, class stats and reviews first.
"""

import random

from app import db as database

RANDOM_SEED = 42  # the same seed always gives the same "random" data

# The credits are real, from VIT's 2026-27 B.Tech CSE curriculum:
# https://vit.ac.in/wp-content/uploads/2026/08/BAI-2026-2027.pdf
# Everything after them is invented.
COURSES = [
    # code, name, theory credits, lab credits, difficulty, hours per week, reviews
    ("BACSE103", "Computation Structures", 3, 1, 3.6, 6, 7),
    ("BACSE104", "Object Oriented Programming", 2, 2, 2.8, 5, 9),
    ("BACSE105", "Data Structures and Algorithms", 3, 1, 4.0, 8, 14),
    ("BACSE106", "Operating Systems", 3, 1, 3.7, 7, 8),
    ("BAMAT205", "Discrete Mathematics", 4, 0, 3.3, 5, 5),
    ("BAPHY105", "Engineering Physics", 3, 1, 2.9, 4, 2),
]
FACULTY = [f"Faculty {letter}" for letter in "ABCDEFGH"]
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


def add_reviews(db, rng, code, difficulty, hours, count):
    """Invent difficulty reviews scattered around a typical value."""
    for _ in range(count):
        database.add_review(
            db, code,
            hours_per_week=clamp(round(rng.gauss(hours, 1.5) * 2) / 2, 0, 40),
            difficulty=clamp(round(rng.gauss(difficulty, 0.8)), 1, 5),
        )


def fill(db):
    """Clear the database and fill it with simulated data.

    Why its own random generator: tests get exactly the same data as the demo.
    Why the tables are dropped: an older database file may have different columns.
    """
    rng = random.Random(RANDOM_SEED)
    # Tables that point at other tables must go first.
    for table in ("reviews", "class_stats", "faculty", "courses"):
        db.execute(f"DROP TABLE IF EXISTS {table}")
    database.init_db(db)
    with db:
        db.executemany("INSERT INTO faculty (label) VALUES (?)", [(f,) for f in FACULTY])
        db.executemany(
            """INSERT INTO courses (code, name, theory_credits, lab_credits)
               VALUES (?, ?, ?, ?)""",
            [course[:4] for course in COURSES],
        )
    for code, _, _, _, difficulty, hours, review_count in COURSES:
        add_classes(db, rng, code)
        add_reviews(db, rng, code, difficulty, hours, review_count)


def print_summary(db):
    """Print what was created, so it is obvious that seeding worked."""
    print("Filled vituoso.db with SIMULATED data (no real classes or people):")
    for course in database.get_courses(db):
        code = course["code"]
        print(
            f"  {code}: {len(database.get_course_faculty(db, code))} faculty, "
            f"{len(database.get_class_stats(db, code))} past classes, "
            f"{len(database.get_reviews(db, code))} reviews"
        )


if __name__ == "__main__":
    connection = database.connect()
    fill(connection)
    print_summary(connection)
    connection.close()
