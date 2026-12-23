"""Starts VITuoso: creates the app and connects every router to it."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app import db as database
from app.routers import courses, cutoffs, marking, pages, reviews, standing


@asynccontextmanager
async def lifespan(app):
    """Create the tables before the first request arrives.

    Why: a fresh copy of the project has no database file yet.
    """
    db = database.connect()
    database.init_db(db)
    db.close()
    yield


app = FastAPI(
    title="VITuoso",
    description=(
        "Predicts VIT grade cutoffs from past class averages. "
        "The demo data is **simulated**, and predictions are estimates, not official."
    ),
    version="1.0",
    lifespan=lifespan,
)


@app.exception_handler(RequestValidationError)
async def show_validation_errors(request, error):
    """Return a 422 listing what was wrong with the request.

    Why not the default: it repeats the bad value back, and crashes if that value
    is NaN ("not a number"), because JSON has no way to write NaN.
    """
    details = [
        {"loc": item["loc"], "msg": item["msg"], "type": item["type"]}
        for item in error.errors()
    ]
    return JSONResponse({"detail": details}, status_code=422)


app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")
app.include_router(courses.router)
app.include_router(cutoffs.router)
app.include_router(standing.router)
app.include_router(reviews.router)
app.include_router(marking.router)
app.include_router(pages.router)
