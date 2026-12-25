"""The web page, and the small pieces of HTML that HTMX swaps into it.

These routes reuse the same functions as the JSON API, so both always agree.
"""

from collections import Counter
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, ValidationError

from app import db as database
from app.branches import get_branches, usual_semester
from app.kernel.grading import (
    ABSOLUTE_CUTOFFS, GRADES, grade_for, s_goes_by_rank, score_at_rank, shown_total,
)
from app.parts.difficulty import SLOTS
from app.parts.sigma import CLASS_SHIFT
from app.real_classes import get_real_class
from app.routers.courses import require_course, require_faculty, save_class_stats
from app.routers.cutoffs import predict_cutoffs
from app.routers.gpa import calculate_gpa, usual_type
from app.routers.reviews import course_difficulty, save_review
from app.routers.standing import calculate_standing
from app.schemas import ClassStatsIn, GpaCourseIn, GpaIn, ReviewIn, StandingIn
from app.semesters import recent_semesters

router = APIRouter(include_in_schema=False)  # keeps /docs to the JSON API only
templates = Jinja2Templates(Path(__file__).parent.parent / "templates")
templates.env.globals["CLASS_SHIFT"] = CLASS_SHIFT  # every template can list the class types

FIELD_NAMES = {
    "cat1": "CAT-1", "cat2": "CAT-2", "da": "DA / quizzes", "lab": "Lab mark",
    "mean": "Class mean", "sd": "Class SD", "n": "Class size",
    "hours_per_week": "Hours per week", "difficulty": "Difficulty",
    "module": "Module", "notes_enough": "Were notes enough",
    "faculty_id": "Faculty", "course": "Course", "semester": "Semester",
    "class_type": "Class type",
    "credits": "Credits", "low": "Total", "high": "Highest total", "cutoffs": "Cutoffs",
    "prev_cgpa": "Previous CGPA", "prev_credits": "Previous credits", "courses": "Courses",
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
    """Show the page with all four tabs."""
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "courses": database.get_courses(db),
            "branches": get_branches(),
            "slots": SLOTS,
            "all_faculty": database.get_all_faculty(db),
            "semesters": recent_semesters(),
        },
    )


@router.get("/ui/faculty")
def faculty_options(
    request: Request, course: str = "", faculty_id: str = "", db=Depends(database.get_db)
):
    """Fill the faculty dropdown. An unknown course simply gives an empty list.

    faculty_id: the faculty chosen before, who stays chosen if they teach this course too.
    """
    row = database.get_course(db, course)
    return templates.TemplateResponse(
        request,
        "partials/faculty_options.html",
        {
            "faculty": database.get_course_faculty(db, course),
            "fixed_marks": row is not None and row["fixed_marks"],
            "chosen": faculty_id,
        },
    )


COLUMN = 3  # how many marks each column of dots covers, e.g. 75 to 77


def class_dots(prediction):
    """Return one dot for each student of a typical class, stacked in columns.

    Sigma only predicts the average and SD, so this shows what a class with those numbers
    would look like: score_at_rank gives the score of the best student, the second best, and
    so on. "row" is how many dots are already below this one.
    Why + 0.5: it stands for the middle of each student's place, because the last rank
    would be a score of minus infinity.
    """
    mean, sd, n = prediction["mean"]["mid"], prediction["sd"]["mid"], prediction["typical_n"]
    cutoffs = {grade: band["mid"] for grade, band in prediction["cutoffs"].items()}
    dots, heights = [], Counter()
    for place in range(n):
        total = shown_total(score_at_rank(place + 0.5, mean, sd, n))
        column = total // COLUMN
        dots.append({
            "mark": (column + 0.5) * COLUMN,
            "row": heights[column],
            "grade": grade_for(total, cutoffs),
        })
        heights[column] += 1
    return dots


@router.get("/ui/cutoffs")
def cutoff_cards(
    request: Request, course: str = "", faculty_id: str = "", db=Depends(database.get_db)
):
    """Show Sigma's prediction. Two kinds of courses have none, and say why instead."""
    try:
        row = require_course(db, course)
        if row["fixed_marks"]:
            return templates.TemplateResponse(
                request, "partials/fixed_marks.html", {"course": row, "cutoffs": ABSOLUTE_CUTOFFS}
            )
        if not database.get_class_stats(db, course):
            return templates.TemplateResponse(request, "partials/no_classes.html", {"course": row})
        if not faculty_id.isdecimal():
            raise HTTPException(422, "Choose a faculty first.")
        prediction = predict_cutoffs(db, course, int(faculty_id))
        context = {
            "course": row,
            "faculty": require_faculty(db, int(faculty_id)),
            "prediction": prediction,
            "dots": class_dots(prediction),
            "column": COLUMN,
            "s_by_rank": s_goes_by_rank(
                prediction["mean"]["mid"], prediction["sd"]["mid"], prediction["typical_n"]
            ),
            "real_class": get_real_class(course),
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
    class_type: str = Form("normal"),
    mean: str = Form(""),
    sd: str = Form(""),
    n: str = Form(""),
    db=Depends(database.get_db),
):
    """Show the total so far and the FAT needed for each grade."""
    fields = blank_to_none({
        "course": course, "cat1": cat1, "cat2": cat2, "da": da, "lab": lab,
        "faculty_id": faculty_id, "class_type": class_type, "mean": mean, "sd": sd, "n": n,
    })
    try:
        marks = StandingIn(**fields)
        result = calculate_standing(db, marks)
    except (HTTPException, ValidationError) as error:
        return show_error(request, error)
    # The student's own class stats already show what kind of class it is.
    used_type = "normal" if marks.mean is not None else marks.class_type
    return templates.TemplateResponse(
        request, "partials/standing.html", {"result": result, "class_type": used_type}
    )


REAL = "real"  # chosen instead of a faculty: use the cutoffs VIT published for a real class


def shown_cutoffs(db, course, faculty_id, class_type="normal"):
    """Return the cutoffs to write in a course's boxes on the GPA tab, or {} if unknown."""
    if course["fixed_marks"]:
        return ABSOLUTE_CUTOFFS
    if faculty_id == REAL:
        real_class = get_real_class(course["code"])
        return real_class["published"] if real_class else {}
    if not faculty_id:
        return {}
    bands = predict_cutoffs(db, course["code"], int(faculty_id), class_type)["cutoffs"]
    return {grade: band["mid"] for grade, band in bands.items()}


@router.get("/ui/gpa/row")
def gpa_row(request: Request, course: str = "", db=Depends(database.get_db)):
    """Show one course's boxes on the GPA tab.

    Why a real class is only an option: its cutoffs are right for that one class, but an
    ordinary class of the same course can be very different.
    """
    try:
        row = require_course(db, course)
    except HTTPException as error:
        return show_error(request, error)
    faculty = database.get_course_faculty(db, course)
    real_class = get_real_class(course)
    chosen = str(faculty[0]["id"]) if faculty else REAL if real_class else None
    return templates.TemplateResponse(
        request,
        "partials/gpa_row.html",
        {
            "course": row,
            "type": usual_type(row),
            "faculty": faculty,
            "fixed_marks": row["fixed_marks"],
            "real_class": real_class,
            "chosen": chosen,
            "cutoffs": shown_cutoffs(db, row, chosen),
        },
    )


@router.get("/ui/gpa/cutoffs")
def gpa_cutoffs(
    request: Request,
    course: str = "",
    faculty_id: str = "",
    class_type: str = "normal",
    db=Depends(database.get_db),
):
    """Show Sigma's cutoffs again after another faculty or class type is chosen."""
    try:
        row = require_course(db, course)
        if class_type not in CLASS_SHIFT:
            raise HTTPException(422, "Choose chill, normal or cracked.")
        if faculty_id != REAL and not faculty_id.isdecimal():
            raise HTTPException(422, "Choose a faculty first.")
        cutoffs = shown_cutoffs(db, row, faculty_id, class_type)
    except HTTPException as error:
        return show_error(request, error)
    return templates.TemplateResponse(
        request,
        "partials/gpa_cutoffs.html",
        {
            "course": row,
            "type": usual_type(row),
            "cutoffs": cutoffs,
            "chosen": faculty_id,
            "class_type": class_type,
        },
    )


class GpaForm(BaseModel):
    """The GPA form. Each list has one item per course, in the same order."""

    prev_cgpa: str = ""
    prev_credits: str = ""
    course: list[str] = []
    faculty_id: list[str] = []
    class_type: list[str] = []
    type: list[str] = []
    credits: list[str] = []
    low: list[str] = []
    high: list[str] = []
    S: list[str] = []
    A: list[str] = []
    B: list[str] = []
    C: list[str] = []
    D: list[str] = []
    E: list[str] = []


def read_gpa_form(form):
    """Turn the form's lists into one GpaCourseIn per course.

    Why each course is checked on its own: the message can then say which one is wrong.
    """
    if not form.course:
        raise HTTPException(422, "Pin a course at the top of the page first.")
    names = ["faculty_id", "class_type", "type", "credits", "low", "high", *GRADES]
    columns = [getattr(form, name) for name in names]
    if any(len(column) != len(form.course) for column in columns):
        raise HTTPException(422, "Part of the form is missing. Reload the page and try again.")

    courses = []
    for code, *values in zip(form.course, *columns):
        fields = blank_to_none({"course": code, **dict(zip(names, values))})
        typed = {grade: fields.pop(grade) for grade in GRADES}
        fields["cutoffs"] = {grade: mark for grade, mark in typed.items() if mark is not None}
        if fields["faculty_id"] == REAL:
            fields["faculty_id"] = None
            real_class = get_real_class(code) or {"published": {}}
            fields["cutoffs"] = {**real_class["published"], **fields["cutoffs"]}
        try:
            courses.append(GpaCourseIn(**fields))
        except ValidationError as error:
            raise HTTPException(422, f"{code}: {error_message(error)}")
    before = blank_to_none({"prev_cgpa": form.prev_cgpa, "prev_credits": form.prev_credits})
    return GpaIn(courses=courses, **before)


@router.post("/ui/gpa")
def gpa_result(request: Request, form: Annotated[GpaForm, Form()], db=Depends(database.get_db)):
    """Show the likely GPA and how far each course is from its next grade."""
    try:
        result = calculate_gpa(db, read_gpa_form(form))
    except (HTTPException, ValidationError) as error:
        return show_error(request, error)
    return templates.TemplateResponse(request, "partials/gpa.html", {"result": result})


def read_slots(text):
    """Turn "BAMAT101:A1,BACHY105:B2" into {"BAMAT101": "A1", "BACHY105": "B2"}.

    Why each course has its own: a FAT's date depends on the slot of that course.
    Anything that is not a real slot is skipped, which counts as "not sure".
    """
    slots = {}
    for pair in text.split(","):
        code, _, slot = pair.partition(":")
        if slot in SLOTS:
            slots[code] = slot
    return slots


@router.get("/ui/difficulty")
def difficulty_list(
    request: Request, slots: str = "", semester: str = "", db=Depends(database.get_db)
):
    """Show the difficulty of every reviewed course, or only one semester's.

    slots: the FAT slot of each course, as written by slots.js.
    """
    chosen = read_slots(slots)
    courses = [
        {**course_difficulty(db, course, chosen.get(course["code"])), "slot": chosen.get(course["code"])}
        for course in database.get_reviewed_courses(db)
        if semester in ("", str(usual_semester(course["code"])))
    ]
    return templates.TemplateResponse(
        request, "partials/difficulty.html", {"courses": courses}
    )


@router.post("/ui/class-stats")
def submit_class_stats(
    request: Request,
    course: str = Form(""),
    faculty_id: str = Form(""),
    semester: str = Form(""),
    mean: str = Form(""),
    sd: str = Form(""),
    n: str = Form(""),
    db=Depends(database.get_db),
):
    """Save a class's stats, then tell the page so that Sigma predicts again."""
    fields = blank_to_none({
        "course": course, "faculty_id": faculty_id, "semester": semester,
        "mean": mean, "sd": sd, "n": n,
    })
    try:
        stats = ClassStatsIn(**fields)
        save_class_stats(db, stats, request.client.host)
    except (HTTPException, ValidationError) as error:
        return show_error(request, error)
    return templates.TemplateResponse(
        request, "partials/stats_saved.html", {"stats": stats}, headers={"HX-Trigger": "stats-added"}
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
        save_review(db, ReviewIn(**fields), request.client.host)
    except (HTTPException, ValidationError) as error:
        return show_error(request, error)
    return templates.TemplateResponse(
        request, "partials/review_saved.html", {}, headers={"HX-Trigger": "review-added"}
    )
