"""Register, login, logout. The TestClient keeps the session cookie between requests, like a browser.

Run from the backend folder:   python -m tests.test_auth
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
    client.cookies.clear()  # start every test logged out


def register(**changes):
    body = {"name": "Дана", "email": "dana@mail.kz", "password": "secret123", **changes}
    return client.post("/auth/register", json={key: value for key, value in body.items() if value is not None})


def login(email, password):
    return client.post("/auth/login", json={"email": email, "password": password})


def test_register_and_me():
    response = register(email="Dana@Mail.kz")
    assert response.status_code == 201
    assert response.json()["email"] == "dana@mail.kz"
    assert client.get("/auth/me").json()["name"] == "Дана"  # registering also logs you in
    assert db.users[response.json()["id"]]["password_hash"] != "secret123"  # not stored as plain text


def test_register_validation():
    assert register(password="short").status_code == 422   # less than 8 characters
    assert register(password=None).status_code == 422      # missing field
    assert register(email="ALIYA@mail.kz").status_code == 409  # email already used


def test_login_logout():
    assert login("aliya@mail.kz", "wrong-pass").status_code == 401
    assert login("who@mail.kz", "wrong-pass").status_code == 401
    assert login(" ALIYA@mail.kz ", "almaty2026").status_code == 200  # case and spaces don't matter
    assert client.get("/auth/me").json()["id"] == 1
    assert client.post("/auth/logout").status_code == 204
    assert client.get("/auth/me").status_code == 401


def test_hash_never_returned():
    register()
    for url in ("/users", "/users/1", "/auth/me"):
        assert "password" not in client.get(url).text


def test_api_user_without_password_cannot_login():
    user = {"name": "Без пароля", "email": "nopass@mail.kz", "home_lat": 43.24, "home_lon": 76.9, "monthly_budget": 0}
    assert client.post("/users", json=user).status_code == 201
    assert login("nopass@mail.kz", "anything1").status_code == 401


def test_deleted_user_is_logged_out():
    user_id = register().json()["id"]
    assert client.delete(f"/users/{user_id}").status_code == 204
    assert client.get("/auth/me").status_code == 401


if __name__ == "__main__":
    tests = [function for name, function in list(globals().items()) if name.startswith("test_")]
    for test in tests:
        setup_function()
        test()
        print("ok ", test.__name__)
    print(f"\nAll {len(tests)} tests passed")
