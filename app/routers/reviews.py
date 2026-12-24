"""Anonymous course difficulty reviews."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from app import db as database
from app.routers import kernel
from app.routers.courses import CourseInPath, require_theory
from app.schemas import Created, DifficultyOut, ReviewIn
from app.spam import spam_problem

router = APIRouter(prefix="/api", tags=["Course difficulty"])

DEFAULT_DIFFICULTY = 3.0  # the middle of 1-5, used until the first review arrives


def course_difficulty(db, course, slot=None):
    """Fetch one course's reviews and summarise them for a FAT slot."""
    reviews = database.get_reviews(db, course["code"])
    global_mean = database.get_average_difficulty(db)
    if global_mean is None:
        global_mean = DEFAULT_DIFFICULTY

    summary = kernel.run("difficulty", reviews=reviews, global_mean=global_mean, slot=slot)

    for key in ("difficulty", "hours_median", "hours_iqr"):
        if summary[key] is not None:
            summary[key] = round(summary[key], 1)
    for module in summary["modules"]:
        module["difficulty"] = round(module["difficulty"], 1)
        module["weight"] = round(module["weight"], 2)
    return {"code": course["code"], "name": course["name"], **summary}


def save_review(db, review, ip):
    """Check the course exists and it is not spam, then store the review.

    ip: the sender's address, used for the spam check and never stored with the review.
    Why 429: it is the standard status code for "too many requests".
    """
    require_theory(db, review.course)
    problem = spam_problem(ip, review)
    if problem:
        raise HTTPException(429, problem)
    return database.add_review(
        db, review.course, review.module, review.difficulty,
        review.notes_enough, review.hours_per_week,
    )


@router.post("/reviews", response_model=Created, status_code=201)
def add_review(review: ReviewIn, request: Request, db=Depends(database.get_db)):
    """Add an anonymous review of one module. Each IP address can send 5 an hour."""
    return {"id": save_review(db, review, request.client.host)}


@router.get("/courses/{code}/difficulty", response_model=DifficultyOut)
def get_difficulty(
    code: CourseInPath,
    slot: Annotated[str | None, Query(pattern="^[A-G][12]$", description="FAT slot, A1 to G2")] = None,
    db=Depends(database.get_db),
):
    """Show a course's overall difficulty, its modules and typical hours per week.

    Add your FAT slot, like A1, to see how the end-of-semester rush affects you.
    """
    return course_difficulty(db, require_theory(db, code), slot)
