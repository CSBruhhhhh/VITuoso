"""Anonymous course difficulty reviews."""

from fastapi import APIRouter, Depends

from app import db as database
from app.routers import kernel
from app.routers.courses import require_course
from app.schemas import Created, DifficultyOut, ReviewIn

router = APIRouter(prefix="/api", tags=["Course difficulty"])

DEFAULT_DIFFICULTY = 3.0  # the middle of 1-5, used until the first review arrives


def course_difficulty(db, course):
    """Fetch one course's reviews and summarise them."""
    reviews = database.get_reviews(db, course["code"])
    global_mean = database.get_average_difficulty(db)
    if global_mean is None:
        global_mean = DEFAULT_DIFFICULTY

    summary = kernel.run(
        "difficulty",
        difficulties=[row["difficulty"] for row in reviews],
        hours=[row["hours_per_week"] for row in reviews],
        global_mean=global_mean,
    )
    for key in ("difficulty", "hours_median", "hours_iqr"):
        if summary[key] is not None:
            summary[key] = round(summary[key], 1)
    return {"code": course["code"], "name": course["name"], **summary}


def save_review(db, review):
    """Check the course exists, then store the review and return its id."""
    require_course(db, review.course)
    return database.add_review(db, review.course, review.hours_per_week, review.difficulty)


@router.post("/reviews", response_model=Created, status_code=201)
def add_review(review: ReviewIn, db=Depends(database.get_db)):
    """Add an anonymous difficulty review."""
    return {"id": save_review(db, review)}


@router.get("/courses/{code}/difficulty", response_model=DifficultyOut)
def get_difficulty(code: str, db=Depends(database.get_db)):
    """Show a course's averaged difficulty and typical hours per week."""
    return course_difficulty(db, require_course(db, code))
