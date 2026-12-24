"""Which semesters exist so far. Winter runs from January, Fall from July."""

from datetime import date

from app.parts.sigma import semester_number


def recent_semesters(today=None, count=6):
    """Return the latest semesters, newest first, e.g. ["Fall 2026", "Winter 2026", ...].

    today: only tests pass it, so that they give the same answer every year.
    """
    today = today or date.today()
    year, season = today.year, "Fall" if today.month >= 7 else "Winter"
    semesters = []
    for _ in range(count):
        semesters.append(f"{season} {year}")
        if season == "Fall":
            season = "Winter"
        else:
            season, year = "Fall", year - 1
    return semesters


def has_started(semester, today=None):
    """Return whether a semester has begun.

    Why it matters: Sigma trusts the newest semester most. One fake class from "Fall 2099"
    would make every real class count for almost nothing.
    """
    newest = recent_semesters(today, count=1)[0]
    return semester_number(semester) <= semester_number(newest)
