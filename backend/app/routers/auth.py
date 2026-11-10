"""Nurdaulet: /auth endpoints. The login token travels in the "session" cookie."""

from fastapi import APIRouter, Cookie, Response

from app.errors import ERROR_RESPONSES, ErrorOut, UnauthorizedError
from app.schemas.auth import LoginIn, RegisterIn
from app.schemas.users import UserOut
from app.services import auth as service

router = APIRouter(tags=["Auth"], responses={**ERROR_RESPONSES, 401: {"model": ErrorOut, "description": "Not logged in"}})


def log_in(response: Response, user: dict) -> dict:
    """Start a session and give the browser its token in a cookie (httponly: page scripts can't read it)."""
    response.set_cookie("session", service.start_session(user["id"]), httponly=True)
    return user


@router.post("/auth/register", response_model=UserOut, status_code=201, summary="Sign up (also logs you in)")
def register(data: RegisterIn, response: Response):
    return log_in(response, service.register(data))


@router.post("/auth/login", response_model=UserOut, summary="Log in with email and password")
def login(data: LoginIn, response: Response):
    return log_in(response, service.login(data))


@router.post("/auth/logout", status_code=204, summary="Log out")
def logout(response: Response, session: str | None = Cookie(default=None)):
    service.end_session(session)
    response.delete_cookie("session")


@router.get("/auth/me", response_model=UserOut, summary="Who is logged in")
def me(session: str | None = Cookie(default=None)):
    user = service.current_user(session)
    if user is None:
        raise UnauthorizedError("Not logged in")
    return user
