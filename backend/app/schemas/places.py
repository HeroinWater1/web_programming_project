# Assignment 6: SKIP — already defended in assignment 5 (Pydantic schemas didn't change)
"""Akzhol: place, review and favorite models."""

import datetime as dt
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import Latitude, Longitude


class Category(str, Enum):
    park = "park"
    nature = "nature"
    mountains = "mountains"
    mall = "mall"
    street = "street"
    sport = "sport"
    restaurant = "restaurant"
    cafe = "cafe"
    cinema = "cinema"
    museum = "museum"


class SortBy(str, Enum):
    rating = "rating"      # best first
    price = "price"        # cheapest first
    distance = "distance"  # closest first (needs near_lat and near_lon)


class PlaceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100, examples=["Kinopark 11 Esentai"])
    category: Category
    district: str = Field(min_length=2, max_length=50, examples=["Медеуский"])
    lat: Latitude
    lon: Longitude
    avg_check: int = Field(ge=0, le=100_000, description="Average bill per person, тг", examples=[3000])


class PlaceUpdate(BaseModel):
    """PATCH: send only the fields you want to change."""
    name: str | None = Field(default=None, min_length=2, max_length=100)
    category: Category | None = None
    district: str | None = Field(default=None, min_length=2, max_length=50)
    lat: Latitude | None = None
    lon: Longitude | None = None
    avg_check: int | None = Field(default=None, ge=0, le=100_000)


class PlaceOut(PlaceCreate):
    id: int
    rating: float | None = Field(description="Average of the reviews, null when there are none")
    reviews_count: int
    distance_km: float | None = Field(default=None, description="Only when near_lat/near_lon are given")


class ReviewCreate(BaseModel):
    user_id: int = Field(gt=0, examples=[2])
    rating: int = Field(ge=1, le=5, examples=[5])
    text: str = Field(default="", max_length=500, examples=["Уютно и недорого"])


class ReviewOut(ReviewCreate):
    model_config = ConfigDict(from_attributes=True)  # read the fields from a database object (app/models.py)
    id: int
    place_id: int
    created_at: dt.datetime
