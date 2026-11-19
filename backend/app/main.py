# Assignment 6: DEFEND — Nurdaulet: lifespan (demo data on start); Sakhi: handle_integrity_error (database rule → 409, point 5). The rest: SKIP — already defended in assignment 5
"""almatyHelper: the website and its API in one app.

Start from the project folder:  python run.py   → http://127.0.0.1:8000  (Swagger: /docs)
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import IntegrityError

from app.db import SessionLocal
from app.errors import AppError
from app.routers import auth, events, pages, places, trips, users
from app.seed import seed_demo_data


@asynccontextmanager
async def lifespan(app: FastAPI):
    """On start: add the demo data if the tables are still empty (the tables themselves come from Alembic)."""
    with SessionLocal() as db:
        seed_demo_data(db)
        db.commit()
    yield


app = FastAPI(
    title="almatyHelper API",
    version="1.0.0",
    description=(
        "City helper for Almaty: users, calendar events, places with reviews and favorites, "
        "and trips that check the budget and block time in the calendar. "
        "Data is stored in PostgreSQL (on first start: demo users 1 and 2, password almaty2026, and 8 places)."
    ),
    lifespan=lifespan,
)


@app.middleware("http")
async def no_cache(request: Request, call_next):
    response = await call_next(request)
    # no-cache: the browser must ask us whether a page or script changed (unchanged ones get a short 304),
    # otherwise it keeps showing old versions after an update. The calendar page sets its own "no-store".
    if "cache-control" not in response.headers:
        response.headers["Cache-Control"] = "no-cache"
    return response


app.include_router(auth.router)
app.include_router(users.router)
app.include_router(events.router)
app.include_router(places.router)
app.include_router(trips.router)
app.include_router(pages.router)

# The website's files. Only these folders are public, never the whole project (that would show the Python code)
# and never data/ (pages.py serves the one file the site needs from it).
for folder in ("css", "js"):
    app.mount(f"/{folder}", StaticFiles(directory=pages.ROOT / folder), name=folder)


@app.exception_handler(AppError)
async def handle_app_error(request: Request, error: AppError):
    """Every NotFoundError / ConflictError / BusinessRuleError becomes {"error": ..., "message": ...}."""
    return JSONResponse(status_code=error.status_code, content={"error": error.error, "message": error.message})


@app.exception_handler(IntegrityError)
async def handle_integrity_error(request: Request, error: IntegrityError):
    """A database rule the services didn't catch first (e.g. two requests at the same moment): 409, not a crash."""
    return JSONResponse(status_code=409, content={"error": "conflict", "message": "This change conflicts with existing data"})
