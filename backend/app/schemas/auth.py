# Assignment 7: DEFEND — Nurdaulet (point 2: RegisterIn validates sign-up; TokenOut is what login returns)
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


class TokenOut(BaseModel):
    access_token: str = Field(description="Send it as: Authorization: Bearer <access_token>")
    token_type: str = Field(examples=["bearer"])
