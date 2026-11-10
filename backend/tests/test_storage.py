"""Storage: the data is saved to a JSON file and loaded back, which is what a server restart does.

Run from the backend folder:   python -m tests.test_storage
"""

import tempfile
from datetime import timedelta
from pathlib import Path

from app import database as db

# Point the database at a temp file BEFORE the app starts, so tests never touch the real data/db.json
db.DB_FILE = Path(tempfile.gettempdir()) / "almatyhelper-test-db.json"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.utils import now_in_almaty  # noqa: E402

client = TestClient(app)
TOMORROW_DATE = now_in_almaty().date() + timedelta(days=1)
TOMORROW = str(TOMORROW_DATE)


def setup_function():
    db.seed()


def test_start_creates_the_file_from_demo_data():
    db.DB_FILE.unlink(missing_ok=True)
    db.start()
    assert db.DB_FILE.exists()
    assert len(db.users) == 2 and len(db.places) == 8


def test_data_survives_restart():
    event = {"user_id": 1, "title": "Пары", "date": TOMORROW, "start_time": "10:00", "end_time": "12:00"}
    assert client.post("/events", json=event).status_code == 201
    trip = client.post("/trips", json={"user_id": 1, "place_id": 1, "date": TOMORROW, "start_time": "15:00", "transport": "bus"}).json()

    db.load()  # what a restart does: everything comes back from the file

    assert len(client.get("/events", params={"user_id": 1, "date_from": TOMORROW}).json()) == 2
    budget = client.get("/users/1/budget", params={"year": TOMORROW_DATE.year, "month": TOMORROW_DATE.month}).json()
    assert budget["planned"] == trip["total_cost"]
    assert client.patch(f"/trips/{trip['id']}", json={"status": "cancelled"}).status_code == 200
    assert client.patch(f"/trips/{trip['id']}", json={"status": "cancelled"}).status_code == 409  # status is a plain string now
    assert client.get("/users/1/favorites").json()[0]["id"] == 2  # favorites set came back
    # ids continue after the loaded ones instead of starting again from 1
    assert client.post("/events", json={**event, "start_time": "18:00", "end_time": "19:00"}).json()["id"] == 3


if __name__ == "__main__":
    tests = [function for name, function in list(globals().items()) if name.startswith("test_")]
    for test in tests:
        setup_function()
        test()
        print("ok ", test.__name__)
    print(f"\nAll {len(tests)} tests passed")
