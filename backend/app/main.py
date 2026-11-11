"""almatyHelper: the website and its API in one app.

Start from the project folder:  python run.py   → http://127.0.0.1:8000  (Swagger: /docs)
"""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app import database as db
from app.errors import AppError
from app.routers import auth, events, pages, places, trips, users

app = FastAPI(
    title="almatyHelper API",
    version="1.0.0",
    description=(
        "City helper for Almaty: users, calendar events, places with reviews and favorites, "
        "and trips that check the budget and block time in the calendar. "
        "Data is kept in memory and saved to data/db.json after every change "
        "(on first start it is created with demo users 1 and 2 and 8 places; password almaty2026)."
    ),
)

db.start()  # load data/db.json, or create it from the demo data


@app.middleware("http")
async def save_after_changes(request: Request, call_next):
    """After every request that can change data, write everything to data/db.json."""
    response = await call_next(request)
    if request.method in ("POST", "PATCH", "PUT", "DELETE"):
        db.save()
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
# and never data/ (db.json there has every user's data; pages.py serves the one file the site needs from it).
for folder in ("css", "js"):
    app.mount(f"/{folder}", StaticFiles(directory=pages.ROOT / folder), name=folder)


@app.exception_handler(AppError)
async def handle_app_error(request: Request, error: AppError):
    """Every NotFoundError / ConflictError / BusinessRuleError becomes {"error": ..., "message": ...}."""
    return JSONResponse(status_code=error.status_code, content={"error": error.error, "message": error.message})
