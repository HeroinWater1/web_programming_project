# Assignment 7: SKIP — automated tests aren't presented (the teacher checks in Swagger); just run them before the defense
"""Access rules. Demo accounts: Алия (user 1), Тимур (user 2), the admin (user 3).

Run from the backend folder:   python -m tests.test_security
"""

from datetime import timedelta

from app.utils import now_in_almaty
from tests.fresh_db import ADMIN, ALIYA, TIMUR, client, log_in_as, reset

TOMORROW = str(now_in_almaty().date() + timedelta(days=1))
PLACE = {"name": "Kinopark Esentai", "category": "cinema", "district": "Медеуский", "lat": 43.218, "lon": 76.928, "avg_check": 3000}


def setup_function():
    reset()
    log_in_as(None)


def aliyas_event() -> int:
    log_in_as(ALIYA)
    body = {"user_id": ALIYA, "title": "Пары", "date": TOMORROW, "start_time": "10:00", "end_time": "12:00", "type": "study"}
    return client.post("/events", json=body).json()["id"]


def test_without_token_401():
    for method, url in [("GET", "/events"), ("POST", "/events"), ("GET", "/trips"), ("GET", "/users/1"),
                        ("DELETE", "/users/1"), ("GET", "/users/1/favorites"), ("POST", "/places")]:
        response = client.request(method, url)
        assert response.status_code == 401, (method, url)
        assert response.json()["error"] == "unauthorized"


def test_reading_places_needs_no_login():
    assert client.get("/places").status_code == 200
    assert client.get("/places/1").status_code == 200
    assert client.get("/places/1/reviews").status_code == 200


def test_user_cannot_touch_another_users_event():
    event_id = aliyas_event()
    log_in_as(TIMUR)
    assert client.get(f"/events/{event_id}").status_code == 403
    assert client.patch(f"/events/{event_id}", json={"title": "Взлом"}).status_code == 403
    response = client.delete(f"/events/{event_id}")
    assert response.status_code == 403 and response.json()["error"] == "forbidden"
    # nor make one in her name
    body = {"user_id": ALIYA, "title": "Чужое", "date": TOMORROW, "type": "other"}
    assert client.post("/events", json=body).status_code == 403

    log_in_as(ALIYA)  # the owner still has it, unchanged
    assert client.get(f"/events/{event_id}").json()["title"] == "Пары"
    assert client.delete(f"/events/{event_id}").status_code == 204


def test_lists_show_only_your_own_data():
    aliyas_event()
    log_in_as(TIMUR)
    assert client.get("/events").json() == []                       # not Алия's event
    assert client.get("/events", params={"user_id": ALIYA}).status_code == 403
    assert client.get("/trips", params={"user_id": ALIYA}).status_code == 403
    log_in_as(ADMIN)
    assert len(client.get("/events").json()) == 1                   # the admin sees everyone's


def test_profile_budget_favorites_only_your_own():
    log_in_as(TIMUR)
    assert client.get(f"/users/{TIMUR}").status_code == 200
    for method, url in [("GET", f"/users/{ALIYA}"), ("PATCH", f"/users/{ALIYA}"), ("DELETE", f"/users/{ALIYA}"),
                        ("GET", f"/users/{ALIYA}/favorites"), ("POST", f"/users/{ALIYA}/favorites/3"),
                        ("GET", f"/users/{ALIYA}/budget?year=2026&month=11"),
                        ("GET", f"/users/{ALIYA}/free-days?year=2026&month=11")]:
        assert client.request(method, url, json={} if method == "PATCH" else None).status_code == 403, (method, url)
    log_in_as(ALIYA)
    assert client.get(f"/users/{ALIYA}").status_code == 200  # Алия still exists


def test_only_admin_lists_and_adds_users():
    user = {"name": "Новый", "email": "new@mail.kz", "home_lat": 43.24, "home_lon": 76.9, "monthly_budget": 0}
    log_in_as(ALIYA)
    assert client.get("/users").status_code == 403
    assert client.post("/users", json=user).status_code == 403
    log_in_as(ADMIN)
    assert len(client.get("/users").json()) == 3
    assert client.post("/users", json=user).status_code == 201
    assert client.patch(f"/users/{ALIYA}", json={"monthly_budget": 1}).status_code == 200  # an admin may change anyone


def test_only_admin_changes_places():
    log_in_as(ALIYA)
    assert client.post("/places", json=PLACE).status_code == 403
    assert client.patch("/places/1", json={"avg_check": 1}).status_code == 403
    assert client.delete("/places/8").status_code == 403
    log_in_as(ADMIN)
    place_id = client.post("/places", json=PLACE).json()["id"]
    assert client.patch(f"/places/{place_id}", json={"avg_check": 3500}).status_code == 200
    assert client.delete(f"/places/{place_id}").status_code == 204


def test_reviews_only_your_own_admin_may_delete_any():
    log_in_as(TIMUR)
    assert client.post("/places/3/reviews", json={"user_id": ALIYA, "rating": 1, "text": "От имени Алии"}).status_code == 403
    review_id = client.post("/places/3/reviews", json={"user_id": TIMUR, "rating": 4, "text": "Хорошо"}).json()["id"]
    log_in_as(ALIYA)
    assert client.delete(f"/places/3/reviews/{review_id}").status_code == 403
    log_in_as(ADMIN)
    assert client.delete(f"/places/3/reviews/{review_id}").status_code == 204


def test_trips_only_your_own():
    log_in_as(ALIYA)
    trip = client.post("/trips", json={"user_id": ALIYA, "place_id": 1, "date": TOMORROW, "start_time": "15:00", "transport": "bus"})
    assert trip.status_code == 201
    log_in_as(TIMUR)
    assert client.post("/trips", json={"user_id": ALIYA, "place_id": 1, "date": TOMORROW, "start_time": "18:00", "transport": "bus"}).status_code == 403
    assert client.get(f"/trips/{trip.json()['id']}").status_code == 403
    assert client.patch(f"/trips/{trip.json()['id']}", json={"status": "cancelled"}).status_code == 403
    assert client.delete(f"/trips/{trip.json()['id']}").status_code == 403


if __name__ == "__main__":
    tests = [function for name, function in list(globals().items()) if name.startswith("test_")]
    for test in tests:
        setup_function()
        test()
        print("ok ", test.__name__)
    print(f"\nAll {len(tests)} tests passed")
