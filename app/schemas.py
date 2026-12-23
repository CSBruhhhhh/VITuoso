"""The shape of every API request and response.

FastAPI checks requests against these models before our code runs, and uses them
to build the /docs page.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


# --- Requests ---

class ClassStatsIn(BaseModel):
    """One past class to add."""

    # Trim spaces first, so "Fall 2025 " and "Fall 2025" are the same semester.
    model_config = ConfigDict(str_strip_whitespace=True)

    course: str
    faculty_id: int
    semester: str = Field(pattern=r"^(Fall|Winter) 20[0-9]{2}$", examples=["Fall 2025"])
    mean: float = Field(ge=0, le=100)
    sd: float = Field(gt=0, le=40)
    n: int = Field(ge=5, le=1000)


class ReviewIn(BaseModel):
    """One anonymous review of one module."""

    course: str
    module: int = Field(ge=1, le=5)
    difficulty: int = Field(ge=1, le=5)
    notes_enough: bool = Field(description="Were good notes enough to manage it?")
    hours_per_week: float = Field(ge=0, le=40)


class MarkingReportIn(BaseModel):
    """One anonymous report of how a faculty marks."""

    faculty_id: int
    style: Literal["lenient", "good_answers", "best_answer", "steady_average", "strict"]


class StandingIn(BaseModel):
    """A student's marks, plus where the grade cutoffs should come from."""

    course: str
    cat1: float = Field(ge=0, le=50)
    cat2: float = Field(ge=0, le=50)
    da: float = Field(ge=0, le=30)
    lab: float | None = Field(default=None, ge=0, le=100)

    # Either fill in all three class stats...
    mean: float | None = Field(default=None, ge=0, le=100)
    sd: float | None = Field(default=None, gt=0, le=40)
    n: int | None = Field(default=None, ge=5, le=1000)
    # ...or choose a faculty and let Sigma predict the cutoffs.
    faculty_id: int | None = None

    @model_validator(mode="after")
    def check_cutoff_source(self):
        """Reject requests that give us no way to work out the cutoffs.

        Why here: this rule compares several fields, so Field() cannot do it.
        """
        filled = [value is not None for value in (self.mean, self.sd, self.n)]
        if any(filled) and not all(filled):
            raise ValueError("Fill in all three class stats (mean, SD and size), or none.")
        if not any(filled) and self.faculty_id is None:
            raise ValueError("Choose a faculty or fill in the class stats.")
        return self


# --- Responses ---

class Created(BaseModel):
    """The id of a row that was just added."""

    id: int


class CourseOut(BaseModel):
    """A course in the list."""

    code: str
    name: str
    has_lab: bool
    theory_credits: float
    lab_credits: float


class FacultyOut(BaseModel):
    """A faculty label in the list."""

    id: int
    label: str


class CutoffRange(BaseModel):
    """The likely range for one grade's cutoff."""

    low: int
    mid: int
    high: int


class Estimate(BaseModel):
    """A predicted class mean or SD with its 90% interval."""

    low: float
    mid: float
    high: float
    w: float


class PredictionOut(BaseModel):
    """Sigma's full prediction."""

    cutoffs: dict[str, CutoffRange]
    mean: Estimate
    sd: Estimate
    typical_n: int
    k: int = Field(description="How many past classes this faculty has for the course")
    effective_k: float = Field(description="The same count, with older classes counting less")
    w: float = Field(description="Trust in the faculty's own history, from 0 to 1")
    course_classes: int = Field(description="How many past classes the course has in total")
    confidence: str


class StandingOut(BaseModel):
    """Where a student stands before the FAT."""

    current_total: float
    cutoffs: dict[str, int]
    fat_needed: dict[str, int | None] = Field(
        description="Lowest FAT mark for each grade (never below 40), null = out of reach"
    )
    lab_passed: bool = Field(description="False if the lab mark is below 50")
    theory_percent: int = Field(description="How much of the total comes from theory")
    lab_percent: int


class ModuleOut(BaseModel):
    """How hard one module feels, and how much it counts."""

    module: int
    exams: str
    difficulty: float
    weight: float = Field(description="How much this module counts in the overall score")
    notes_enough_percent: int | None
    review_count: int


class DifficultyOut(BaseModel):
    """How hard a course feels, and how long it takes each week."""

    code: str
    name: str
    difficulty: float = Field(description="Weighted average of the module scores")
    modules: list[ModuleOut]
    hours_median: float | None
    hours_iqr: float | None
    review_count: int


class MarkingOut(BaseModel):
    """How students say a faculty marks papers."""

    style: str | None = Field(description="null if there are too few reports or no majority")
    label: str
    advice: str
    agree: int = Field(description="How many reports chose this style")
    report_count: int
