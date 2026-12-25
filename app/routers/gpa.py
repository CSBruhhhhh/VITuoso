"""GPA: turns a list of courses into a likely semester GPA and CGPA."""

from fastapi import APIRouter, Depends, HTTPException

from app import db as database
from app.kernel import grading
from app.routers import kernel
from app.routers.courses import require_course
from app.routers.cutoffs import predict_cutoffs
from app.schemas import GpaIn, GpaOut

router = APIRouter(prefix="/api", tags=["GPA"])

USUAL_THEORY_SHARE = 0.75  # most embedded courses have 3 theory credits and 1 lab credit


def usual_type(course):
    """Return "theory", "embedded" or "fixed" (labs, projects and soft skills)."""
    if course["fixed_marks"]:
        return "fixed"
    return "embedded" if course["has_lab"] else "theory"


def theory_share(course, course_type):
    """Return how much of the total is theory, from 0 to 1.

    Why not always 0.75 for embedded: VIT combines theory and lab by their credits, and a
    few courses, like OOP, have 2 of each.
    """
    if course_type == "embedded":
        if usual_type(course) == "embedded":
            return 1 - grading.lab_share(course["theory_credits"], course["lab_credits"])
        return USUAL_THEORY_SHARE
    return 1 if course_type == "theory" else 0


def exactly(cutoffs):
    """Turn known cutoffs into the same shape as Sigma's ranges, with no doubt in them."""
    return {grade: {"low": mark, "mid": mark, "high": mark} for grade, mark in cutoffs.items()}


def find_cutoffs(db, course, faculty_id, class_type, typed):
    """Return the cutoff range of every grade for one course.

    class_type: "chill", "normal" or "cracked", which moves Sigma's prediction.
    typed: cutoffs the student knows. They replace Sigma's prediction for those grades.
    """
    if course["fixed_marks"]:
        bands = exactly(grading.ABSOLUTE_CUTOFFS)
    elif faculty_id is not None:
        bands = predict_cutoffs(db, course["code"], faculty_id, class_type)["cutoffs"]
    else:
        bands = {}
    bands = {**bands, **exactly(typed)}

    if set(bands) != set(grading.GRADES):
        raise HTTPException(422, f"{course['code']}: choose a faculty, or type all six cutoffs.")
    middles = [bands[grade]["mid"] for grade in grading.GRADES]
    if middles != sorted(middles, reverse=True):
        raise HTTPException(422, f"{course['code']}: the cutoffs should go down from S to E.")
    return bands


def calculate_gpa(db, request):
    """Look up what each course needs, then run the GPA part. Nothing is saved.

    Courses without a total are left out of the GPA and listed in "left_out".
    """
    courses, names, left_out = [], [], []
    for item in request.courses:
        course = require_course(db, item.course)
        if item.low is None:
            left_out.append(course["name"])
            continue
        names.append({"code": course["code"], "name": course["name"]})
        courses.append({
            "credits": item.credits or course["theory_credits"] + course["lab_credits"],
            "low": item.low,
            "high": item.low if item.high is None else item.high,
            "cutoffs": find_cutoffs(
                db, course, item.faculty_id, item.class_type, item.cutoffs
            ),
            "theory_share": theory_share(course, item.type or usual_type(course)),
        })
    if not courses:
        raise HTTPException(422, "Type a total for at least one course.")

    result = kernel.run(
        "gpa", courses=courses, prev_cgpa=request.prev_cgpa, prev_credits=request.prev_credits or 0
    )
    lever = result["lever"]
    return {
        **result,
        "lever": lever and {**names[lever["index"]], "gain": lever["gain"]},
        "courses": [{**name, **line} for name, line in zip(names, result["courses"])],
        "left_out": left_out,
    }


@router.post("/gpa", response_model=GpaOut)
def get_gpa(request: GpaIn, db=Depends(database.get_db)):
    """Show the likely GPA, the chance of a 9 or an 8.5, and the gap to each next grade.

    For each course, send **low** if you know the total, or **low** and **high** if you only
    know a range. The cutoffs come from Sigma's prediction for **faculty_id** and
    **class_type**, and any you send in **cutoffs** are used instead. The semester is played out 10,000 times. Nothing
    you send is stored.
    """
    return calculate_gpa(db, request)
