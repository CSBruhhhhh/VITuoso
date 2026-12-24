"""Anonymous reports of how a faculty marks papers. They can be sent, never read."""

from fastapi import APIRouter, Depends

from app import db as database
from app.routers.courses import require_course, require_faculty
from app.schemas import MarkingReportIn

router = APIRouter(prefix="/api", tags=["Marking style"])


@router.post("/marking-reports", status_code=204)
def add_marking_report(report: MarkingReportIn, db=Depends(database.get_db)):
    """Add 1 to the count for this course, faculty and style.

    Why nothing is sent back: the report itself is not stored, so it has no id,
    and the counts are not public. Status 204 means "done, nothing to show".
    """
    require_course(db, report.course)
    require_faculty(db, report.faculty_id)
    database.add_marking_report(db, report.course, report.faculty_id, report.style)
