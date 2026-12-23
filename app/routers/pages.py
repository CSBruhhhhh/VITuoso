"""The web page, and the small pieces of HTML that HTMX swaps into it.

These routes reuse the same functions as the JSON API, so both always agree.
"""

from pathlib import Path

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError

from app import db as database
from app.parts.difficulty import SLOTS
from app.parts.marking import STYLES
from app.routers.courses import require_course, require_faculty
from app.routers.cutoffs import predict_cutoffs
from app.routers.marking import marking_style, save_report
from app.routers.reviews import course_difficulty, save_review
from app.routers.standing import calculate_standing
from app.schemas import MarkingReportIn, ReviewIn, StandingIn

router = APIRouter(include_in_schema=False)  # keeps /docs to the JSON API only
templates = Jinja2Templates(Path(__file__).parent.parent / "templates")

FIELD_NAMES = {
    "cat1": "CAT-1", "cat2": "CAT-2", "da": "DA / quizzes", "lab": "Lab mark",
    "mean": "Class mean", "sd": "Class SD", "n": "Class size",
    "hours_per_week": "Hours per week", "difficulty": "Difficulty",
    "module": "Module", "notes_enough": "Were notes enough",
    "faculty_id": "Faculty", "course": "Course", "style": "Marking style",
}


def blank_to_none(fields):
    """Turn empty form boxes into None.

    Why: a browser sends "" for a box left empty, but our models expect None.
    """
    return {name: (None if value == "" else value) for name, value in fields.items()}


def error_message(error):
    """Turn an error from our checks into one readable sentence."""
    if isinstance(error, HTTPException):
        return error.detail
    first = error.errors()[0]
    if first["type"] == "value_error":  # raised by our own validator in schemas.py
        return str(first["ctx"]["error"])
    name = FIELD_NAMES.get(first["loc"][0], first["loc"][0])
    return f"{name}: {first['msg']}."


def show_error(request, error):
    """Show the error box.

    Why status 200: HTMX ignores responses with an error status by default.
    """
    return templates.TemplateResponse(
        request, "partials/error.html", {"message": error_message(error)}
    )


@router.get("/")
def home(request: Request, db=Depends(database.get_db)):
    """Show the page with all three tabs."""
    return templates.TemplateResponse(
        request, "index.html", {"courses": database.get_courses(db), "slots": SLOTS}
    )


@router.get("/ui/faculty")
def faculty_options(request: Request, course: str = "", db=Depends(database.get_db)):
    """Fill the faculty dropdown. An unknown course simply gives an empty list."""
    return templates.TemplateResponse(
        request,
        "partials/faculty_options.html",
        {"faculty": database.get_course_faculty(db, course)},
    )


@router.get("/ui/cutoffs")
def cutoff_cards(
    request: Request, course: str = "", faculty_id: str = "", db=Depends(database.get_db)
):
    """Show Sigma's prediction as cards."""
    try:
        if not faculty_id.isdecimal():
            raise HTTPException(422, "Choose a faculty first.")
        context = {
            "course": require_course(db, course),
            "faculty": require_faculty(db, int(faculty_id)),
            "prediction": predict_cutoffs(db, course, int(faculty_id)),
            "marking": marking_style(db, int(faculty_id)),
            "styles": STYLES,
        }
    except HTTPException as error:
        return show_error(request, error)
    return templates.TemplateResponse(request, "partials/cutoffs.html", context)


@router.post("/ui/standing")
def standing_table(
    request: Request,
    course: str = Form(""),
    cat1: str = Form(""),
    cat2: str = Form(""),
    da: str = Form(""),
    lab: str = Form(""),
    faculty_id: str = Form(""),
    mean: str = Form(""),
    sd: str = Form(""),
    n: str = Form(""),
    db=Depends(database.get_db),
):
    """Show the total so far and the FAT needed for each grade."""
    fields = blank_to_none({
        "course": course, "cat1": cat1, "cat2": cat2, "da": da, "lab": lab,
        "faculty_id": faculty_id, "mean": mean, "sd": sd, "n": n,
    })
    try:
        result = calculate_standing(db, StandingIn(**fields))
    except (HTTPException, ValidationError) as error:
        return show_error(request, error)
    return templates.TemplateResponse(request, "partials/standing.html", {"result": result})


@router.get("/ui/difficulty")
def difficulty_list(request: Request, slot: str = "", db=Depends(database.get_db)):
    """Show every course's difficulty. An unknown slot counts as "not sure"."""
    chosen = slot if slot in SLOTS else None
    courses = [
        course_difficulty(db, course, chosen) for course in database.get_courses(db)
    ]
    return templates.TemplateResponse(
        request, "partials/difficulty.html", {"courses": courses}
    )


@router.post("/ui/reviews")
def submit_review(
    request: Request,
    course: str = Form(""),
    module: str = Form(""),
    difficulty: str = Form(""),
    notes_enough: str = Form(""),
    hours_per_week: str = Form(""),
    db=Depends(database.get_db),
):
    """Save a review and tell the page to refresh its difficulty list.

    Why a header: HTMX turns HX-Trigger into an event on the page. The list
    listens for "review-added" and reloads itself.
    """
    fields = blank_to_none({
        "course": course, "module": module, "difficulty": difficulty,
        "notes_enough": notes_enough, "hours_per_week": hours_per_week,
    })
    try:
        save_review(db, ReviewIn(**fields))
    except (HTTPException, ValidationError) as error:
        return show_error(request, error)
    return templates.TemplateResponse(
        request, "partials/review_saved.html", {}, headers={"HX-Trigger": "review-added"}
    )


@router.post("/ui/marking")
def submit_marking_report(
    request: Request,
    faculty_id: str = Form(""),
    style: str = Form(""),
    db=Depends(database.get_db),
):
    """Save a marking report and show the updated style."""
    try:
        report = MarkingReportIn(**blank_to_none({"faculty_id": faculty_id, "style": style}))
        save_report(db, report)
    except (HTTPException, ValidationError) as error:
        return show_error(request, error)
    context = {
        "faculty": require_faculty(db, report.faculty_id),
        "marking": marking_style(db, report.faculty_id),
        "styles": STYLES,
        "saved": True,
    }
    return templates.TemplateResponse(request, "partials/marking.html", context)
