# Assignment 7: DEFEND — Nurdaulet (the calendar page: the login check moved to js/auth.js, because the token lives in the browser, not in a cookie). The rest: SKIP
"""Nurdaulet: the website's pages. They are served by the same app as the API, so it is one website.

The calendar is for logged-in users: js/auth.js sends you to the login page if you have no valid token.
(The page itself holds no data; the data comes from the API, which checks the token.)
"""

import json
import os
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse, Response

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


@router.get("/js/config.js")
def keys_config():
    """The 2GIS key for the browser. Online it comes from the TWOGIS_KEY environment variable (set on Railway),
    because js/config.js is in .gitignore and never reaches the server. Locally the file is used as before.
    Declared before the /js folder is mounted (main.py), so this route answers first."""
    key = os.environ.get("TWOGIS_KEY")
    if key is None and (ROOT / "js" / "config.js").exists():
        return FileResponse(ROOT / "js" / "config.js")
    # json.dumps puts the key in quotes safely; an empty key just means the site uses our own place list
    return Response(f"const KEYS = {{ twoGis: {json.dumps(key or '')} }};\n", media_type="text/javascript")


@router.get("/calendar.html")
def calendar_page():
    return FileResponse(ROOT / "calendar.html")
