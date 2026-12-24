"""Tests for every endpoint, using a temporary database with the simulated data."""

import pytest
from fastapi.testclient import TestClient

import seed
from app import db as database
from app.main import app
from app.parts.marking import STYLE_SHIFT

MARKS = {"course": "BACSE105", "cat1": 40, "cat2": 40, "da": 26, "lab": 80}
CLASS_STATS = {"mean": 78, "sd": 7, "n": 60}
REVIEW = {"course": "BAPHY105", "module": 3, "difficulty": 4, "notes_enough": False,
          "hours_per_week": 6}
REPORT = {"course": "BACSE105", "faculty_id": 1, "style": "lenient"}


@pytest.fixture
def db():
    """A fresh seeded database, so no test can touch the real vituoso.db.

    ":memory:" makes SQLite keep it in memory, which is much faster than a file.
    """
    connection = database.connect(":memory:")
    seed.fill(connection)
    yield connection
    connection.close()


@pytest.fixture
def client(db):
    """A pretend browser whose requests use the temporary database."""
    app.dependency_overrides[database.get_db] = lambda: db
    yield TestClient(app)
    app.dependency_overrides.clear()


def first_faculty(client, course="BACSE105"):
    """Return the id of a faculty member who has taught this course."""
    return client.get(f"/api/courses/{course}/faculty").json()[0]["id"]


# --- Courses and class stats ---

def test_list_courses(client):
    """All six courses are listed, and only Discrete Maths has no lab."""
    courses = client.get("/api/courses").json()
    assert len(courses) == 6
    assert [c["code"] for c in courses if not c["has_lab"]] == ["BAMAT205"]


def test_list_faculty(client):
    """A course lists its faculty by label only."""
    faculty = client.get("/api/courses/BACSE105/faculty").json()
    assert 4 <= len(faculty) <= 6
    assert all(person["label"].startswith("Faculty ") for person in faculty)


def test_adding_class_stats_changes_the_prediction(client):
    """A new past class must be saved and used by Sigma."""
    faculty_id = first_faculty(client)
    url = f"/api/cutoffs?course=BACSE105&faculty_id={faculty_id}"
    before = client.get(url).json()["k"]
    new_class = {"course": "BACSE105", "faculty_id": faculty_id,
                 "semester": "Fall 2022", **CLASS_STATS}
    assert client.post("/api/class-stats", json=new_class).status_code == 201
    assert client.get(url).json()["k"] == before + 1
    # The same class cannot be added twice.
    assert client.post("/api/class-stats", json=new_class).status_code == 409


@pytest.mark.parametrize(
    "change", [{"mean": 101}, {"mean": -1}, {"sd": 0}, {"sd": 41}, {"n": 4}]
)
def test_impossible_class_stats_are_rejected(client, change):
    """Each limit in the spec is checked before anything is saved."""
    body = {"course": "BACSE105", "faculty_id": 1, "semester": "Fall 2022", **CLASS_STATS}
    assert client.post("/api/class-stats", json={**body, **change}).status_code == 422


@pytest.mark.parametrize("semester", ["   ", "2025", "Fall", "Summer 2025", "Fall 25"])
def test_unreadable_semesters_are_rejected(client, semester):
    """Sigma has to know how old a class is, so only "Fall 2025" style is allowed."""
    body = {"course": "BACSE105", "faculty_id": 1, "semester": semester, **CLASS_STATS}
    assert client.post("/api/class-stats", json=body).status_code == 422


def test_nan_is_rejected_cleanly(client):
    """NaN ("not a number") must give a 422, not crash the error message."""
    body = '{"course": "BACSE105", "faculty_id": 1, "semester": "Fall 2022", "mean": NaN, "sd": 7, "n": 60}'
    response = client.post(
        "/api/class-stats", content=body, headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 422


# --- Sigma ---

def test_cutoffs(client):
    """Every grade has an ordered range of whole numbers within 0-100."""
    faculty_id = first_faculty(client)
    result = client.get(f"/api/cutoffs?course=BACSE105&faculty_id={faculty_id}").json()
    assert list(result["cutoffs"]) == ["S", "A", "B", "C", "D", "E"]
    for band in result["cutoffs"].values():
        assert 0 <= band["low"] <= band["mid"] <= band["high"] <= 100
    assert result["k"] >= 1


def test_faculty_new_to_the_course_gets_low_confidence(client):
    """A faculty with no history for the course falls back to its average."""
    known = {person["id"] for person in client.get("/api/courses/BACSE105/faculty").json()}
    newcomer = next(i for i in range(1, 9) if i not in known)
    result = client.get(f"/api/cutoffs?course=BACSE105&faculty_id={newcomer}").json()
    assert (result["k"], result["w"], result["confidence"]) == (0, 0, "low")


def test_course_without_past_classes(client, db):
    """With nothing to learn from, say so instead of crashing."""
    with db:
        db.execute("DELETE FROM class_stats WHERE course_code = 'BACSE105'")
    response = client.get("/api/cutoffs?course=BACSE105&faculty_id=1")
    assert response.status_code == 404
    assert "No past classes" in response.json()["detail"]


# --- Where do I stand ---

def test_standing_with_class_stats(client):
    """Theory 50 and lab 80 give 57.5, and the cutoffs come from the stats."""
    result = client.post("/api/standing", json={**MARKS, **CLASS_STATS}).json()
    assert result["current_total"] == 57.5
    assert result["cutoffs"] == {"S": 90, "A": 82, "B": 75, "C": 71, "D": 68, "E": 50}
    assert result["fat_needed"]["S"] is None
    assert result["fat_needed"]["D"] == 40  # 32 would reach D, but fails the FAT


def test_each_course_uses_its_own_credits(client):
    """OOP has 2 theory and 2 lab credits, so theory 50 and lab 80 give 65."""
    body = {**MARKS, **CLASS_STATS, "course": "BACSE104"}
    result = client.post("/api/standing", json=body).json()
    assert result["current_total"] == 65
    assert (result["theory_percent"], result["lab_percent"]) == (50, 50)
    assert "lab 50%" in client.post("/ui/standing", data=body).text


def test_standing_with_a_prediction(client):
    """With only a faculty, the cutoffs are Sigma's middle values."""
    faculty_id = first_faculty(client)
    result = client.post("/api/standing", json={**MARKS, "faculty_id": faculty_id}).json()
    prediction = client.get(f"/api/cutoffs?course=BACSE105&faculty_id={faculty_id}").json()
    middle = {grade: band["mid"] for grade, band in prediction["cutoffs"].items()}
    assert result["cutoffs"] == middle


def test_class_stats_win_over_the_prediction(client):
    """If both are sent, the student's real class stats are used."""
    with_both = client.post("/api/standing", json={**MARKS, **CLASS_STATS, "faculty_id": 1})
    stats_only = client.post("/api/standing", json={**MARKS, **CLASS_STATS})
    assert with_both.json() == stats_only.json()


def test_theory_only_course_needs_no_lab(client):
    """Discrete Maths has no lab, so leaving it out is fine."""
    body = {"course": "BAMAT205", "cat1": 40, "cat2": 40, "da": 26, **CLASS_STATS}
    assert client.post("/api/standing", json=body).json()["current_total"] == 50


@pytest.mark.parametrize(
    "change, message",
    [
        ({"cat1": 51}, "less than or equal to 50"),
        ({"lab": None}, "lab marks are needed"),
        ({"n": None}, "all three class stats"),
        ({"mean": None, "sd": None, "n": None}, "Choose a faculty"),
    ],
)
def test_bad_standing_requests_explain_themselves(client, change, message):
    """Each mistake gives a 422 whose text says what to fix."""
    response = client.post("/api/standing", json={**MARKS, **CLASS_STATS, **change})
    assert response.status_code == 422
    assert message in response.text


# --- Difficulty ---

def test_adding_a_review_is_counted(client):
    """A new review shows up in the course's summary."""
    url = "/api/courses/BAPHY105/difficulty"
    before = client.get(url).json()
    assert client.post("/api/reviews", json=REVIEW).status_code == 201
    after = client.get(url).json()
    assert after["review_count"] == before["review_count"] + 1
    # Only Module 3, the one reviewed, gains a review.
    gained = [a["review_count"] - b["review_count"]
              for a, b in zip(after["modules"], before["modules"])]
    assert gained == [0, 0, 1, 0, 0]
    assert 1 <= after["difficulty"] <= 5


def test_fat_slot_makes_late_modules_harder(client):
    """An early slot raises Module 5, not Module 1. A made-up slot is refused."""
    url = "/api/courses/BACSE105/difficulty"
    early = client.get(url, params={"slot": "A1"}).json()
    late = client.get(url, params={"slot": "G2"}).json()
    assert early["modules"][4]["difficulty"] > late["modules"][4]["difficulty"]
    assert early["modules"][0] == late["modules"][0]
    assert early["difficulty"] > late["difficulty"]
    assert client.get(url, params={"slot": "Z9"}).status_code == 422
    assert client.get("/ui/difficulty?slot=A1").status_code == 200


def test_no_reviews_at_all(client, db):
    """Before the first review, courses show the middle rating of 3."""
    with db:
        db.execute("DELETE FROM reviews")
    result = client.get("/api/courses/BACSE105/difficulty").json()
    assert result["difficulty"] == 3
    assert result["hours_median"] is None


@pytest.mark.parametrize("change", [
    {"difficulty": 6}, {"difficulty": 0}, {"hours_per_week": 41}, {"module": 0}, {"module": 6},
])
def test_impossible_reviews_are_rejected(client, change):
    """Ratings outside 1-5 modules outside 1-5, or more than 40 hours are refused."""
    assert client.post("/api/reviews", json={**REVIEW, **change}).status_code == 422


# --- Marking style ---

def test_reports_only_add_to_a_count(client, db):
    """Two reports of one style become one row with a count of 2 more."""
    before = database.get_marking_counts(db, "BACSE105", 1)["lenient"]
    rows_before = db.execute("SELECT COUNT(*) FROM marking_counts").fetchone()[0]
    for _ in range(2):
        response = client.post("/api/marking-reports", json=REPORT)
        assert response.status_code == 204
        assert response.text == ""
    assert database.get_marking_counts(db, "BACSE105", 1)["lenient"] == before + 2
    assert db.execute("SELECT COUNT(*) FROM marking_counts").fetchone()[0] == rows_before


def test_reports_nudge_the_prediction_for_that_course_only(client):
    """Enough lenient reports raise the predicted mean, but not in other courses."""
    def predicted_mean(course):
        """Return Faculty D's predicted class mean for a course."""
        url = f"/api/cutoffs?course={course}&faculty_id=4"
        return client.get(url).json()["mean"]["mid"]

    before, other_before = predicted_mean("BACSE105"), predicted_mean("BACSE106")
    for _ in range(5):
        client.post("/api/marking-reports", json={**REPORT, "faculty_id": 4})
    assert predicted_mean("BACSE105") > before
    assert predicted_mean("BACSE106") == other_before


def test_every_style_can_be_reported(client):
    """The API's allowed styles must match the ones in marking.py."""
    for style in STYLE_SHIFT:
        report = {**REPORT, "style": style}
        assert client.post("/api/marking-reports", json=report).status_code == 204


@pytest.mark.parametrize(
    "change, status",
    [({"style": "terrible"}, 422), ({"faculty_id": 999}, 404), ({"course": "NOPE"}, 404)],
)
def test_bad_marking_reports_are_rejected(client, change, status):
    """Unknown styles, faculty and courses are refused."""
    response = client.post("/api/marking-reports", json={**REPORT, **change})
    assert response.status_code == status


def test_marking_style_is_never_shown(client):
    """No page mentions it, and the API can only receive reports, not list them."""
    pages = [client.get("/").text]
    for person in client.get("/api/courses/BACSE105/faculty").json():
        url = f"/ui/cutoffs?course=BACSE105&faculty_id={person['id']}"
        pages.append(client.get(url).text)
    assert not any("marking style" in page.lower() for page in pages)
    paths = client.get("/openapi.json").json()["paths"]
    marking_routes = {path: list(paths[path]) for path in paths if "marking" in path}
    assert marking_routes == {"/api/marking-reports": ["post"]}


# --- Unknown courses and faculty ---

def test_unknown_course_is_404_everywhere(client):
    """Every endpoint that takes a course gives the same clear error."""
    responses = [
        client.get("/api/courses/NOPE/faculty"),
        client.get("/api/courses/NOPE/difficulty"),
        client.get("/api/cutoffs?course=NOPE&faculty_id=1"),
        client.post("/api/standing", json={**MARKS, **CLASS_STATS, "course": "NOPE"}),
        client.post("/api/reviews", json={**REVIEW, "course": "NOPE"}),
        client.post("/api/class-stats", json={
            "course": "NOPE", "faculty_id": 1, "semester": "Fall 2022", **CLASS_STATS}),
    ]
    for response in responses:
        assert response.status_code == 404
        assert response.json()["detail"] == "Unknown course: NOPE"


def test_unknown_faculty_is_404(client):
    """A made-up faculty id is an error, not a silent course average."""
    assert client.get("/api/cutoffs?course=BACSE105&faculty_id=999").status_code == 404
    too_big_for_sqlite = 10**30
    url = f"/api/cutoffs?course=BACSE105&faculty_id={too_big_for_sqlite}"
    assert client.get(url).status_code == 404


# --- Web page ---

def test_home_docs_and_styles_load(client):
    """The page, its stylesheet and the API docs are all served."""
    assert "Data Structures and Algorithms" in client.get("/").text
    assert client.get("/static/style.css").status_code == 200
    assert client.get("/docs").status_code == 200


def test_fat_slot_is_labelled_as_an_estimate(client):
    """The slot adjustment is a guess, so the page must say so."""
    assert "Estimate" in client.get("/").text


def test_page_pieces(client):
    """Each piece HTMX asks for contains the right content."""
    faculty_id = first_faculty(client)
    assert "<option" in client.get("/ui/faculty?course=BACSE105").text
    cards = client.get(f"/ui/cutoffs?course=BACSE105&faculty_id={faculty_id}").text
    assert "High confidence" in cards or "Medium confidence" in cards or "Low confidence" in cards
    assert "Operating Systems" in client.get("/ui/difficulty").text


def test_standing_form_accepts_empty_boxes(client):
    """Browsers send "" for empty boxes, which must count as not filled in."""
    form = {**MARKS, "faculty_id": first_faculty(client), "mean": "", "sd": "", "n": ""}
    assert "57.5" in client.post("/ui/standing", data=form).text


@pytest.mark.parametrize(
    "form, message",
    [
        ({**MARKS, "cat1": "abc", **CLASS_STATS}, "CAT-1:"),
        ({**MARKS, "cat1": "", **CLASS_STATS}, "CAT-1:"),
        ({**MARKS, "mean": "78"}, "all three class stats"),
        ({**MARKS, "lab": "", **CLASS_STATS}, "lab marks are needed"),
    ],
)
def test_form_mistakes_show_an_error_box(client, form, message):
    """Mistakes come back as a readable box with status 200, so HTMX shows it."""
    response = client.post("/ui/standing", data=form)
    assert response.status_code == 200
    assert "error-box" in response.text
    assert message in response.text


def test_failed_lab_is_explained(client):
    """A lab mark below 50 shows a warning above the table."""
    page = client.post("/ui/standing", data={**MARKS, "lab": "45", **CLASS_STATS}).text
    assert "Lab below 50" in page
    assert "Lab below 50" not in client.post("/ui/standing", data={**MARKS, **CLASS_STATS}).text


def test_review_form(client):
    """A good review triggers a refresh; a bad one shows an error instead."""
    good = {"course": "BAPHY105", "module": "3", "difficulty": "4",
            "notes_enough": "false", "hours_per_week": "6"}
    response = client.post("/ui/reviews", data=good)
    assert response.headers["HX-Trigger"] == "review-added"
    response = client.post("/ui/reviews", data={**good, "hours_per_week": "99"})
    assert "Hours per week:" in response.text
    assert "HX-Trigger" not in response.headers


# --- Seed data ---

def test_seed_is_reproducible(db):
    """Seeding twice gives identical classes, so the demo never changes."""
    first = [tuple(row) for row in database.get_class_stats(db, "BACSE105")]
    seed.fill(db)
    assert [tuple(row) for row in database.get_class_stats(db, "BACSE105")] == first
