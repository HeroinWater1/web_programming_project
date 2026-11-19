# Assignment 6: SKIP — already defended in assignment 5; only the storage changed (dicts → database session db)
"""Nurdaulet: registration, login and sessions.

A session is a random token: the database keeps token → user (table "sessions"), the browser keeps the token in a cookie.
"""

import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import UnauthorizedError
from app.models import LoginSession, User
from app.schemas.auth import LoginIn, RegisterIn
from app.schemas.users import UserCreate
from app.services import users
from app.utils import hash_password


def register(db: Session, data: RegisterIn) -> User:
    # Reuse the normal user creation (it checks that the email is free → 409).
    # Home = center of Almaty, budget 0; the user can change both with PATCH /users/{id}.
    user = users.create_user(db, UserCreate(
        name=data.name, email=data.email, home_lat=43.2389, home_lon=76.9286, monthly_budget=0,
    ))
    user.password_hash = hash_password(data.password)
    return user


def login(db: Session, data: LoginIn) -> User:
    email = data.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is not None and user.password_hash == hash_password(data.password):
        return user
    # The same message for an unknown email and a wrong password
    raise UnauthorizedError("Wrong email or password")


def start_session(db: Session, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    db.add(LoginSession(token=token, user_id=user_id))
    db.flush()
    return token


def current_user(db: Session, token: str | None) -> User | None:
    """The logged-in user for this cookie, or None (no cookie, unknown token, or the user was deleted)."""
    if not token:
        return None
    login_session = db.get(LoginSession, token)
    return db.get(User, login_session.user_id) if login_session else None


def end_session(db: Session, token: str | None) -> None:
    if token and (login_session := db.get(LoginSession, token)):
        db.delete(login_session)
        db.flush()
