# Assignment 7: SKIP — only the calendar test changed: the page is public, its data needs a token
"""The website is served by the same app.

Run from the backend folder:   python -m tests.test_pages
"""

from tests.fresh_db import client, log_in_as, reset


def setup_function():
    reset()
    log_in_as(None)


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


def test_calendar_page_is_served_but_its_data_needs_a_token():
    # js/auth.js sends a visitor without a token to login.html; the page itself holds no one's data
    assert "month-grid" in client.get("/calendar.html").text
    assert client.get("/events").status_code == 401


if __name__ == "__main__":
    tests = [function for name, function in list(globals().items()) if name.startswith("test_")]
    for test in tests:
        setup_function()
        test()
        print("ok ", test.__name__)
    print(f"\nAll {len(tests)} tests passed")
