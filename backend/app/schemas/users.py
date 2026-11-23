# Assignment 7: DEFEND — Sakhi: Role and the role field of UserOut (point 5). The rest: SKIP
"""Sakhi: user models."""

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import Latitude, Longitude

class Role(str, Enum):
    """What a user may do: a user manages only their own data, an admin manages everything."""
    user = "user"
    admin = "admin"


EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$"


class UserCreate(BaseModel):
    name: str = Field(min_length=2, max_length=50, examples=["Алия"])
    email: str = Field(pattern=EMAIL_PATTERN, examples=["aliya@mail.kz"])
    home_lat: Latitude
    home_lon: Longitude
    monthly_budget: int = Field(ge=0, le=1_000_000, description="Money for outings per month, тг", examples=[30000])


class UserUpdate(BaseModel):
    """PATCH: send only the fields you want to change."""
    name: str | None = Field(default=None, min_length=2, max_length=50)
    email: str | None = Field(default=None, pattern=EMAIL_PATTERN)
    home_lat: Latitude | None = None
    home_lon: Longitude | None = None
    monthly_budget: int | None = Field(default=None, ge=0, le=1_000_000)


class UserOut(UserCreate):
    model_config = ConfigDict(from_attributes=True)  # read the fields from a database object (app/models.py)
    id: int
    role: Role
