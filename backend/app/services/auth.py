"""Nurdaulet: registration, login and sessions.

A session is a random token: the server keeps {token: user_id}, the browser keeps the token in a cookie.
"""

import secrets

from app import database as db
from app.errors import UnauthorizedError
from app.schemas.auth import LoginIn, RegisterIn
from app.schemas.users import UserCreate
from app.services import users
from app.utils import hash_password


def register(data: RegisterIn) -> dict:
    # Reuse the normal user creation (it checks that the email is free → 409).
    # Home = center of Almaty, budget 0; the user can change both with PATCH /users/{id}.
    user = users.create_user(UserCreate(
        name=data.name, email=data.email, home_lat=43.2389, home_lon=76.9286, monthly_budget=0,
    ))
    user["password_hash"] = hash_password(data.password)
    return user


def login(data: LoginIn) -> dict:
    email = data.email.strip().lower()
    for user in db.users.values():
        if user["email"] == email and user["password_hash"] == hash_password(data.password):
            return user
    # The same message for an unknown email and a wrong password
    raise UnauthorizedError("Wrong email or password")


def start_session(user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    db.sessions[token] = user_id
    return token


def current_user(token: str | None) -> dict | None:
    """The logged-in user for this cookie, or None (no cookie, unknown token, or the user was deleted)."""
    user_id = db.sessions.get(token)
    return db.users.get(user_id)


def end_session(token: str | None) -> None:
    db.sessions.pop(token, None)
