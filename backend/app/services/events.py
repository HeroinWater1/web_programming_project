"""Sakhi: calendar logic. No events in the past, no overlapping times, trip events belong to their trip."""

import calendar
from datetime import date, time

from app import database as db
from app.errors import BusinessRuleError, ConflictError, NotFoundError
from app.schemas.events import EventCreate, EventType, EventUpdate, check_time_pair
from app.services.users import get_user
from app.utils import is_in_past


def get_event(event_id: int) -> dict:
    event = db.events.get(event_id)
    if event is None:
        raise NotFoundError(f"Event {event_id} not found")
    return event


def list_events(user_id: int | None = None, date_from: date | None = None,
                date_to: date | None = None, event_type: EventType | None = None) -> list[dict]:
    if date_from and date_to and date_from > date_to:
        raise BusinessRuleError("date_from must be before date_to")
    if user_id is not None:
        get_user(user_id)  # 404 for an unknown user instead of an empty list

    result = [
        event for event in db.events.values()
        if (user_id is None or event["user_id"] == user_id)
        and (date_from is None or event["date"] >= date_from)
        and (date_to is None or event["date"] <= date_to)
        and (event_type is None or event["type"] == event_type)
    ]
    # by day, all-day events first, then by start time
    return sorted(result, key=lambda event: (event["date"], event["start_time"] or time.min))


def check_can_schedule(user_id: int, day: date, start: time | None, end: time | None,
                       ignore_id: int | None = None) -> None:
    """The two calendar rules. Also used by trips, which create events."""
    if is_in_past(day, start):
        raise BusinessRuleError(f"{day} {start or ''} is in the past. Plans can only be made from now on.")
    if start is None:
        return  # all-day events don't block other events

    for other in db.events.values():
        same_day = other["user_id"] == user_id and other["date"] == day and other["id"] != ignore_id
        # two time ranges overlap when each one starts before the other ends
        if same_day and other["start_time"] is not None and start < other["end_time"] and other["start_time"] < end:
            raise ConflictError(
                f"Overlaps with event {other['id']} «{other['title']}» "
                f"({other['start_time']:%H:%M}–{other['end_time']:%H:%M})"
            )


def create_event(data: EventCreate, trip_id: int | None = None) -> dict:
    get_user(data.user_id)
    check_can_schedule(data.user_id, data.date, data.start_time, data.end_time)
    event_id = db.next_id("events")
    event = {"id": event_id, **data.model_dump(), "trip_id": trip_id}
    db.events[event_id] = event
    return event


def _check_not_trip_event(event: dict) -> None:
    if event["trip_id"] is not None:
        raise ConflictError(f"Event {event['id']} belongs to trip {event['trip_id']}. Change or cancel the trip instead.")


def update_event(event_id: int, data: EventUpdate) -> dict:
    event = get_event(event_id)
    _check_not_trip_event(event)
    if is_in_past(event["date"], event["start_time"]):
        raise BusinessRuleError(f"Event {event_id} is in the past and can't be changed")

    changes = data.model_dump(exclude_unset=True)
    # null means "no change" for title/date/type; only the times may be cleared (all-day event)
    changes = {key: value for key, value in changes.items() if value is not None or key in ("start_time", "end_time")}
    updated = {**event, **changes}

    try:
        check_time_pair(updated["start_time"], updated["end_time"])
    except ValueError as error:
        raise BusinessRuleError(str(error))
    check_can_schedule(updated["user_id"], updated["date"], updated["start_time"], updated["end_time"], ignore_id=event_id)

    event.update(updated)
    return event


def delete_event(event_id: int) -> None:
    event = get_event(event_id)
    _check_not_trip_event(event)
    del db.events[event_id]


def free_days(user_id: int, year: int, month: int) -> dict:
    get_user(user_id)
    days_in_month = calendar.monthrange(year, month)[1]
    busy = sorted({
        event["date"] for event in db.events.values()
        if event["user_id"] == user_id and event["date"].year == year and event["date"].month == month
    })
    all_days = [date(year, month, day) for day in range(1, days_in_month + 1)]
    return {
        "user_id": user_id, "year": year, "month": month,
        "busy_days": busy,
        "free_days": [day for day in all_days if day not in busy],
    }
