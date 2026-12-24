"""Sigma's predicted grade cutoffs."""

from fastapi import APIRouter, Depends, HTTPException

from app import db as database
from app.routers import kernel
from app.routers.courses import require_course, require_faculty
from app.schemas import PredictionOut

router = APIRouter(prefix="/api", tags=["Sigma"])


def predict_cutoffs(db, course, faculty_id):
    """Fetch the past classes and marking style counts, then run Sigma on them.

    Why it is separate: the API, the web page and "where do I stand" all need it.
    """
    require_course(db, course)
    require_faculty(db, faculty_id)
    course_rows = database.get_class_stats(db, course)
    if not course_rows:
        raise HTTPException(404, f"No past classes have been added for {course} yet.")
    faculty_rows = [row for row in course_rows if row["faculty_id"] == faculty_id]

    prediction = kernel.run(
        "sigma",
        course_rows=course_rows,
        faculty_rows=faculty_rows,
        style_counts=database.get_marking_counts(db, course, faculty_id),
    )

    # Round only at the end, so the maths itself stays exact.
    prediction["w"] = round(prediction["w"], 2)
    prediction["effective_k"] = round(prediction["effective_k"], 2)
    for name in ("mean", "sd"):
        prediction[name] = {key: round(value, 2) for key, value in prediction[name].items()}
    return prediction


@router.get("/cutoffs", response_model=PredictionOut)
def get_cutoffs(course: str, faculty_id: int, db=Depends(database.get_db)):
    """Predict the S to E cutoffs for a course and faculty."""
    return predict_cutoffs(db, course, faculty_id)
