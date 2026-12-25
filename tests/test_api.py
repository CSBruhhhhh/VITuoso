"""Tests for every endpoint, using a temporary database with the simulated data."""

import re
from xml.etree import ElementTree

import pytest
from fastapi.testclient import TestClient

import seed
from app import db as database
from app import spam
from app.branches import get_branches
from app.main import app
from app.parts.marking import STYLE_SHIFT
from app.routers.pages import class_dots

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
    spam.recent.clear()  # reviews from other tests must not count towards the limit
    yield TestClient(app)
    app.dependency_overrides.clear()


def first_faculty(client, course="BACSE105"):
    """Return the id of a faculty member who has taught this course."""
    return client.get(f"/api/courses/{course}/faculty").json()[0]["id"]


# --- Courses and class stats ---

def test_list_courses(client):
    """Every course is listed once, with believable credits."""
    courses = client.get("/api/courses").json()
    assert len(courses) == len({course["code"] for course in courses}) > 300
    assert "BAMAT205" in [c["code"] for c in courses if not c["has_lab"]]
    for course in courses:
        assert 1 <= course["theory_credits"] + course["lab_credits"] <= 6  # 6 = the capstone project
        assert course["name"].strip() == course["name"] != ""


def test_a_course_without_classes_says_so(client):
    """Most courses have no data. Adding the first class makes Sigma start predicting."""
    url = "/ui/cutoffs?course=BACSE302&faculty_id="
    assert "no past classes yet" in client.get(url).text
    assert "No past classes yet" in client.get("/ui/faculty?course=BACSE302").text
    assert "BACSE302" not in client.get("/ui/difficulty").text

    # Where do I stand already works, with the student's own class stats.
    marks = {**MARKS, "course": "BACSE302", **CLASS_STATS}
    assert client.post("/api/standing", json=marks).status_code == 200

    new_class = {"course": "BACSE302", "faculty_id": 1, "semester": "Fall 2025", **CLASS_STATS}
    assert client.post("/api/class-stats", json=new_class).status_code == 201
    assert "Low confidence" in client.get(url + "1").text


def test_chosen_faculty_stays_chosen(client):
    """Changing course keeps the faculty if they teach the new course too."""
    options = client.get("/ui/faculty?course=BAMAT101&faculty_id=3").text
    assert '<option value="3" selected>' in options


def test_list_faculty(client):
    """A course lists its faculty by label only."""
    faculty = client.get("/api/courses/BACSE105/faculty").json()
    assert 4 <= len(faculty) <= 6
    assert all(person["label"].startswith("Faculty ") for person in faculty)


def test_stats_form(client):
    """The page's form saves a class, refuses an exact repeat and explains mistakes."""
    form = {"course": "BACSE105", "faculty_id": first_faculty(client), "semester": "Fall 2022",
            "mean": "78", "sd": "7", "n": "60"}
    saved = client.post("/ui/class-stats", data=form)
    assert saved.headers["HX-Trigger"] == "stats-added"
    assert "Fall 2022 was added to BACSE105" in saved.text
    assert "already sent" in client.post("/ui/class-stats", data=form).text
    assert "Class SD:" in client.post("/ui/class-stats", data={**form, "sd": "99"}).text
    future = client.post("/ui/class-stats", data={**form, "semester": "Fall 2099"}).text
    assert "Fall 2099 has not started yet." in future


def test_class_stats_have_their_own_limit(client):
    """Five classes an hour, and reviews do not use them up."""
    assert client.post("/api/reviews", json=REVIEW).status_code == 201
    body = {"course": "BACSE105", "faculty_id": first_faculty(client), **CLASS_STATS}
    codes = [
        client.post("/api/class-stats", json={**body, "semester": f"Fall {year}"}).status_code
        for year in range(2015, 2021)
    ]
    assert codes == [201] * 5 + [429]


def test_real_classes_are_shown_but_not_learned_from(client, db):
    """The four real classes are labelled, and none of them is in Sigma's data."""
    real = client.get("/api/real-classes").json()
    assert len(real) == 4
    for item in real:
        faculty_id = first_faculty(client, item["course"])
        page = client.get(f"/ui/cutoffs?course={item['course']}&faculty_id={faculty_id}").text
        assert "Rule check on a past class" in page and str(item["mean"]) in page
        rows = database.get_class_stats(db, item["course"])
        assert item["mean"] not in [row["mean"] for row in rows]
    other = client.get(f"/ui/cutoffs?course=BACSE105&faculty_id={first_faculty(client)}").text
    assert "Rule check on a past class" not in other


def test_courses_can_be_filtered_by_semester(client):
    """The API and the page agree on which courses are in each semester."""
    second = {course["code"] for course in client.get("/api/courses?semester=2").json()}
    assert "BACSE105" in second and "BAMAT101" not in second
    page = client.get("/ui/difficulty?semester=2").text
    assert "BACSE105" in page and "BAMAT101" not in page
    assert client.get("/api/courses?semester=9").status_code == 422
    # A second-year course is in neither.
    first = {course["code"] for course in client.get("/api/courses?semester=1").json()}
    assert "BACSE201" not in first | second


def test_page_explains_when_s_goes_by_rank(client):
    """With an average of 86 and SD 10 the S line is 101, so S goes to the top 3."""
    hard = client.post("/ui/standing", data={**MARKS, "mean": 86, "sd": 10, "n": 60}).text
    assert "Why S is" in hard and "top 3 students" in hard
    usual = client.post("/ui/standing", data={**MARKS, "mean": 78, "sd": 7, "n": 60}).text
    assert "Why S is" not in usual


def test_every_branch_has_courses_we_have(client):
    """A typo in semester_courses.csv would pin a course that does not exist."""
    known = {course["code"] for course in client.get("/api/courses").json()}
    page = client.get("/").text
    for branch in get_branches():
        assert branch["name"] in page
        for codes in branch["semesters"].values():
            assert set(codes) <= known


def test_semesters_are_believable(client):
    """No course is in two semesters, and no semester is over VIT's limit of 27 credits."""
    credits = {
        course["code"]: course["theory_credits"] + course["lab_credits"]
        for course in client.get("/api/courses").json()
    }
    assert len(get_branches()) == 19
    for branch in get_branches():
        assert {1, 2} <= set(branch["semesters"]) <= set(range(1, 9))
        codes = [code for semester in branch["semesters"].values() for code in semester]
        assert len(codes) == len(set(codes)), branch["name"]
        for semester in branch["semesters"].values():
            assert sum(credits[code] for code in semester) <= 27, branch["name"]


def test_data_science_branch():
    """CSE (Data Science) starts with the five courses it really has."""
    branch = next(b for b in get_branches() if b["name"] == "SCOPE: CSE (Data Science)")
    assert set(branch["semesters"][1]) == {"BAMAT101", "BACHY105", "BAENG101", "BAEEE101", "BACSE101"}
    assert not branch["partial"]


@pytest.mark.parametrize("code", ["BACSE101", "BACSE291", "BACSE399", "BACSE491", "BASTS101"])
def test_labs_projects_and_soft_skills_have_fixed_marks(client, code):
    """Regulations 9.5: these never depend on the class, even with some theory credits."""
    assert "Fixed marks, so there is nothing to predict" in client.get(f"/ui/cutoffs?course={code}").text
    row = client.get(f"/ui/gpa/row?course={code}").text
    assert re.findall(r'placeholder="(\d+)"', row) == ["90", "80", "70", "60", "55", "50"]


def test_only_those_have_fixed_marks(client, db):
    """The rule in db.py must not catch a normal course by accident."""
    fixed = [row for row in database.get_courses(db) if row["fixed_marks"]]
    names = {row["name"] for row in fixed if row["theory_credits"] > 0}
    assert names == {
        "Technical Answers for Real World Problems",
        "Qualitative and Quantitative Skills Practice I",
        "Qualitative and Quantitative Skills Practice II",
    }


def test_fixed_marks_courses_use_fixed_marks(client, db):
    """Python has no CATs or modules, so only its fixed marks are shown."""
    page = client.get("/ui/cutoffs?course=BACSE101&faculty_id=").text
    assert "fixed marks" in page
    assert "Same for every faculty" in client.get("/ui/faculty?course=BACSE101").text
    assert "Problem Solving Using Python" not in client.get("/ui/difficulty").text

    refused = [
        client.get("/api/cutoffs?course=BACSE101&faculty_id=1"),
        client.get("/api/courses/BACSE101/difficulty"),
        client.post("/api/standing", json={**MARKS, **CLASS_STATS, "course": "BACSE101"}),
        client.post("/api/reviews", json={**REVIEW, "course": "BACSE101"}),
    ]
    for response in refused:
        assert response.status_code == 422
        assert "S 90, A 80, B 70, C 60, D 55, E 50" in response.text


def test_adding_class_stats_changes_the_prediction(client):
    """A new past class must be saved and used by Sigma."""
    faculty_id = first_faculty(client)
    url = f"/api/cutoffs?course=BACSE105&faculty_id={faculty_id}"
    before = client.get(url).json()["k"]
    new_class = {"course": "BACSE105", "faculty_id": faculty_id,
                 "semester": "Fall 2022", **CLASS_STATS}
    assert client.post("/api/class-stats", json=new_class).status_code == 201
    assert client.get(url).json()["k"] == before + 1
    # Each class can only be added once, even with other numbers.
    assert client.post("/api/class-stats", json={**new_class, "mean": 60}).status_code == 409


@pytest.mark.parametrize(
    "change", [{"mean": 101}, {"mean": 29}, {"sd": 0}, {"sd": 26}, {"n": 4}, {"n": 201}]
)
def test_impossible_class_stats_are_rejected(client, change):
    """Each limit in the spec is checked before anything is saved."""
    body = {"course": "BACSE105", "faculty_id": 1, "semester": "Fall 2022", **CLASS_STATS}
    assert client.post("/api/class-stats", json={**body, **change}).status_code == 422


@pytest.mark.parametrize("semester", ["   ", "2025", "Fall", "Summer 2025", "Fall 25", "Fall 2099"])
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


# --- GPA ---

CHEMISTRY_CUTOFFS = {"S": 97, "A": 93, "B": 87, "C": 84, "D": 81, "E": 50}


def gpa_of(client, *courses, **before):
    """Send these courses to the GPA endpoint and return its answer."""
    response = client.post("/api/gpa", json={"courses": list(courses), **before})
    assert response.status_code == 200, response.text
    return response.json()


def test_gpa_with_known_cutoffs(client):
    """An embedded Chemistry course at 95.70 is 2 FAT marks from an S at 97."""
    chemistry = {"course": "BACHY105", "low": 95.7, "cutoffs": CHEMISTRY_CUTOFFS}
    result = gpa_of(client, chemistry, prev_cgpa=8, prev_credits=4)
    assert result["median_gpa"] == 9
    assert result["cgpa"] == 8.5
    assert result["courses"][0]["next"] == {"grade": "S", "marks": 1, "fat_marks": 2}


def test_gpa_uses_sigmas_cutoffs(client):
    """The middle of Sigma's range decides the grade, and its width makes the GPA uncertain."""
    cutoffs = client.get("/api/cutoffs?course=BAMAT101&faculty_id=3").json()["cutoffs"]
    course = {"course": "BAMAT101", "faculty_id": 3, "low": cutoffs["A"]["mid"]}
    result = gpa_of(client, course)
    assert result["courses"][0]["grade"] == "A"
    assert 0 < result["chance_9"] < 1

    known = gpa_of(client, {**course, "cutoffs": {"A": cutoffs["A"]["mid"]}})
    assert known["chance_9"] == 1  # a typed cutoff has no doubt in it


def test_gpa_uses_each_courses_own_credits(client):
    """One FAT mark is 0.3 of the total with 3 + 1 credits, but 0.2 in OOP with 2 + 2."""
    three_one, two_two = gpa_of(
        client,
        {"course": "BACHY105", "low": 90, "cutoffs": CHEMISTRY_CUTOFFS},
        {"course": "BACSE104", "low": 90, "cutoffs": CHEMISTRY_CUTOFFS},
    )["courses"]
    assert three_one["next"]["fat_marks"] == 7   # more than 2 marks: 7 x 0.3 = 2.1
    assert two_two["next"]["fat_marks"] == 11    # more than 2 marks: 11 x 0.2 = 2.2


def test_fat_gap_depends_on_the_credits(client):
    """Both courses have a lab, but OOP has 2 + 2 credits and calculus has 3 + 1."""
    cutoffs = {"S": 92, "A": 81, "B": 73, "C": 69, "D": 65, "E": 50}
    courses = [{"course": code, "low": 79, "cutoffs": cutoffs} for code in ("BACSE104", "BAMAT101")]
    oop, calculus = client.post("/api/gpa", json={"courses": courses}).json()["courses"]
    assert oop["next"] == {"grade": "A", "marks": 2, "fat_marks": 6}
    assert calculus["next"] == {"grade": "A", "marks": 2, "fat_marks": 4}
    assert (oop["fat_mark_worth"], calculus["fat_mark_worth"]) == (0.2, 0.3)


def test_gpa_of_a_fixed_marks_course(client):
    """Its cutoffs are fixed, and it has no FAT."""
    course = gpa_of(client, {"course": "BACSE101", "low": 88})["courses"][0]
    assert (course["grade"], course["next"]) == ("A", {"grade": "S", "marks": 2, "fat_marks": None})


def test_gpa_leaves_out_courses_without_a_total(client):
    """They are named, so nobody thinks they were counted."""
    result = gpa_of(client, {"course": "BACSE101", "low": 95}, {"course": "BAENG101"})
    assert result["left_out"] == ["Technical English Communication"]
    assert (result["median_gpa"], result["credits"]) == (10, 2)


@pytest.mark.parametrize("change, message", [
    ({"low": None}, "Type a total"),
    ({"high": 60}, "should not be below"),
    ({"faculty_id": None}, "choose a faculty, or type all six"),
    ({"cutoffs": {"A": 120}}, "go down from S to E"),
    ({"low": 101}, "less than or equal to 100"),
    ({"course": "NOPE101"}, "Unknown course"),
])
def test_bad_gpa_requests_explain_themselves(client, change, message):
    """Each mistake gets its own clear message."""
    course = {"course": "BAMAT101", "faculty_id": 3, "low": 80, **change}
    response = client.post("/api/gpa", json={"courses": [course]})
    assert response.status_code in (404, 422)
    assert message in response.text


def test_half_an_old_cgpa_is_rejected(client):
    """A CGPA without its credits cannot be combined with anything."""
    response = client.post("/api/gpa", json={"prev_cgpa": 8, "courses": [{"course": "BACSE101", "low": 90}]})
    assert response.status_code == 422
    assert "or neither" in response.text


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


def test_the_same_review_cannot_be_repeated(client):
    """An exact copy is refused, but a review of another module is fine."""
    assert client.post("/api/reviews", json=REVIEW).status_code == 201
    repeat = client.post("/api/reviews", json=REVIEW)
    assert repeat.status_code == 429
    assert "already sent" in repeat.text
    assert client.post("/api/reviews", json={**REVIEW, "module": 4}).status_code == 201


def test_only_five_reviews_an_hour(client, db):
    """The page and the API share one limit, and a refused review is not saved."""
    for module in range(1, 6):
        assert client.post("/api/reviews", json={**REVIEW, "module": module}).status_code == 201
    saved = len(database.get_reviews(db, REVIEW["course"]))
    sixth = {**REVIEW, "difficulty": 1}
    assert client.post("/api/reviews", json=sixth).status_code == 429
    page = client.post("/ui/reviews", data=sixth)
    assert "limit of 5 an hour" in page.text
    assert "HX-Trigger" not in page.headers
    assert len(database.get_reviews(db, REVIEW["course"])) == saved


def test_refused_reviews_do_not_use_up_the_limit(client):
    """A mistake, like an unknown course, must not count as one of the five."""
    for _ in range(6):
        client.post("/api/reviews", json={**REVIEW, "course": "NOPE"})
    assert client.post("/api/reviews", json=REVIEW).status_code == 201


def test_fat_slot_makes_late_modules_harder(client):
    """An early slot raises Module 5, not Module 1. A made-up slot is refused."""
    url = "/api/courses/BACSE105/difficulty"
    early = client.get(url, params={"slot": "A1"}).json()
    late = client.get(url, params={"slot": "G2"}).json()
    assert early["modules"][4]["difficulty"] > late["modules"][4]["difficulty"]
    assert early["modules"][0] == late["modules"][0]
    assert early["difficulty"] > late["difficulty"]
    assert client.get(url, params={"slot": "Z9"}).status_code == 422


def test_every_course_has_its_own_fat_slot(client):
    """An A1 slot for one course must not make the others harder."""
    def note(page, code, module=5):
        return page.split(f'id="note-{code}-{module}"')[1].split(">")[0]

    before = client.get("/ui/difficulty").text
    after = client.get("/ui/difficulty?slots=BACSE105:A1,BAMAT101:G2").text
    assert note(after, "BACSE105") != note(before, "BACSE105")
    assert note(after, "BAMAT101") == note(before, "BAMAT101")  # G2 adds nothing
    assert note(after, "BACSE106") == note(before, "BACSE106")
    assert "FAT slot: <strong>A1</strong>" in after
    # Nonsense is ignored instead of breaking the page.
    assert client.get("/ui/difficulty?slots=,x:Z9,BACSE105,:A1").text == before


def test_no_reviews_at_all(client, db):
    """Before the first review, courses show the middle rating of 3."""
    with db:
        db.execute("DELETE FROM reviews")
    result = client.get("/api/courses/BACSE105/difficulty").json()
    assert result["difficulty"] == 3
    assert result["hours_median"] is None


@pytest.mark.parametrize("change", [
    {"difficulty": 6}, {"difficulty": 0}, {"hours_per_week": 25.5}, {"module": 0}, {"module": 6},
])
def test_impossible_reviews_are_rejected(client, change):
    """Ratings outside 1-5 modules outside 1-5, or more than 25 hours are refused."""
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


def test_first_visit_opens_with_the_startup_screen(client):
    """The page decides before it is drawn, and the question can always be skipped."""
    page = client.get("/").text
    assert page.index('className = "starting"') < page.index("<body>")
    assert 'class="welcome"' in page and "Skip for now" in page
    styles = client.get("/static/style.css").text
    assert ".starting .panels" in styles and "view-transition-name: logo" in styles


def test_every_icon_exists(client):
    """The icon file is valid, and has every icon that the pages ask for."""
    file = ElementTree.fromstring(client.get("/static/icons.svg").text)
    icons = {symbol.get("id") for symbol in file.iter("{http://www.w3.org/2000/svg}symbol")}
    pages = client.get("/").text + client.get("/ui/difficulty").text
    used = set(re.findall(r"icons\.svg[^#\"]*#([a-z-]+)", pages))
    assert len(used) > 5
    assert used <= icons


def test_scripts_do_not_reuse_names(client):
    """All scripts share one space for names, so using a name twice stops the second file."""
    names = []
    for file in set(re.findall(r'src="(/static/[a-z]+\.js)', client.get("/").text)):
        code = client.get(file).text
        names += re.findall(r"^(?:const|let|function|async function) (\w+)", code, re.MULTILINE)
    assert len(names) > 50
    assert [name for name in set(names) if names.count(name) > 1] == []


def test_page_pieces(client):
    """Each piece HTMX asks for contains the right content."""
    faculty_id = first_faculty(client)
    assert "<option" in client.get("/ui/faculty?course=BACSE105").text
    cards = client.get(f"/ui/cutoffs?course=BACSE105&faculty_id={faculty_id}").text
    assert "High confidence" in cards or "Medium confidence" in cards or "Low confidence" in cards
    assert "Operating Systems" in client.get("/ui/difficulty").text


def test_sigma_shows_the_pass_and_fail_marks(client):
    """E has its own cutoff, and F is described as everything below it."""
    page = client.get(f"/ui/cutoffs?course=BACSE105&faculty_id={first_faculty(client)}").text
    assert "--mark-e: 50" in page
    assert "&lt;50" in page
    assert "below the E cutoff" in page
    assert "--from: 40" in page


def test_one_dot_for_every_student(client):
    """The dots are a whole class with the predicted average, and none hides another."""
    prediction = client.get("/api/cutoffs?course=BACSE105&faculty_id=1").json()
    dots = class_dots(prediction)
    assert len(dots) == prediction["typical_n"]
    average = sum(dot["mark"] for dot in dots) / len(dots)
    assert average == pytest.approx(prediction["mean"]["mid"], abs=1.5)
    assert len({(dot["mark"], dot["row"]) for dot in dots}) == len(dots)
    page = client.get("/ui/cutoffs?course=BACSE105&faculty_id=1").text
    assert page.count('<span class="dot-') == len(dots)


def test_a_very_hard_course_still_has_room_for_f(client, db):
    """If E is far below 50, the chart starts at 0 so that F can still be seen."""
    with db:
        db.execute("UPDATE class_stats SET mean = 52, sd = 12 WHERE course_code = 'BACSE105'")
    page = client.get(f"/ui/cutoffs?course=BACSE105&faculty_id={first_faculty(client)}").text
    assert "--from: 0" in page
    assert "average − 2 SD" in page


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


def gpa_form(**changes):
    """The GPA form for two courses, as a browser sends it: one list per box."""
    form = {name: ["", ""] for name in ["faculty_id", "high", *CHEMISTRY_CUTOFFS]}
    form.update(course=["BACHY105", "BACSE101"], type=["embedded", "fixed"], credits=["4", "2"],
                class_type=["normal", "normal"],
                low=["95.7", "91"], prev_cgpa="", prev_credits="")
    for grade, mark in CHEMISTRY_CUTOFFS.items():
        form[grade] = [str(mark), ""]
    return {**form, **changes}


def test_gpa_page_shows_the_gap_in_neutral_words(client):
    """It says how far the next grade is, and never tells anyone to apply for re-evaluation."""
    page = " ".join(client.post("/ui/gpa", data=gpa_form()).text.split())
    assert "9.33" in page  # (4 x 9 + 2 x 10) / 6
    assert "<strong>2 FAT marks</strong> from the next grade (S)" in page
    assert "This is the top grade" in page
    assert page.count("1 FAT mark adds 0.3 to this total.") == 1  # not for the lab course
    for word in ("reval", "re-eval", "apply"):
        assert word not in page.lower()


def test_gpa_row_fills_in_sigmas_cutoffs(client):
    """The grey numbers in the boxes are the middle of Sigma's prediction."""
    cutoffs = client.get("/api/cutoffs?course=BAMAT101&faculty_id=3").json()["cutoffs"]
    boxes = client.get("/ui/gpa/cutoffs?course=BAMAT101&faculty_id=3").text
    assert re.findall(r'placeholder="(\d+)"', boxes) == [str(band["mid"]) for band in cutoffs.values()]
    assert 'value="4"' in client.get("/ui/gpa/row?course=BAMAT101").text  # its credits


def test_gpa_offers_a_real_class_if_there_is_one(client):
    """Applied Chemistry has one. It is the last choice, so the row starts with a faculty."""
    row = client.get("/ui/gpa/row?course=BACHY105").text
    assert row.index("Faculty A") < row.index("Real class")
    assert "Real class" not in client.get("/ui/gpa/row?course=BACSE105").text
    boxes = client.get("/ui/gpa/cutoffs?course=BACHY105&faculty_id=real").text
    assert re.findall(r'placeholder="(\d+)"', boxes) == [str(mark) for mark in CHEMISTRY_CUTOFFS.values()]


def test_gpa_with_a_real_class(client):
    """The published cutoffs are used as they are, and a typed one still comes first."""
    empty = {grade: ["", ""] for grade in CHEMISTRY_CUTOFFS}
    form = gpa_form(faculty_id=["real", ""], low=["96.5", "91"], **empty)
    assert ">10.00<" in client.post("/ui/gpa", data=form).text  # 97 is exactly the S cutoff
    form["S"] = ["98", ""]
    assert ">9.33<" in client.post("/ui/gpa", data=form).text


def test_class_type_moves_the_cutoffs(client):
    """A cracked class needs more marks and a chill one fewer, and the page says so."""
    def a_cutoff(class_type):
        """Return the A cutoff in the boxes, and the page around them."""
        url = f"/ui/gpa/cutoffs?course=BACHY105&faculty_id=3&class_type={class_type}"
        page = client.get(url).text
        return int(re.findall(r'placeholder="(\d+)"', page)[1]), page

    chill, normal, cracked = a_cutoff("chill"), a_cutoff("normal"), a_cutoff("cracked")
    assert (chill[0] - normal[0], cracked[0] - normal[0]) == (-5, 8)
    assert "8 marks higher" in cracked[1] and "5 marks lower" in chill[1]
    assert "Estimate" not in normal[1]
    unknown = client.get("/ui/gpa/cutoffs?course=BACHY105&faculty_id=3&class_type=x").text
    assert "error-box" in unknown


def test_class_type_changes_the_gpa(client):
    """The same total is worth less in a cracked class. A real class ignores the type."""
    def gpa(faculty_id, class_type):
        """Return the GPA of one course with a total of 82."""
        course = {"course": "BACHY105", "low": 82, "faculty_id": faculty_id, "class_type": class_type}
        return client.post("/api/gpa", json={"courses": [course]}).json()["median_gpa"]

    assert gpa(3, "chill") >= gpa(3, "normal") > gpa(3, "cracked")
    empty = {grade: ["", ""] for grade in CHEMISTRY_CUTOFFS}
    pages = [
        client.post("/ui/gpa", data=gpa_form(faculty_id=["real", ""], class_type=[kind, "normal"], **empty)).text
        for kind in ("chill", "cracked")
    ]
    assert pages[0] == pages[1]


def test_class_type_and_the_fat_mark(client):
    """A cracked class needs a better FAT, unless the student typed their class's own stats."""
    def standing(**extra):
        """Return the API's answer for one set of marks."""
        return client.post("/api/standing", json={**MARKS, **extra}).json()

    normal = standing(faculty_id=3)
    cracked = standing(faculty_id=3, class_type="cracked")
    assert cracked["cutoffs"]["B"] == normal["cutoffs"]["B"] + 8
    assert standing(**CLASS_STATS, class_type="cracked") == standing(**CLASS_STATS)
    page = client.post("/ui/standing", data={**MARKS, "faculty_id": 3, "class_type": "cracked"}).text
    assert "Cracked class" in page
    page = client.post("/ui/standing", data={**MARKS, **CLASS_STATS, "class_type": "cracked"}).text
    assert "Cracked class" not in page
    assert client.post("/api/standing", json={**MARKS, "faculty_id": 3, "class_type": "x"}).status_code == 422


def test_gpa_row_without_past_classes(client):
    """The boxes are empty, and the page says to type the cutoffs."""
    page = client.get("/ui/gpa/row?course=BAARB101").text
    assert "Nobody has added a past class yet" in page
    assert 'placeholder=""' in page


@pytest.mark.parametrize("changes, message", [
    ({"low": ["95.7", "abc"]}, "BACSE101: Total:"),
    ({"high": ["90", ""]}, "BACHY105: The highest total should not be below"),
    ({"low": ["", ""]}, "Type a total for at least one course"),
    ({"credits": ["4"]}, "Part of the form is missing"),
    ({"course": []}, "Pin a course"),
    ({"prev_cgpa": "8.5"}, "or neither"),
    ({"prev_cgpa": "85", "prev_credits": "20"}, "Previous CGPA:"),
])
def test_gpa_page_names_the_mistake(client, changes, message):
    """The message says which course and which box to fix."""
    page = client.post("/ui/gpa", data=gpa_form(**changes))
    assert page.status_code == 200
    assert "error-box" in page.text and message in page.text


# --- Seed data ---

def test_seed_is_reproducible(db):
    """Seeding twice gives identical classes, so the demo never changes."""
    first = [tuple(row) for row in database.get_class_stats(db, "BACSE105")]
    seed.fill(db)
    assert [tuple(row) for row in database.get_class_stats(db, "BACSE105")] == first


def test_marking_styles_follow_the_real_mix(db):
    """4 lenient, 2 strict, 1 good answers and 1 mixed, and they fit the invented classes."""
    main_styles = {name: max(counts, key=counts.get) for name, counts in seed.MARKING.items()}
    styles = list(main_styles.values())
    assert [styles.count(s) for s in ("lenient", "strict", "good_answers", "steady_average")] == [4, 2, 1, 1]

    # Compare every class with its course's average, because some courses are easier.
    rows = db.execute("""
        SELECT label, AVG(mean - (SELECT AVG(mean) FROM class_stats WHERE course_code = c.course_code)) AS gap
        FROM class_stats AS c JOIN faculty ON faculty.id = c.faculty_id GROUP BY label""").fetchall()
    gaps = {style: [row["gap"] for row in rows if main_styles[row["label"]] == style] for style in styles}
    assert min(gaps["lenient"]) > max(gaps["strict"])
