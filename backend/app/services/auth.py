# Assignment 7: DEFEND — Nurdaulet (points 2 and 3: register hashes the password, login checks it and gives a JWT)
"""Nurdaulet: registration and login. The token itself is made in app/security.py."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import UnauthorizedError
from app.models import User
from app.schemas.auth import LoginIn, RegisterIn
from app.schemas.users import UserCreate
from app.security import create_access_token, hash_password, verify_password
from app.services import users


def register(db: Session, data: RegisterIn) -> User:
    # Reuse the normal user creation (it checks that the email is free → 409).
    # Home = center of Almaty, budget 0; the user can change both with PATCH /users/{id}.
    user = users.create_user(db, UserCreate(
        name=data.name, email=data.email, home_lat=43.2389, home_lon=76.9286, monthly_budget=0,
    ))
    user.password_hash = hash_password(data.password)  # never the password itself
    return user


def login(db: Session, data: LoginIn) -> dict:
    email = data.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(data.password, user.password_hash):
        # The same message for an unknown email and a wrong password
        raise UnauthorizedError("Wrong email or password")
    return {"access_token": create_access_token(user.id), "token_type": "bearer"}
