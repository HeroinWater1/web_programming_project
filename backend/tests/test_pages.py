"""The website is served by the same app; the calendar page needs a login.

Run from the backend folder:   python -m tests.test_pages
"""

import tempfile
from pathlib import Path

from app import database as db

# Point the database at a temp file BEFORE the app starts, so tests never touch the real data/db.json
db.DB_FILE = Path(tempfile.gettempdir()) / "almatyhelper-test-db.json"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

client = TestClient(app)


def setup_function():
    db.seed()
    client.cookies.clear()


def test_home_and_files():
    home = client.get("/")
    assert home.headers["content-type"].startswith("text/html") and 'id="greeting"' in home.text
    for url in ("/index.html", "/css/style.css", "/js/events.js", "/data/traffic.json", "/docs"):
        assert client.get(url).status_code == 200, url
    # only the website's files are public; never the code, and never db.json (it has every user's data)
    for url in ("/backend/app/main.py", "/README.md", "/run.py", "/data/db.json", "/data/locations.json"):
        assert client.get(url).status_code == 404, url


def test_browser_always_checks_for_new_versions():
    # without this, a browser keeps showing old pages and scripts after we change them
    for url in ("/", "/index.html", "/js/weather.js", "/css/style.css", "/data/traffic.json"):
        assert client.get(url).headers.get("cache-control") == "no-cache", url


def test_calendar_needs_login():
    response = client.get("/calendar.html", follow_redirects=False)
    assert response.status_code == 303 and response.headers["location"] == "/login.html"

    client.cookies.set("session", "made-up-token")
    assert client.get("/calendar.html", follow_redirects=False).status_code == 303

    client.post("/auth/login", json={"email": "aliya@mail.kz", "password": "almaty2026"})
    calendar = client.get("/calendar.html")
    assert "month-grid" in calendar.text
    # the browser must ask the server every time, or it shows its saved copy after logout
    assert calendar.headers["cache-control"] == "no-store"


if __name__ == "__main__":
    tests = [function for name, function in list(globals().items()) if name.startswith("test_")]
    for test in tests:
        setup_function()
        test()
        print("ok ", test.__name__)
    print(f"\nAll {len(tests)} tests passed")
