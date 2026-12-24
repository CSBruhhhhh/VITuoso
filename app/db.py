"""Everything about the SQLite database: connecting, creating tables, queries."""

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "vituoso.db"

TABLES = """
CREATE TABLE IF NOT EXISTS courses (
  code TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  theory_credits REAL NOT NULL,   -- lectures + tutorials, 0 = lab-only course
  lab_credits REAL NOT NULL       -- 0 = theory-only course
);

CREATE TABLE IF NOT EXISTS faculty (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  label TEXT NOT NULL UNIQUE      -- 'Faculty A' style labels, never real names
);

CREATE TABLE IF NOT EXISTS class_stats (  -- one row = one past class
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  course_code TEXT NOT NULL REFERENCES courses(code),
  faculty_id INTEGER NOT NULL REFERENCES faculty(id),
  semester TEXT NOT NULL,
  mean REAL NOT NULL,             -- class mean of the final total (0-100)
  sd REAL NOT NULL,               -- class standard deviation
  n INTEGER NOT NULL,             -- class size
  UNIQUE (course_code, faculty_id, semester)
);

CREATE TABLE IF NOT EXISTS reviews (      -- one row = one anonymous module review
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  course_code TEXT NOT NULL REFERENCES courses(code),
  module INTEGER NOT NULL,        -- 1 to 5
  difficulty INTEGER NOT NULL,    -- 1 to 5
  notes_enough INTEGER NOT NULL,  -- 1 = good notes were enough to manage, 0 = not
  hours_per_week REAL NOT NULL,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS marking_counts (  -- tallies only, never single reports
  course_code TEXT NOT NULL REFERENCES courses(code),
  faculty_id INTEGER NOT NULL REFERENCES faculty(id),
  style TEXT NOT NULL,            -- a key of STYLE_SHIFT in parts/marking.py
  count INTEGER NOT NULL,         -- how many students reported this style
  PRIMARY KEY (course_code, faculty_id, style)
);
"""


def connect(path=DB_PATH):
    """Open the database file and return the connection.

    Why each setting: Row lets us write row["mean"] instead of row[4]. SQLite
    ignores REFERENCES rules unless foreign_keys is on. FastAPI may open and use
    a connection on different threads, which SQLite blocks by default.
    """
    db = sqlite3.connect(path, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def init_db(db):
    """Create any tables that do not exist yet.

    Why IF NOT EXISTS: this runs every time the app starts, and must not touch
    data that is already there.
    """
    db.executescript(TABLES)


def get_db():
    """Give one request its own connection, and close it afterwards.

    Why yield: FastAPI runs the code before it, handles the request, then comes
    back to run the code after it, even if the request failed.
    """
    db = connect()
    try:
        yield db
    finally:
        db.close()


# --- Reading. The ? marks keep user input as data, so it can never run as SQL. ---

# Why these two are worked out here: storing them as well as the credits would mean columns
# that could disagree.
#
# fixed_marks: VIT never grades labs, projects and soft skills relative to the class
# (regulations 9.5). Labs have no theory credits, soft skills codes start with BASTS, and
# projects and internships end in 91 or 99, like BACSE291 and BACSE399.
COURSE_COLUMNS = """*, lab_credits > 0 AS has_lab,
    theory_credits = 0 OR code GLOB 'BASTS*' OR code GLOB '*9[19]' AS fixed_marks"""


def get_courses(db):
    """Return every course, sorted by code."""
    return db.execute(f"SELECT {COURSE_COLUMNS} FROM courses ORDER BY code").fetchall()


def get_reviewed_courses(db):
    """Return the courses that have at least one review, sorted by code.

    Why: most of the 300 or so courses have none, and a page of empty cards helps nobody.
    """
    return db.execute(
        f"""SELECT {COURSE_COLUMNS} FROM courses
            WHERE code IN (SELECT course_code FROM reviews) ORDER BY code"""
    ).fetchall()


def get_course(db, code):
    """Return one course, or None if the code is unknown."""
    return db.execute(
        f"SELECT {COURSE_COLUMNS} FROM courses WHERE code = ?", (code,)
    ).fetchone()


def get_faculty(db, faculty_id):
    """Return one faculty member, or None if the id is unknown."""
    return db.execute("SELECT * FROM faculty WHERE id = ?", (faculty_id,)).fetchone()


def get_all_faculty(db):
    """Return every faculty label, for the form that adds a class."""
    return db.execute("SELECT * FROM faculty ORDER BY label").fetchall()


def get_course_faculty(db, code):
    """Return the faculty who have at least one past class for this course."""
    return db.execute(
        """SELECT DISTINCT faculty.id, faculty.label
           FROM faculty JOIN class_stats ON class_stats.faculty_id = faculty.id
           WHERE class_stats.course_code = ?
           ORDER BY faculty.label""",
        (code,),
    ).fetchall()


def get_class_stats(db, code):
    """Return every past class of a course, which is what Sigma learns from."""
    return db.execute(
        "SELECT * FROM class_stats WHERE course_code = ?", (code,)
    ).fetchall()


def get_reviews(db, code):
    """Return every module review of a course."""
    return db.execute("SELECT * FROM reviews WHERE course_code = ?", (code,)).fetchall()


def get_average_difficulty(db):
    """Return the average difficulty over all reviews, or None if there are none."""
    return db.execute("SELECT AVG(difficulty) FROM reviews").fetchone()[0]


def get_marking_counts(db, code, faculty_id):
    """Return how many reports each style has, e.g. {"lenient": 4, "strict": 1}.

    Why a dictionary: Sigma needs to look up the count of each style by name.
    """
    rows = db.execute(
        "SELECT style, count FROM marking_counts WHERE course_code = ? AND faculty_id = ?",
        (code, faculty_id),
    ).fetchall()
    return {row["style"]: row["count"] for row in rows}


# --- Writing. "with db" saves the change, or undoes it if something fails. ---

def add_class_stats(db, code, faculty_id, semester, mean, sd, n):
    """Save one past class and return its new id."""
    with db:
        cursor = db.execute(
            """INSERT INTO class_stats (course_code, faculty_id, semester, mean, sd, n)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (code, faculty_id, semester, mean, sd, n),
        )
    return cursor.lastrowid


def add_review(db, code, module, difficulty, notes_enough, hours_per_week):
    """Save one anonymous module review and return its new id."""
    with db:
        cursor = db.execute(
            """INSERT INTO reviews
               (course_code, module, difficulty, notes_enough, hours_per_week)
               VALUES (?, ?, ?, ?, ?)""",
            (code, module, difficulty, notes_enough, hours_per_week),
        )
    return cursor.lastrowid


def add_marking_report(db, code, faculty_id, style):
    """Add 1 to the count of one marking style.

    Why ON CONFLICT: the first report of a style creates its row with count 1.
    After that the row already exists, so the same command adds 1 to it instead.
    """
    with db:
        db.execute(
            """INSERT INTO marking_counts (course_code, faculty_id, style, count)
               VALUES (?, ?, ?, 1)
               ON CONFLICT (course_code, faculty_id, style) DO UPDATE SET count = count + 1""",
            (code, faculty_id, style),
        )
