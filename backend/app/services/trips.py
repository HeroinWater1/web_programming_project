# Assignment 6: DEFEND — Nurdaulet: only create_trip (flush, then rollback of the whole request if the event fails). The rest: SKIP — already defended in assignment 5; only the storage changed (dicts → database session db)
"""Nurdaulet: trip price (distance, rush hour, weather), monthly budget, and the trip workflow.

Planning a trip touches three resources: it checks the user's budget, reads the place,
and creates a calendar event, so the trip can't overlap the user's other plans.
"""

import json
from datetime import date, time
from pathlib import Path

from sqlalchemy import extract, select
from sqlalchemy.orm import Session

from app.errors import BusinessRuleError, ConflictError, NotFoundError
from app.models import Place, Trip, User
from app.schemas.events import EventCreate, EventType
from app.schemas.trips import TripCreate, TripStatus, TripStatusUpdate, Transport, Weather
from app.services.events import create_event
from app.services.places import get_place
from app.services.users import get_user
from app.utils import add_minutes, distance_km, is_in_past, now_in_almaty

# Prices, speeds and rush hours (settings, not stored data)
TRAFFIC = json.loads((Path(__file__).resolve().parents[3] / "data" / "traffic.json").read_text(encoding="utf-8"))

ROAD_FACTOR = 1.3          # roads are about 30% longer than a straight line
MAX_WALK_KM = 3
MIN_TAXI_FARE = 600        # тг
HOURS_AT_PLACE = 2         # how long the calendar is blocked at the place
LATEST_START = time(21, 0) # so the whole trip fits into the same day


def traffic_at(day: date, start: time) -> tuple[float, str]:
    """Traffic multiplier and its label for this day and hour (data/traffic.json)."""
    hour = start.hour
    if day.weekday() >= 5:  # Saturday or Sunday
        if 11 <= hour < 20:
            return 1.3, "Выходные — умеренный трафик"
        return 1.0, "Выходные — дороги свободны"
    periods = [*TRAFFIC["peak_hours"].values(), *TRAFFIC["free_hours"].values()]
    for period in periods:
        if period["start"] <= hour < period["end"]:
            return period["multiplier"], period["label"]
    return 1.0, "Ночь — дороги свободны"


def calculate_trip(user: User, place: Place, day: date, start: time, transport: Transport, weather: Weather) -> dict:
    prices = TRAFFIC
    km = round(distance_km(user.home_lat, user.home_lon, place.lat, place.lon) * ROAD_FACTOR, 1)
    multiplier, traffic_label = traffic_at(day, start)
    rush_hour = multiplier > 1.5

    if transport == Transport.taxi:
        weather_multiplier = prices["weather_multipliers"][weather.value]
        # bad weather adds only half of its multiplier, otherwise rain would double the price
        price = km * prices["taxi_base_rate_per_km"] * multiplier * (1 + (weather_multiplier - 1) * 0.5)
        one_way = max(MIN_TAXI_FARE, round(price / 100) * 100)
        speed = prices["car_speed_peak_kmh"] if rush_hour else prices["car_speed_free_kmh"]
    elif transport == Transport.bus:
        one_way = prices["bus_flat_rate"]
        speed = prices["bus_speed_peak_kmh"] if rush_hour else prices["bus_speed_free_kmh"]
    else:
        if km > MAX_WALK_KM:
            raise BusinessRuleError(f"{km} km is too far to walk (max {MAX_WALK_KM} km). Choose bus or taxi.")
        one_way = 0
        speed = prices["walk_speed_kmh"]

    transport_cost = one_way * 2  # there and back
    return {
        "distance_km": km,
        "travel_minutes": max(1, round(km / speed * 60)),
        "traffic": traffic_label,
        "traffic_multiplier": multiplier,
        "transport_cost": transport_cost,
        "avg_check": place.avg_check,
        "total_cost": transport_cost + place.avg_check,
    }


def budget_summary(db: Session, user_id: int, year: int, month: int) -> dict:
    user = get_user(db, user_id)
    month_trips = db.scalars(select(Trip).where(
        Trip.user_id == user_id, extract("year", Trip.date) == year, extract("month", Trip.date) == month,
    )).all()
    spent = sum(trip.total_cost for trip in month_trips if trip.status == TripStatus.completed)
    planned = sum(trip.total_cost for trip in month_trips if trip.status == TripStatus.planned)
    return {
        "user_id": user_id, "year": year, "month": month,
        "monthly_budget": user.monthly_budget,
        "spent": spent,
        "planned": planned,
        "left": user.monthly_budget - spent - planned,
        "trips_count": len([trip for trip in month_trips if trip.status != TripStatus.cancelled]),
    }


def quote_trip(db: Session, data: TripCreate) -> dict:
    """Price and budget check without saving anything."""
    user = get_user(db, data.user_id)
    place = get_place(db, data.place_id)
    cost = calculate_trip(user, place, data.date, data.start_time, data.transport, data.weather)
    left = budget_summary(db, user.id, data.date.year, data.date.month)["left"]
    return {**cost, "budget_left_before": left, "fits_budget": cost["total_cost"] <= left}


def get_trip(db: Session, trip_id: int) -> Trip:
    trip = db.get(Trip, trip_id)
    if trip is None:
        raise NotFoundError(f"Trip {trip_id} not found")
    return trip


def list_trips(db: Session, user_id: int | None = None, status: TripStatus | None = None) -> list[Trip]:
    query = select(Trip).order_by(Trip.date, Trip.start_time)
    if user_id is not None:
        get_user(db, user_id)
        query = query.where(Trip.user_id == user_id)
    if status is not None:
        query = query.where(Trip.status == status)
    return list(db.scalars(query))


def create_trip(db: Session, data: TripCreate) -> Trip:
    if is_in_past(data.date, data.start_time):
        raise BusinessRuleError("Trips can only be planned from now on")
    if data.start_time > LATEST_START:
        raise BusinessRuleError(f"Trips must start by {LATEST_START:%H:%M}, so you get home the same day")

    quote = quote_trip(db, data)  # also gives 404 for an unknown user or place
    if not quote["fits_budget"]:
        raise BusinessRuleError(
            f"The trip costs {quote['total_cost']} тг, but only {quote['budget_left_before']} тг is left "
            f"in the budget for {data.date:%m.%Y}. Choose a cheaper transport or place."
        )

    trip = Trip(
        **data.model_dump(),
        status=TripStatus.planned,
        distance_km=quote["distance_km"],
        travel_minutes=quote["travel_minutes"],
        transport_cost=quote["transport_cost"],
        avg_check=quote["avg_check"],
        total_cost=quote["total_cost"],
    )
    db.add(trip)
    db.flush()  # the trip gets its id first, so its calendar event can point to it

    # The trip blocks the calendar: way there + time at the place + way back.
    # create_event checks for overlaps; if it clashes, the whole request is undone, trip included.
    trip.event = create_event(
        db,
        EventCreate(
            user_id=data.user_id,
            title=f"Поездка: {trip.place.name}",
            date=data.date,
            start_time=data.start_time,
            end_time=add_minutes(data.start_time, quote["travel_minutes"] * 2 + HOURS_AT_PLACE * 60),
            type=EventType.trip,
        ),
        trip_id=trip.id,
    )
    return trip


def update_trip_status(db: Session, trip_id: int, data: TripStatusUpdate) -> Trip:
    """planned → completed or cancelled. Finished trips never change again."""
    trip = get_trip(db, trip_id)
    if trip.status != TripStatus.planned:
        raise ConflictError(f"Trip {trip_id} is already {TripStatus(trip.status).value}; only planned trips can change")
    if data.status == TripStatus.planned:
        raise ConflictError(f"Trip {trip_id} is already planned")
    if data.status == TripStatus.completed and trip.date > now_in_almaty().date():
        raise BusinessRuleError("A trip can be completed only on its day or later")

    if data.status == TripStatus.cancelled:
        trip.event = None  # free the time in the calendar (the event is deleted)
    trip.status = data.status
    db.flush()
    return trip


def delete_trip(db: Session, trip_id: int) -> None:
    db.delete(get_trip(db, trip_id))  # its calendar event goes with it
    db.flush()
