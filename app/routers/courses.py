"""Courses, their faculty, and adding a past class's stats."""

import sqlite3

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request

from app import db as database
from app.branches import usual_semester
from app.kernel.grading import ABSOLUTE_CUTOFFS
from app.real_classes import REAL_CLASSES, get_real_class
from app.schemas import ClassStatsIn, CourseOut, Created, FacultyOut, RealClassOut
from app.spam import spam_problem

router = APIRouter(prefix="/api", tags=["Courses"])

# Ready-made values for /docs, so that every request there works with one click.
EXAMPLES = {
    "calculus": {"summary": "Multivariable Calculus", "value": "BAMAT101"},
    "chemistry": {"summary": "Applied Chemistry", "value": "BACHY105"},
    "data structures": {"summary": "Data Structures and Algorithms", "value": "BACSE105"},
}
CourseInPath = Annotated[str, Path(description="Course code", openapi_examples=EXAMPLES)]
CourseInQuery = Annotated[str, Query(description="Course code", openapi_examples=EXAMPLES)]


def require_course(db, code):
    """Return the course, or stop with a clear 404.

    Why: almost every endpoint needs this check, so it lives in one place.
    """
    course = database.get_course(db, code)
    if course is None:
        raise HTTPException(404, f"Unknown course: {code}")
    return course


def require_theory(db, code):
    """Return the course, or stop if it is unknown or has fixed marks.

    Why: VIT grades labs, projects and soft skills with fixed marks (regulations 9.5), and
    they have no CATs or modules. Predictions, FAT marks and module reviews make no sense for them.
    """
    course = require_course(db, code)
    if course["fixed_marks"]:
        marks = ", ".join(f"{grade} {mark}" for grade, mark in ABSOLUTE_CUTOFFS.items())
        raise HTTPException(
            422, f"{code} always uses VIT's fixed marks, like every lab, project and soft skills course: {marks}."
        )
    return course


def require_faculty(db, faculty_id):
    """Return the faculty member, or stop with a clear 404.

    Why the try: a number too big for SQLite raises OverflowError. No faculty can
    have that id, so it is treated as unknown.
    """
    try:
        faculty = database.get_faculty(db, faculty_id)
    except OverflowError:
        faculty = None
    if faculty is None:
        raise HTTPException(404, f"Unknown faculty id: {faculty_id}")
    return faculty


@router.get("/courses", response_model=list[CourseOut])
def list_courses(
    semester: Annotated[int | None, Query(ge=1, le=8, description="Only this semester")] = None,
    db=Depends(database.get_db),
):
    """List every course, or only those usually taken in one semester."""
    courses = [
        {**row, "semester": usual_semester(row["code"])} for row in database.get_courses(db)
    ]
    return [course for course in courses if semester in (None, course["semester"])]


@router.get("/courses/{code}/faculty", response_model=list[FacultyOut])
def list_faculty(code: CourseInPath, db=Depends(database.get_db)):
    """List the faculty who have past class stats for this course."""
    require_course(db, code)
    return [dict(row) for row in database.get_course_faculty(db, code)]


@router.get("/real-classes", response_model=list[RealClassOut])
def list_real_classes():
    """Compare our grading rules with the cutoffs VIT published for four real classes.

    Everything else in this API is simulated. Sigma does not learn from these.
    """
    return [get_real_class(code) for code in REAL_CLASSES]


def save_class_stats(db, stats, ip):
    """Check one past class and store it. Used by both the API and the page.

    ip: the sender's address, used for the spam check and never stored.
    """
    require_theory(db, stats.course)
    require_faculty(db, stats.faculty_id)
    problem = spam_problem(ip, stats)
    if problem:
        raise HTTPException(429, problem)
    try:
        return database.add_class_stats(
            db, stats.course, stats.faculty_id, stats.semester,
            stats.mean, stats.sd, stats.n,
        )
    except sqlite3.IntegrityError:
        # The UNIQUE rule on class_stats: one row per course, faculty and semester.
        raise HTTPException(409, "Stats for this class have already been added.")


@router.post("/class-stats", response_model=Created, status_code=201)
def add_class_stats(stats: ClassStatsIn, request: Request, db=Depends(database.get_db)):
    """Add the average, SD and size of one past class. Sigma uses it straight away.

    Each IP address can send 5 an hour. Never send any one student's marks.
    """
    return {"id": save_class_stats(db, stats, request.client.host)}
