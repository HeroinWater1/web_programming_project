# Assignment 6: SKIP — already defended in assignment 5; the only new thing is Depends(get_db, scope="function"): Nurdaulet explains it (point 6)
"""Sakhi: /events endpoints and the free days of a user."""

from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import ERROR_RESPONSES
from app.schemas.events import EventCreate, EventOut, EventType, EventUpdate, FreeDaysOut
from app.services import events as service

router = APIRouter(tags=["Events (calendar)"], responses=ERROR_RESPONSES)


@router.post("/events", response_model=EventOut, status_code=201, summary="Add an event to the calendar")
def create_event(data: EventCreate, db: Session = Depends(get_db, scope="function")):
    return service.create_event(db, data)


@router.get("/events", response_model=list[EventOut], summary="List events, with filters")
def list_events(
    user_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    event_type: EventType | None = Query(default=None, alias="type"),
    db: Session = Depends(get_db, scope="function"),
):
    return service.list_events(db, user_id, date_from, date_to, event_type)


@router.get("/events/{event_id}", response_model=EventOut, summary="Get one event")
def get_event(event_id: int, db: Session = Depends(get_db, scope="function")):
    return service.get_event(db, event_id)


@router.patch("/events/{event_id}", response_model=EventOut, summary="Move or rename an event")
def update_event(event_id: int, data: EventUpdate, db: Session = Depends(get_db, scope="function")):
    return service.update_event(db, event_id, data)


@router.delete("/events/{event_id}", status_code=204, summary="Delete an event")
def delete_event(event_id: int, db: Session = Depends(get_db, scope="function")):
    service.delete_event(db, event_id)


@router.get("/users/{user_id}/free-days", response_model=FreeDaysOut, summary="Days of a month without events")
def free_days(
    user_id: int,
    year: int = Query(ge=2020, le=2100, examples=[2026]),
    month: int = Query(ge=1, le=12, examples=[11]),
    db: Session = Depends(get_db, scope="function"),
):
    return service.free_days(db, user_id, year, month)
