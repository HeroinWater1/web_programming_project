# Assignment 7: DEFEND — Nurdaulet (point 5: trips and the budget only of the logged-in user; an admin sees everyone's)
"""Nurdaulet: /trips endpoints and a user's monthly budget."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import ERROR_RESPONSES
from app.models import User
from app.security import check_owner, get_current_user, own_user_id
from app.schemas.trips import BudgetOut, TripCreate, TripOut, TripQuoteOut, TripStatus, TripStatusUpdate
from app.services import trips as service

router = APIRouter(tags=["Trips and budget"], responses=ERROR_RESPONSES)


# Must be declared before /trips/{trip_id}, otherwise "quote" would be read as a trip id
@router.get("/trips/quote", response_model=TripQuoteOut, summary="Price a trip without saving it")
def quote_trip(params: Annotated[TripCreate, Query()], me: User = Depends(get_current_user), db: Session = Depends(get_db, scope="function")):
    check_owner(me, params.user_id)
    return service.quote_trip(db, params)


@router.post("/trips", response_model=TripOut, status_code=201, summary="Plan a trip (also adds it to the calendar)")
def create_trip(data: TripCreate, me: User = Depends(get_current_user), db: Session = Depends(get_db, scope="function")):
    check_owner(me, data.user_id)
    return service.create_trip(db, data)


@router.get("/trips", response_model=list[TripOut], summary="List trips")
def list_trips(user_id: int | None = None, status: TripStatus | None = None, me: User = Depends(get_current_user), db: Session = Depends(get_db, scope="function")):
    return service.list_trips(db, own_user_id(me, user_id), status)


@router.get("/trips/{trip_id}", response_model=TripOut, summary="Get one trip")
def get_trip(trip_id: int, me: User = Depends(get_current_user), db: Session = Depends(get_db, scope="function")):
    trip = service.get_trip(db, trip_id)
    check_owner(me, trip.user_id)
    return trip


@router.patch("/trips/{trip_id}", response_model=TripOut, summary="Complete or cancel a planned trip")
def update_trip_status(trip_id: int, data: TripStatusUpdate, me: User = Depends(get_current_user), db: Session = Depends(get_db, scope="function")):
    check_owner(me, service.get_trip(db, trip_id).user_id)
    return service.update_trip_status(db, trip_id, data)


@router.delete("/trips/{trip_id}", status_code=204, summary="Delete a trip and its calendar event")
def delete_trip(trip_id: int, me: User = Depends(get_current_user), db: Session = Depends(get_db, scope="function")):
    check_owner(me, service.get_trip(db, trip_id).user_id)
    service.delete_trip(db, trip_id)


@router.get("/users/{user_id}/budget", response_model=BudgetOut, summary="Monthly budget: spent, planned, left")
def budget(
    user_id: int,
    year: int = Query(ge=2020, le=2100, examples=[2026]),
    month: int = Query(ge=1, le=12, examples=[11]),
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db, scope="function"),
):
    check_owner(me, user_id)
    return service.budget_summary(db, user_id, year, month)
