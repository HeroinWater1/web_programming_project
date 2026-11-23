# Assignment 7: DEFEND — Nurdaulet (point 6: registration, login, tokens); Sakhi: test_password_is_stored_as_a_salted_hash
"""Register, login and the JWT token: with a valid token, without one, with a bad or expired one.

Run from the backend folder:   python -m tests.test_auth
"""

from datetime import datetime, timedelta, timezone

import jwt

from app import security
from app.models import User
from tests.fresh_db import ADMIN, ALIYA, client, log_in_as, reset, session


def setup_function():
    reset()
    log_in_as(None)  # start every test logged out


def register(**changes):
    body = {"name": "Дана", "email": "dana@mail.kz", "password": "secret123", **changes}
    return client.post("/auth/register", json={key: value for key, value in body.items() if value is not None})


def login(email, password):
    return client.post("/auth/login", json={"email": email, "password": password})


def me(token):
    return client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})


def test_register_then_login():
    response = register(email="Dana@Mail.kz")
    assert response.status_code == 201
    assert response.json()["email"] == "dana@mail.kz"
    assert response.json()["role"] == "user"  # nobody can make themselves an admin

    token = login("dana@mail.kz", "secret123").json()
    assert token["token_type"] == "bearer"
    assert me(token["access_token"]).json()["name"] == "Дана"


def test_password_is_stored_as_a_salted_hash():
    first = register().json()["id"]
    second = register(email="dana2@mail.kz").json()["id"]  # the same password
    with session() as db:
        first_hash, second_hash = db.get(User, first).password_hash, db.get(User, second).password_hash
    assert "secret123" not in first_hash and first_hash.startswith("pbkdf2_sha256$")
    assert first_hash != second_hash  # a different random salt for each user


def test_register_validation_and_duplicate():
    assert register(password="short").status_code == 422      # less than 8 characters
    assert register(password=None).status_code == 422         # missing field
    assert register(email="not-an-email").status_code == 422
    assert register(email="ALIYA@mail.kz").status_code == 409  # email already used


def test_invalid_credentials():
    assert login("aliya@mail.kz", "wrong-pass").status_code == 401
    response = login("who@mail.kz", "wrong-pass")
    assert response.status_code == 401
    assert response.json() == {"error": "unauthorized", "message": "Wrong email or password"}  # no hint which one was wrong
    assert login(" ALIYA@mail.kz ", "almaty2026").status_code == 200  # case and spaces in the email don't matter


def test_token_in_the_token():
    token = login("aliya@mail.kz", "almaty2026").json()["access_token"]
    payload = jwt.decode(token, security.JWT_SECRET, algorithms=[security.JWT_ALGORITHM])
    assert payload["sub"] == str(ALIYA)
    assert "exp" in payload  # it expires


def test_protected_endpoint_without_or_with_bad_token():
    assert client.get("/auth/me").status_code == 401                 # no token
    assert me("not-a-token").status_code == 401                      # garbage
    forged = jwt.encode({"sub": "1"}, "someone-elses-secret", algorithm="HS256")
    assert me(forged).status_code == 401                             # signed with the wrong key
    expired = jwt.encode({"sub": "1", "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
                         security.JWT_SECRET, algorithm=security.JWT_ALGORITHM)
    response = me(expired)
    assert response.status_code == 401 and response.json()["message"] == "Token expired, log in again"


def test_token_of_a_deleted_user_stops_working():
    user_id = register().json()["id"]
    token = login("dana@mail.kz", "secret123").json()["access_token"]
    assert client.delete(f"/users/{user_id}", headers={"Authorization": f"Bearer {token}"}).status_code == 204
    assert me(token).status_code == 401


def test_hash_never_returned():
    user_id = register().json()["id"]
    log_in_as(user_id)
    for url in (f"/users/{user_id}", "/auth/me"):
        assert "password" not in client.get(url).text


def test_user_without_password_cannot_login():
    log_in_as(ADMIN)  # the admin adds a user with POST /users: no password
    user = {"name": "Без пароля", "email": "nopass@mail.kz", "home_lat": 43.24, "home_lon": 76.9, "monthly_budget": 0}
    assert client.post("/users", json=user).status_code == 201
    assert login("nopass@mail.kz", "anything1").status_code == 401


if __name__ == "__main__":
    tests = [function for name, function in list(globals().items()) if name.startswith("test_")]
    for test in tests:
        setup_function()
        test()
        print("ok ", test.__name__)
    print(f"\nAll {len(tests)} tests passed")
