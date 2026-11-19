# Assignment 6: SKIP — already defended in assignment 5 (Pydantic schemas didn't change)
"""Nurdaulet: trip and budget models."""

import datetime as dt
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class Transport(str, Enum):
    taxi = "taxi"
    bus = "bus"
    walk = "walk"


class Weather(str, Enum):
    """Same keys as weather_multipliers in data/traffic.json."""
    clear = "clear"
    cloudy = "cloudy"
    fog = "fog"
    rain = "rain"
    snow = "snow"


class TripStatus(str, Enum):
    planned = "planned"
    completed = "completed"
    cancelled = "cancelled"


class TripCreate(BaseModel):
    user_id: int = Field(gt=0, examples=[1])
    place_id: int = Field(gt=0, examples=[2])
    date: dt.date
    start_time: dt.time = Field(examples=["15:00"])
    transport: Transport
    weather: Weather = Weather.clear


class TripStatusUpdate(BaseModel):
    status: TripStatus


class TripQuoteOut(BaseModel):
    """Price calculation without saving anything."""
    distance_km: float
    travel_minutes: int = Field(description="One way")
    traffic: str
    traffic_multiplier: float
    transport_cost: int = Field(description="There and back, тг")
    avg_check: int
    total_cost: int
    budget_left_before: int = Field(description="Monthly budget minus other trips this month")
    fits_budget: bool


class TripOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)  # read the fields from a database object (app/models.py)
    id: int
    user_id: int
    place_id: int
    place_name: str
    date: dt.date
    start_time: dt.time
    transport: Transport
    weather: Weather
    status: TripStatus
    distance_km: float
    travel_minutes: int
    transport_cost: int
    avg_check: int
    total_cost: int
    event_id: int | None = Field(description="The calendar event created for this trip")


class BudgetOut(BaseModel):
    user_id: int
    year: int
    month: int
    monthly_budget: int
    spent: int = Field(description="Completed trips")
    planned: int = Field(description="Planned trips")
    left: int
    trips_count: int
