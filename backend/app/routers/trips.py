"""Nurdaulet: /trips endpoints and a user's monthly budget."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.errors import ERROR_RESPONSES
from app.schemas.trips import BudgetOut, TripCreate, TripOut, TripQuoteOut, TripStatus, TripStatusUpdate
from app.services import trips as service

router = APIRouter(tags=["Trips and budget"], responses=ERROR_RESPONSES)


# Must be declared before /trips/{trip_id}, otherwise "quote" would be read as a trip id
@router.get("/trips/quote", response_model=TripQuoteOut, summary="Price a trip without saving it")
def quote_trip(params: Annotated[TripCreate, Query()]):
    return service.quote_trip(params)


@router.post("/trips", response_model=TripOut, status_code=201, summary="Plan a trip (also adds it to the calendar)")
def create_trip(data: TripCreate):
    return service.create_trip(data)


@router.get("/trips", response_model=list[TripOut], summary="List trips")
def list_trips(user_id: int | None = None, status: TripStatus | None = None):
    return service.list_trips(user_id, status)


@router.get("/trips/{trip_id}", response_model=TripOut, summary="Get one trip")
def get_trip(trip_id: int):
    return service.get_trip(trip_id)


@router.patch("/trips/{trip_id}", response_model=TripOut, summary="Complete or cancel a planned trip")
def update_trip_status(trip_id: int, data: TripStatusUpdate):
    return service.update_trip_status(trip_id, data)


@router.delete("/trips/{trip_id}", status_code=204, summary="Delete a trip and its calendar event")
def delete_trip(trip_id: int):
    service.delete_trip(trip_id)


@router.get("/users/{user_id}/budget", response_model=BudgetOut, summary="Monthly budget: spent, planned, left")
def budget(
    user_id: int,
    year: int = Query(ge=2020, le=2100, examples=[2026]),
    month: int = Query(ge=1, le=12, examples=[11]),
):
    return service.budget_summary(user_id, year, month)
