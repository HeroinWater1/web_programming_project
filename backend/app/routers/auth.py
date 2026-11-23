# Assignment 7: DEFEND — Nurdaulet (points 2, 3, 4)
"""Nurdaulet: /auth endpoints. Login gives a JWT; the client sends it back as "Authorization: Bearer <token>"."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import ERROR_RESPONSES
from app.models import User
from app.schemas.auth import LoginIn, RegisterIn, TokenOut
from app.schemas.users import UserOut
from app.security import get_current_user
from app.services import auth as service

router = APIRouter(tags=["Auth"], responses=ERROR_RESPONSES)


@router.post("/auth/register", response_model=UserOut, status_code=201, summary="Sign up (then log in)")
def register(data: RegisterIn, db: Session = Depends(get_db, scope="function")):
    return service.register(db, data)


@router.post("/auth/login", response_model=TokenOut, summary="Log in: get a JWT access token")
def login(data: LoginIn, db: Session = Depends(get_db, scope="function")):
    return service.login(db, data)


@router.get("/auth/me", response_model=UserOut, summary="Who is logged in (needs a token)")
def me(me: User = Depends(get_current_user)):
    return me
