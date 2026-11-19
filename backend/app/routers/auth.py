# Assignment 6: SKIP — already defended in assignment 5; the only new thing is Depends(get_db, scope="function"): Nurdaulet explains it (point 6)
"""Nurdaulet: /auth endpoints. The login token travels in the "session" cookie."""

from fastapi import APIRouter, Cookie, Depends, Response
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import ERROR_RESPONSES, ErrorOut, UnauthorizedError
from app.models import User
from app.schemas.auth import LoginIn, RegisterIn
from app.schemas.users import UserOut
from app.services import auth as service

router = APIRouter(tags=["Auth"], responses={**ERROR_RESPONSES, 401: {"model": ErrorOut, "description": "Not logged in"}})


def log_in(db: Session, response: Response, user: User) -> User:
    """Start a session and give the browser its token in a cookie (httponly: page scripts can't read it)."""
    response.set_cookie("session", service.start_session(db, user.id), httponly=True)
    return user


@router.post("/auth/register", response_model=UserOut, status_code=201, summary="Sign up (also logs you in)")
def register(data: RegisterIn, response: Response, db: Session = Depends(get_db, scope="function")):
    return log_in(db, response, service.register(db, data))


@router.post("/auth/login", response_model=UserOut, summary="Log in with email and password")
def login(data: LoginIn, response: Response, db: Session = Depends(get_db, scope="function")):
    return log_in(db, response, service.login(db, data))


@router.post("/auth/logout", status_code=204, summary="Log out")
def logout(response: Response, session: str | None = Cookie(default=None), db: Session = Depends(get_db, scope="function")):
    service.end_session(db, session)
    response.delete_cookie("session")


@router.get("/auth/me", response_model=UserOut, summary="Who is logged in")
def me(session: str | None = Cookie(default=None), db: Session = Depends(get_db, scope="function")):
    user = service.current_user(db, session)
    if user is None:
        raise UnauthorizedError("Not logged in")
    return user
