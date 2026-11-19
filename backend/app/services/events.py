# Assignment 6: SKIP — already defended in assignment 5; only the storage changed (dicts → database session db)
"""Sakhi: calendar logic. No events in the past, no overlapping times, trip events belong to their trip."""

import calendar
from datetime import date, time

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import BusinessRuleError, ConflictError, NotFoundError
from app.models import Event
from app.schemas.events import EventCreate, EventType, EventUpdate, check_time_pair
from app.services.users import get_user
from app.utils import is_in_past


def get_event(db: Session, event_id: int) -> Event:
    event = db.get(Event, event_id)
    if event is None:
        raise NotFoundError(f"Event {event_id} not found")
    return event


def list_events(db: Session, user_id: int | None = None, date_from: date | None = None,
                date_to: date | None = None, event_type: EventType | None = None) -> list[Event]:
    if date_from and date_to and date_from > date_to:
        raise BusinessRuleError("date_from must be before date_to")
    query = select(Event)
    if user_id is not None:
        get_user(db, user_id)  # 404 for an unknown user instead of an empty list
        query = query.where(Event.user_id == user_id)
    if date_from is not None:
        query = query.where(Event.date >= date_from)
    if date_to is not None:
        query = query.where(Event.date <= date_to)
    if event_type is not None:
        query = query.where(Event.type == event_type)
    # by day, all-day events first, then by start time
    return sorted(db.scalars(query), key=lambda event: (event.date, event.start_time or time.min))


def check_can_schedule(db: Session, user_id: int, day: date, start: time | None, end: time | None,
                       ignore_id: int | None = None) -> None:
    """The two calendar rules. Also used by trips, which create events."""
    if is_in_past(day, start):
        raise BusinessRuleError(f"{day} {start or ''} is in the past. Plans can only be made from now on.")
    if start is None:
        return  # all-day events don't block other events

    # two time ranges overlap when each one starts before the other ends
    other = db.scalar(select(Event).where(
        Event.user_id == user_id, Event.date == day, Event.id != ignore_id,
        Event.start_time.is_not(None), Event.start_time < end, start < Event.end_time,
    ))
    if other is not None:
        raise ConflictError(
            f"Overlaps with event {other.id} «{other.title}» "
            f"({other.start_time:%H:%M}–{other.end_time:%H:%M})"
        )


def create_event(db: Session, data: EventCreate, trip_id: int | None = None) -> Event:
    get_user(db, data.user_id)
    check_can_schedule(db, data.user_id, data.date, data.start_time, data.end_time)
    event = Event(**data.model_dump(), trip_id=trip_id)
    db.add(event)
    db.flush()  # now event.id exists
    return event


def _check_not_trip_event(event: Event) -> None:
    if event.trip_id is not None:
        raise ConflictError(f"Event {event.id} belongs to trip {event.trip_id}. Change or cancel the trip instead.")


def update_event(db: Session, event_id: int, data: EventUpdate) -> Event:
    event = get_event(db, event_id)
    _check_not_trip_event(event)
    if is_in_past(event.date, event.start_time):
        raise BusinessRuleError(f"Event {event_id} is in the past and can't be changed")

    changes = data.model_dump(exclude_unset=True)
    # null means "no change" for title/date/type; only the times may be cleared (all-day event)
    changes = {key: value for key, value in changes.items() if value is not None or key in ("start_time", "end_time")}
    day = changes.get("date", event.date)
    start = changes.get("start_time", event.start_time)
    end = changes.get("end_time", event.end_time)

    try:
        check_time_pair(start, end)
    except ValueError as error:
        raise BusinessRuleError(str(error))
    check_can_schedule(db, event.user_id, day, start, end, ignore_id=event_id)

    for field, value in changes.items():
        setattr(event, field, value)
    db.flush()
    return event


def delete_event(db: Session, event_id: int) -> None:
    event = get_event(db, event_id)
    _check_not_trip_event(event)
    db.delete(event)
    db.flush()


def free_days(db: Session, user_id: int, year: int, month: int) -> dict:
    get_user(db, user_id)
    days_in_month = calendar.monthrange(year, month)[1]
    all_days = [date(year, month, day) for day in range(1, days_in_month + 1)]
    busy = sorted(set(db.scalars(select(Event.date).where(
        Event.user_id == user_id, Event.date >= all_days[0], Event.date <= all_days[-1],
    ))))
    return {
        "user_id": user_id, "year": year, "month": month,
        "busy_days": busy,
        "free_days": [day for day in all_days if day not in busy],
    }
