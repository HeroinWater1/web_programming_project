# Assignment 6: SKIP — already defended in assignment 5; the only new thing is Depends(get_db, scope="function"): Nurdaulet explains it (point 6)
"""Nurdaulet: the website's pages. They are served by the same app as the API, so it is one website.

The calendar is for logged-in users: without a valid session cookie the server sends you to the login page.
"""

from pathlib import Path

from fastapi import APIRouter, Cookie, Depends
from fastapi.responses import FileResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.db import get_db
from app.services.auth import current_user

ROOT = Path(__file__).resolve().parents[3]  # the project folder, where index.html lives

router = APIRouter(include_in_schema=False)  # pages are not API endpoints, so Swagger doesn't list them


@router.get("/")
@router.get("/index.html")
def home():
    return FileResponse(ROOT / "index.html")


@router.get("/login.html")
def login_page():
    return FileResponse(ROOT / "login.html")


@router.get("/register.html")
def register_page():
    return FileResponse(ROOT / "register.html")


@router.get("/data/traffic.json")
def traffic_data():
    """The only file from data/ the website needs (js/transport.js). The rest of data/, like db.json, stays private."""
    return FileResponse(ROOT / "data" / "traffic.json")


@router.get("/calendar.html")
def calendar_page(session: str | None = Cookie(default=None), db: Session = Depends(get_db, scope="function")):
    if current_user(db, session) is None:
        return RedirectResponse("/login.html", status_code=303)
    # no-store: the browser must ask us every time, otherwise it shows its saved copy even after logout
    return FileResponse(ROOT / "calendar.html", headers={"Cache-Control": "no-store"})
