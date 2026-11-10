"""Nurdaulet: trip price (distance, rush hour, weather), monthly budget, and the trip workflow.

Planning a trip touches three resources: it checks the user's budget, reads the place,
and creates a calendar event, so the trip can't overlap the user's other plans.
"""

from datetime import date, time

from app import database as db
from app.errors import BusinessRuleError, ConflictError, NotFoundError
from app.schemas.events import EventCreate, EventType
from app.schemas.trips import TripCreate, TripStatus, TripStatusUpdate, Transport, Weather
from app.services.events import create_event
from app.services.places import get_place
from app.services.users import get_user
from app.utils import add_minutes, distance_km, is_in_past, now_in_almaty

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
    periods = [*db.traffic["peak_hours"].values(), *db.traffic["free_hours"].values()]
    for period in periods:
        if period["start"] <= hour < period["end"]:
            return period["multiplier"], period["label"]
    return 1.0, "Ночь — дороги свободны"


def calculate_trip(user: dict, place: dict, day: date, start: time, transport: Transport, weather: Weather) -> dict:
    prices = db.traffic
    km = round(distance_km(user["home_lat"], user["home_lon"], place["lat"], place["lon"]) * ROAD_FACTOR, 1)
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
        "avg_check": place["avg_check"],
        "total_cost": transport_cost + place["avg_check"],
    }


def budget_summary(user_id: int, year: int, month: int) -> dict:
    user = get_user(user_id)
    month_trips = [
        trip for trip in db.trips.values()
        if trip["user_id"] == user_id and trip["date"].year == year and trip["date"].month == month
    ]
    spent = sum(trip["total_cost"] for trip in month_trips if trip["status"] == TripStatus.completed)
    planned = sum(trip["total_cost"] for trip in month_trips if trip["status"] == TripStatus.planned)
    return {
        "user_id": user_id, "year": year, "month": month,
        "monthly_budget": user["monthly_budget"],
        "spent": spent,
        "planned": planned,
        "left": user["monthly_budget"] - spent - planned,
        "trips_count": len([trip for trip in month_trips if trip["status"] != TripStatus.cancelled]),
    }


def quote_trip(data: TripCreate) -> dict:
    """Price and budget check without saving anything."""
    user = get_user(data.user_id)
    place = get_place(data.place_id)
    cost = calculate_trip(user, place, data.date, data.start_time, data.transport, data.weather)
    left = budget_summary(user["id"], data.date.year, data.date.month)["left"]
    return {**cost, "budget_left_before": left, "fits_budget": cost["total_cost"] <= left}


def get_trip(trip_id: int) -> dict:
    trip = db.trips.get(trip_id)
    if trip is None:
        raise NotFoundError(f"Trip {trip_id} not found")
    return trip


def list_trips(user_id: int | None = None, status: TripStatus | None = None) -> list[dict]:
    if user_id is not None:
        get_user(user_id)
    result = [
        trip for trip in db.trips.values()
        if (user_id is None or trip["user_id"] == user_id) and (status is None or trip["status"] == status)
    ]
    return sorted(result, key=lambda trip: (trip["date"], trip["start_time"]))


def create_trip(data: TripCreate) -> dict:
    if is_in_past(data.date, data.start_time):
        raise BusinessRuleError("Trips can only be planned from now on")
    if data.start_time > LATEST_START:
        raise BusinessRuleError(f"Trips must start by {LATEST_START:%H:%M}, so you get home the same day")

    quote = quote_trip(data)  # also gives 404 for an unknown user or place
    if not quote["fits_budget"]:
        raise BusinessRuleError(
            f"The trip costs {quote['total_cost']} тг, but only {quote['budget_left_before']} тг is left "
            f"in the budget for {data.date:%m.%Y}. Choose a cheaper transport or place."
        )

    place = db.places[data.place_id]
    trip_id = db.next_id("trips")
    # The trip blocks the calendar: way there + time at the place + way back.
    # create_event checks for overlaps, so a clash stops the trip before anything is saved.
    event = create_event(
        EventCreate(
            user_id=data.user_id,
            title=f"Поездка: {place['name']}",
            date=data.date,
            start_time=data.start_time,
            end_time=add_minutes(data.start_time, quote["travel_minutes"] * 2 + HOURS_AT_PLACE * 60),
            type=EventType.trip,
        ),
        trip_id=trip_id,
    )

    trip = {
        "id": trip_id,
        **data.model_dump(),
        "place_name": place["name"],
        "status": TripStatus.planned,
        "distance_km": quote["distance_km"],
        "travel_minutes": quote["travel_minutes"],
        "transport_cost": quote["transport_cost"],
        "avg_check": quote["avg_check"],
        "total_cost": quote["total_cost"],
        "event_id": event["id"],
    }
    db.trips[trip_id] = trip
    return trip


def update_trip_status(trip_id: int, data: TripStatusUpdate) -> dict:
    """planned → completed or cancelled. Finished trips never change again."""
    trip = get_trip(trip_id)
    if trip["status"] != TripStatus.planned:
        raise ConflictError(f"Trip {trip_id} is already {TripStatus(trip['status']).value}; only planned trips can change")
    if data.status == TripStatus.planned:
        raise ConflictError(f"Trip {trip_id} is already planned")
    if data.status == TripStatus.completed and trip["date"] > now_in_almaty().date():
        raise BusinessRuleError("A trip can be completed only on its day or later")

    if data.status == TripStatus.cancelled:
        db.events.pop(trip["event_id"], None)  # free the time in the calendar
        trip["event_id"] = None
    trip["status"] = data.status
    return trip


def delete_trip(trip_id: int) -> None:
    trip = get_trip(trip_id)
    db.events.pop(trip["event_id"], None)
    del db.trips[trip_id]
