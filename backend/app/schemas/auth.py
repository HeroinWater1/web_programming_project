# Assignment 6: SKIP — already defended in assignment 5 (Pydantic schemas didn't change)
"""Nurdaulet: register and login forms."""

from pydantic import BaseModel, Field

from app.schemas.users import EMAIL_PATTERN


class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=50, examples=["Дана"])
    email: str = Field(pattern=EMAIL_PATTERN, examples=["dana@mail.kz"])
    password: str = Field(min_length=8, max_length=128, examples=["secret123"])


class LoginIn(BaseModel):
    email: str = Field(min_length=1, max_length=254, examples=["aliya@mail.kz"])
    password: str = Field(min_length=1, max_length=128, examples=["almaty2026"])
