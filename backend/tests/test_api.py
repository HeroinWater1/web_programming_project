# Assignment 6: DEFEND only these — Nurdaulet: test_failed_trip_leaves_no_trip, test_failed_save_is_not_reported_as_success; Sakhi: test_integrity_error_is_409; Akzhol: test_data_survives_a_new_session. The rest: SKIP — already defended in assignment 5
"""Tests for all three workflows: successful requests, invalid input and business rule errors.

Run from the backend folder:   python -m tests.test_api     (or: pytest, if installed)
Each test starts from a fresh test database with the demo data (tests/fresh_db.py).
"""

from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Event, Review, Trip, favorites
from app.services import places as places_service
from app.utils import now_in_almaty
from tests.fresh_db import client, reset, session

TODAY = now_in_almaty().date()
TOMORROW = str(TODAY + timedelta(days=1))
NEXT_WEEK = str(TODAY + timedelta(days=7))
YESTERDAY = str(TODAY - timedelta(days=1))


def setup_function():
    """pytest calls this before every test; the runner at the bottom does too."""
    reset()


def new_event(**changes):
    body = {"user_id": 1, "title": "Пары", "date": TOMORROW, "start_time": "10:00", "end_time": "12:00", "type": "study"}
    return client.post("/events", json={**body, **changes})


def new_trip(**changes):
    body = {"user_id": 1, "place_id": 1, "date": TOMORROW, "start_time": "15:00", "transport": "bus"}
    return client.post("/trips", json={**body, **changes})


# ---------- Sakhi: users ----------

def test_user_crud_and_unique_email():
    response = client.post("/users", json={"name": "Дана", "email": "Dana@Mail.kz", "home_lat": 43.24, "home_lon": 76.9, "monthly_budget": 20000})
    assert response.status_code == 201
    user = response.json()
    assert user["email"] == "dana@mail.kz"  # stored in lower case

    same_email = client.post("/users", json={"name": "Другая", "email": "DANA@mail.kz", "home_lat": 43.24, "home_lon": 76.9, "monthly_budget": 0})
    assert same_email.status_code == 409

    assert client.patch(f"/users/{user['id']}", json={"monthly_budget": 5000}).json()["monthly_budget"] == 5000
    assert client.patch(f"/users/{user['id']}", json={"email": "aliya@mail.kz"}).status_code == 409
    assert client.delete(f"/users/{user['id']}").status_code == 204
    assert client.get(f"/users/{user['id']}").status_code == 404


def test_user_validation():
    bad = {"name": "А", "email": "not-an-email", "home_lat": 51.1, "home_lon": 76.9, "monthly_budget": -5}
    response = client.post("/users", json=bad)
    assert response.status_code == 422
    wrong_fields = {error["loc"][-1] for error in response.json()["detail"]}
    assert wrong_fields == {"name", "email", "home_lat", "monthly_budget"}


def test_delete_user_with_planned_trip_is_refused_then_cascades():
    trip = new_trip().json()
    response = client.delete("/users/1")
    assert response.status_code == 409
    assert response.json()["error"] == "conflict"

    client.patch(f"/trips/{trip['id']}", json={"status": "cancelled"})
    assert client.delete("/users/1").status_code == 204
    # nothing points to the deleted user any more
    with session() as db:
        assert db.scalars(select(Review).where(Review.user_id == 1)).all() == []
        assert db.execute(select(favorites).where(favorites.c.user_id == 1)).all() == []
    assert client.get("/places/2").json()["reviews_count"] == 0


# ---------- Sakhi: events ----------

def test_event_rules():
    assert new_event().status_code == 201
    past = new_event(date=YESTERDAY)
    assert past.status_code == 400 and past.json()["error"] == "business_rule"
    assert new_event(start_time="11:00", end_time="13:00").status_code == 409  # overlaps 10:00–12:00
    assert new_event(start_time="12:00", end_time="13:00").status_code == 201  # touching is fine
    assert new_event(start_time="12:00", end_time="11:00").status_code == 422  # end before start
    assert new_event(end_time=None).status_code == 422                        # only one time
    assert new_event(start_time=None, end_time=None, title="Весь день").status_code == 201
    assert new_event(user_id=99).status_code == 404


def test_event_filters_update_delete():
    first = new_event().json()
    new_event(date=NEXT_WEEK, type="work", title="Смена")

    assert len(client.get("/events", params={"user_id": 1}).json()) == 2
    assert len(client.get("/events", params={"user_id": 1, "type": "work"}).json()) == 1
    assert len(client.get("/events", params={"date_from": NEXT_WEEK}).json()) == 1
    assert client.get("/events", params={"date_from": NEXT_WEEK, "date_to": TOMORROW}).status_code == 400
    assert client.get("/events", params={"user_id": 99}).status_code == 404

    moved = client.patch(f"/events/{first['id']}", json={"start_time": "16:00", "end_time": "17:00"})
    assert moved.status_code == 200 and moved.json()["start_time"] == "16:00:00"
    assert client.patch(f"/events/{first['id']}", json={"date": YESTERDAY}).status_code == 400
    assert client.patch(f"/events/{first['id']}", json={"end_time": None}).status_code == 400

    assert client.delete(f"/events/{first['id']}").status_code == 204
    assert client.get(f"/events/{first['id']}").status_code == 404


def test_free_days():
    new_event()
    tomorrow = TODAY + timedelta(days=1)
    response = client.get("/users/1/free-days", params={"year": tomorrow.year, "month": tomorrow.month}).json()
    assert response["busy_days"] == [str(tomorrow)]
    assert str(tomorrow) not in response["free_days"]
    assert client.get("/users/1/free-days", params={"year": 2026, "month": 13}).status_code == 422


# ---------- Akzhol: places, reviews, favorites ----------

def test_place_search_and_sorting():
    by_rating = client.get("/places").json()
    assert by_rating[0]["rating"] == 5.0  # Медеу: one review of 5
    assert by_rating[1]["rating"] == 4.5  # Парк Горького: 5 and 4

    cheap_parks = client.get("/places", params={"category": "park", "max_check": 0}).json()
    assert {place["name"] for place in cheap_parks} == {"Парк Горького", "Парк Первого Президента"}

    by_price = client.get("/places", params={"sort_by": "price"}).json()
    assert [place["avg_check"] for place in by_price] == sorted(place["avg_check"] for place in by_price)

    near = client.get("/places", params={"sort_by": "distance", "near_lat": 43.2567, "near_lon": 76.9286}).json()
    assert near[0]["name"] == "Парк Горького" and near[0]["distance_km"] == 0.0
    assert client.get("/places", params={"sort_by": "distance"}).status_code == 400
    assert client.get("/places", params={"near_lat": 43.25}).status_code == 400
    assert client.get("/places", params={"category": "zoo"}).status_code == 422


def test_place_crud():
    body = {"name": "Kinopark Esentai", "category": "cinema", "district": "Медеуский", "lat": 43.218, "lon": 76.928, "avg_check": 3000}
    created = client.post("/places", json=body)
    assert created.status_code == 201 and created.json()["rating"] is None
    assert client.post("/places", json={**body, "name": "kinopark esentai"}).status_code == 409
    assert client.post("/places", json={**body, "lat": 55.75}).status_code == 422  # Moscow is not in Almaty
    place_id = created.json()["id"]
    assert client.patch(f"/places/{place_id}", json={"avg_check": 3500}).json()["avg_check"] == 3500
    assert client.delete(f"/places/{place_id}").status_code == 204
    assert client.get(f"/places/{place_id}").status_code == 404


def test_reviews_update_rating():
    review = client.post("/places/3/reviews", json={"user_id": 2, "rating": 4, "text": "Дорого, но красиво"})
    assert review.status_code == 201
    assert client.post("/places/3/reviews", json={"user_id": 2, "rating": 5}).status_code == 409  # once per user
    assert client.post("/places/3/reviews", json={"user_id": 1, "rating": 6}).status_code == 422
    client.post("/places/3/reviews", json={"user_id": 1, "rating": 1})
    assert client.get("/places/3").json()["rating"] == 2.5

    review_id = review.json()["id"]
    assert client.delete(f"/places/1/reviews/{review_id}").status_code == 404  # wrong place
    assert client.delete(f"/places/3/reviews/{review_id}").status_code == 204
    assert client.get("/places/3").json()["rating"] == 1.0


def test_favorites():
    assert [place["id"] for place in client.get("/users/1/favorites").json()] == [2]
    assert client.post("/users/1/favorites/5").status_code == 201
    assert client.post("/users/1/favorites/5").status_code == 409
    assert client.post("/users/1/favorites/99").status_code == 404
    assert client.delete("/users/1/favorites/5").status_code == 204
    assert client.delete("/users/1/favorites/5").status_code == 404


def test_place_with_trips_cannot_be_deleted():
    new_trip(place_id=4)
    assert client.delete("/places/4").status_code == 409


# ---------- Nurdaulet: trips and budget ----------

def test_quote():
    params = {"user_id": 1, "place_id": 2, "date": TOMORROW, "start_time": "15:00", "transport": "taxi"}
    quote = client.get("/trips/quote", params=params)
    assert quote.status_code == 200
    body = quote.json()
    assert body["total_cost"] == body["transport_cost"] + body["avg_check"]
    assert body["transport_cost"] % 200 == 0  # one way rounded to 100, times 2

    rainy = client.get("/trips/quote", params={**params, "weather": "rain"}).json()
    assert rainy["transport_cost"] > body["transport_cost"]

    walk = client.get("/trips/quote", params={**params, "transport": "walk"})
    assert walk.status_code == 400 and "too far to walk" in walk.json()["message"]
    assert client.get("/trips/quote", params={**params, "transport": "plane"}).status_code == 422


def test_trip_creates_calendar_event():
    response = new_trip()
    assert response.status_code == 201
    trip = response.json()
    event = client.get(f"/events/{trip['event_id']}").json()
    assert event["type"] == "trip" and event["trip_id"] == trip["id"]

    # the event belongs to the trip
    assert client.delete(f"/events/{event['id']}").status_code == 409
    assert client.patch(f"/events/{event['id']}", json={"title": "x"}).status_code == 409
    # the calendar is busy at that time, so a second trip or event clashes
    assert new_trip(place_id=2).status_code == 409
    assert new_event(start_time="15:30", end_time="16:00").status_code == 409


def test_trip_rules():
    assert new_trip(date=YESTERDAY).status_code == 400
    assert new_trip(start_time="22:00").status_code == 400
    assert new_trip(place_id=99).status_code == 404
    assert new_trip(transport="walk", place_id=2).status_code == 400  # Медеу is far


def test_budget():
    client.patch("/users/2", json={"monthly_budget": 3000})
    expensive = new_trip(user_id=2, place_id=8, transport="taxi")  # restaurant: 5000 тг check
    assert expensive.status_code == 400 and "budget" in expensive.json()["message"]
    with session() as db:
        assert db.scalar(select(func.count()).select_from(Event)) == 0  # nothing was saved

    cheap = new_trip(user_id=2, place_id=1, transport="bus").json()
    tomorrow = TODAY + timedelta(days=1)
    budget = client.get("/users/2/budget", params={"year": tomorrow.year, "month": tomorrow.month}).json()
    assert budget["planned"] == cheap["total_cost"] and budget["left"] == 3000 - cheap["total_cost"]


def test_trip_status_flow():
    trip = new_trip().json()
    assert client.patch(f"/trips/{trip['id']}", json={"status": "completed"}).status_code == 400  # it's tomorrow
    assert client.patch(f"/trips/{trip['id']}", json={"status": "planned"}).status_code == 409
    assert client.patch(f"/trips/{trip['id']}", json={"status": "lost"}).status_code == 422

    cancelled = client.patch(f"/trips/{trip['id']}", json={"status": "cancelled"})
    assert cancelled.status_code == 200 and cancelled.json()["event_id"] is None
    assert client.get(f"/events/{trip['event_id']}").status_code == 404  # time is free again
    assert client.patch(f"/trips/{trip['id']}", json={"status": "completed"}).status_code == 409

    second = new_trip().json()
    with session() as db:  # pretend the day has come
        db.get(Trip, second["id"]).date = TODAY
        db.commit()
    assert client.patch(f"/trips/{second['id']}", json={"status": "completed"}).json()["status"] == "completed"
    assert len(client.get("/trips", params={"user_id": 1, "status": "completed"}).json()) == 1

    assert client.delete(f"/trips/{second['id']}").status_code == 204
    assert client.get(f"/trips/{second['id']}").status_code == 404


# ---------- The database ----------

PLACE_BODY = {"name": "Kinopark Esentai", "category": "cinema", "district": "Медеуский", "lat": 43.218, "lon": 76.928, "avg_check": 3000}


def test_failed_trip_leaves_no_trip():
    new_event(start_time="15:30", end_time="16:00")
    assert new_trip().status_code == 409  # its calendar event would overlap
    assert client.get("/trips", params={"user_id": 1}).json() == []  # the trip was undone too


def test_integrity_error_is_409():
    original = places_service._check_name_free
    places_service._check_name_free = lambda *args, **kwargs: None  # let the duplicate reach the database
    try:
        response = client.post("/places", json={**PLACE_BODY, "name": "Медеу"})
        assert response.status_code == 409
        assert response.json() == {"error": "conflict", "message": "This change conflicts with existing data"}
    finally:
        places_service._check_name_free = original


def test_failed_save_is_not_reported_as_success():
    """The save (commit) must happen before the answer is sent: if it fails, the client must not get 201."""
    original_commit = Session.commit

    def failing_commit(self):
        raise IntegrityError("COMMIT", {}, Exception("the database refused the change"))

    Session.commit = failing_commit
    try:
        response = new_event()
    finally:
        Session.commit = original_commit
    assert response.status_code == 409 and response.json()["error"] == "conflict"
    assert client.get("/events", params={"user_id": 1}).json() == []  # nothing was saved


def test_data_survives_a_new_session():
    trip = new_trip().json()
    with session() as db:  # a new session is what a restarted backend sees
        saved = db.get(Trip, trip["id"])
        assert saved.event is not None and saved.place.name == "Парк Горького"


if __name__ == "__main__":
    tests = [function for name, function in list(globals().items()) if name.startswith("test_")]
    for test in tests:
        setup_function()
        test()
        print("ok ", test.__name__)
    print(f"\nAll {len(tests)} tests passed")
