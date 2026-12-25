"""Where do I stand: current total and the FAT marks needed."""

from fastapi import APIRouter, Depends, HTTPException

from app import db as database
from app.kernel import grading
from app.routers import kernel
from app.routers.courses import require_theory
from app.routers.cutoffs import predict_cutoffs
from app.schemas import StandingIn, StandingOut

router = APIRouter(prefix="/api", tags=["Where do I stand"])


def calculate_standing(db, marks):
    """Work out the cutoffs, then run the standing part. Nothing is saved.

    Why class stats come first: real numbers from the student's own class are
    better than a prediction.
    """
    course = require_theory(db, marks.course)
    if course["has_lab"] and marks.lab is None:
        raise HTTPException(422, f"{marks.course} has a lab, so lab marks are needed.")

    if marks.mean is not None:
        mean, sd, n = marks.mean, marks.sd, marks.n
        cutoffs = grading.cutoffs(mean, sd, n)
    else:
        prediction = predict_cutoffs(db, marks.course, marks.faculty_id, marks.class_type)
        mean, sd = prediction["mean"]["mid"], prediction["sd"]["mid"]
        n = prediction["typical_n"]
        cutoffs = {grade: band["mid"] for grade, band in prediction["cutoffs"].items()}

    result = kernel.run(
        "standing",
        cat1=marks.cat1, cat2=marks.cat2, da=marks.da,
        lab=marks.lab,
        lab_share=grading.lab_share(course["theory_credits"], course["lab_credits"]),
        cutoffs=cutoffs,
    )
    return {**result, "s_by_rank": grading.s_goes_by_rank(mean, sd, n)}


@router.post("/standing", response_model=StandingOut)
def get_standing(marks: StandingIn, db=Depends(database.get_db)):
    """Show the total so far and the FAT needed for each grade.

    Send all of mean, sd and n to use your class's stats, or faculty_id to use
    Sigma's middle prediction. **class_type** moves that prediction up for a cracked class
    and down for a chill one. Marks are never stored.
    """
    return calculate_standing(db, marks)
