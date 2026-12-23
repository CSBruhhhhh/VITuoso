"""Courses, their faculty, and adding a past class's stats."""

import sqlite3

from fastapi import APIRouter, Depends, HTTPException

from app import db as database
from app.schemas import ClassStatsIn, CourseOut, Created, FacultyOut

router = APIRouter(prefix="/api", tags=["Courses"])


def require_course(db, code):
    """Return the course, or stop with a clear 404.

    Why: almost every endpoint needs this check, so it lives in one place.
    """
    course = database.get_course(db, code)
    if course is None:
        raise HTTPException(404, f"Unknown course: {code}")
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
def list_courses(db=Depends(database.get_db)):
    """List every course."""
    return [dict(row) for row in database.get_courses(db)]


@router.get("/courses/{code}/faculty", response_model=list[FacultyOut])
def list_faculty(code: str, db=Depends(database.get_db)):
    """List the faculty who have past class stats for this course."""
    require_course(db, code)
    return [dict(row) for row in database.get_course_faculty(db, code)]


@router.post("/class-stats", response_model=Created, status_code=201)
def add_class_stats(stats: ClassStatsIn, db=Depends(database.get_db)):
    """Add the mean, SD and size of one past class."""
    require_course(db, stats.course)
    require_faculty(db, stats.faculty_id)
    try:
        new_id = database.add_class_stats(
            db, stats.course, stats.faculty_id, stats.semester,
            stats.mean, stats.sd, stats.n,
        )
    except sqlite3.IntegrityError:
        # The UNIQUE rule on class_stats: one row per course, faculty and semester.
        raise HTTPException(409, "Stats for this class have already been added.")
    return {"id": new_id}
