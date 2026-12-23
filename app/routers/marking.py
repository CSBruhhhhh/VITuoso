"""Anonymous reports of how a faculty marks papers."""

from fastapi import APIRouter, Depends

from app import db as database
from app.routers import kernel
from app.routers.courses import require_faculty
from app.schemas import Created, MarkingOut, MarkingReportIn

router = APIRouter(prefix="/api", tags=["Marking style"])


def marking_style(db, faculty_id):
    """Fetch one faculty's reports and summarise them."""
    require_faculty(db, faculty_id)
    reports = [row["style"] for row in database.get_marking_reports(db, faculty_id)]
    return kernel.run("marking", reports=reports)


def save_report(db, report):
    """Check the faculty exists, then store the report and return its id."""
    require_faculty(db, report.faculty_id)
    return database.add_marking_report(db, report.faculty_id, report.style)


@router.get("/faculty/{faculty_id}/marking", response_model=MarkingOut)
def get_marking(faculty_id: int, db=Depends(database.get_db)):
    """Show how students say this faculty marks papers."""
    return marking_style(db, faculty_id)


@router.post("/marking-reports", response_model=Created, status_code=201)
def add_marking_report(report: MarkingReportIn, db=Depends(database.get_db)):
    """Add an anonymous report of how a faculty marks."""
    return {"id": save_report(db, report)}
