# Assignment 6: SKIP — already defended in assignment 5 (Pydantic schemas didn't change)
"""Sakhi: calendar event models."""

# "import datetime as dt": a field called "date" would otherwise hide the type "date" inside the class
import datetime as dt
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class EventType(str, Enum):
    study = "study"
    work = "work"
    meeting = "meeting"
    trip = "trip"
    other = "other"


class EventCreate(BaseModel):
    user_id: int = Field(gt=0, examples=[1])
    title: str = Field(min_length=1, max_length=80, examples=["Пары по Web"])
    date: dt.date
    start_time: dt.time | None = Field(default=None, examples=["10:00"], description="Leave both times empty for an all-day event")
    end_time: dt.time | None = Field(default=None, examples=["11:30"])
    type: EventType = EventType.other

    @model_validator(mode="after")
    def check_times(self):
        check_time_pair(self.start_time, self.end_time)
        return self


class EventUpdate(BaseModel):
    """PATCH: send only the fields you want to change."""
    title: str | None = Field(default=None, min_length=1, max_length=80)
    date: dt.date | None = None
    start_time: dt.time | None = None
    end_time: dt.time | None = None
    type: EventType | None = None


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)  # read the fields from a database object (app/models.py)
    id: int
    user_id: int
    title: str
    date: dt.date
    start_time: dt.time | None
    end_time: dt.time | None
    type: EventType
    trip_id: int | None = Field(description="Set when the event was created by a trip")


class FreeDaysOut(BaseModel):
    user_id: int
    year: int
    month: int
    busy_days: list[dt.date]
    free_days: list[dt.date]


def check_time_pair(start: dt.time | None, end: dt.time | None) -> None:
    """Both times or none, and the end after the start. Used by EventCreate and by the update service."""
    if (start is None) != (end is None):
        raise ValueError("start_time and end_time must be given together (or both left empty for an all-day event)")
    if start is not None and end <= start:
        raise ValueError("end_time must be later than start_time")
