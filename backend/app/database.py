"""Storage: plain Python dicts in memory, saved to data/db.json so nothing is lost on restart.

Each table is {id: record}. Records are dicts, so services read and change them like record["name"].
start() loads the file when the app starts (or creates it from the demo data),
and main.py calls save() after every request that changes something.
"""

import json
from datetime import date, datetime, time
from pathlib import Path

from app.utils import hash_password

# The same data folder the website uses
DATA_DIR = Path(__file__).resolve().parents[2] / "data"
DB_FILE = DATA_DIR / "db.json"

users: dict[int, dict] = {}
events: dict[int, dict] = {}
places: dict[int, dict] = {}
reviews: dict[int, dict] = {}
trips: dict[int, dict] = {}
favorites: set[tuple[int, int]] = set()  # pairs (user_id, place_id)
sessions: dict[str, int] = {}  # login token (in the "session" cookie) → user_id; not saved, so a restart logs everyone out

DEMO_PASSWORD = "almaty2026"  # both demo users log in with it

# Prices, speeds and rush hours for trip calculations
traffic: dict = json.loads((DATA_DIR / "traffic.json").read_text(encoding="utf-8"))

_last_ids: dict[str, int] = {}

TABLES = {"users": users, "events": events, "places": places, "reviews": reviews, "trips": trips}

# JSON keeps dates and times as text; these fields are turned back into Python types on load
TYPED_FIELDS = {
    "events": {"date": date.fromisoformat, "start_time": time.fromisoformat, "end_time": time.fromisoformat},
    "trips": {"date": date.fromisoformat, "start_time": time.fromisoformat},
    "reviews": {"created_at": datetime.fromisoformat},
}


def save() -> None:
    """Write every table to data/db.json (default=str turns dates and times into text)."""
    data = {name: list(table.values()) for name, table in TABLES.items()}
    data["favorites"] = sorted(favorites)
    DB_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def load() -> None:
    """Read data/db.json back into the tables."""
    data = json.loads(DB_FILE.read_text(encoding="utf-8"))
    for name, table in TABLES.items():
        table.clear()
        for record in data[name]:
            for field, parse in TYPED_FIELDS.get(name, {}).items():
                if record[field] is not None:
                    record[field] = parse(record[field])
            table[record["id"]] = record
        _last_ids[name] = max(table, default=0)  # new ids continue after the loaded ones
    favorites.clear()
    favorites.update(tuple(pair) for pair in data["favorites"])


def start() -> None:
    """Called once when the app starts: load the file, or create it from the demo data on first start."""
    if DB_FILE.exists():
        load()
    else:
        seed()
        save()


def next_id(table: str) -> int:
    """1, 2, 3... separately for each table, like an auto-increment column."""
    _last_ids[table] = _last_ids.get(table, 0) + 1
    return _last_ids[table]


# Categories in locations.json are in Russian; the API uses English values
CATEGORY_FROM_RU = {
    "парк": "park",
    "природа": "nature",
    "горы": "mountains",
    "ТРЦ": "mall",
    "улица": "street",
    "спорт": "sport",
    "рестораны": "restaurant",
}


def seed() -> None:
    """Clear everything and load demo data. Called on start and before each test."""
    for table in (users, events, places, reviews, trips, favorites, sessions):
        table.clear()
    _last_ids.clear()

    for user in [
        {"name": "Алия", "email": "aliya@mail.kz", "home_lat": 43.2421, "home_lon": 76.9461, "monthly_budget": 30000},
        {"name": "Тимур", "email": "timur@mail.kz", "home_lat": 43.2267, "home_lon": 76.8573, "monthly_budget": 10000},
    ]:
        user_id = next_id("users")
        users[user_id] = {"id": user_id, **user, "password_hash": hash_password(DEMO_PASSWORD)}

    locations = json.loads((DATA_DIR / "locations.json").read_text(encoding="utf-8"))["locations"]
    for location in locations:
        place_id = next_id("places")
        places[place_id] = {
            "id": place_id,
            "name": location["name"],
            "category": CATEGORY_FROM_RU[location["category"]],
            "district": location["district"],
            "lat": location["coords"]["lat"],
            "lon": location["coords"]["lon"],
            "avg_check": location["avg_check"],
        }

    for user_id, place_id, rating, text in [
        (1, 1, 5, "Отлично для прогулки с друзьями"),
        (2, 1, 4, "Много людей в выходные"),
        (1, 2, 5, "Красиво, но холодно — берите куртку"),
    ]:
        review_id = next_id("reviews")
        reviews[review_id] = {
            "id": review_id, "place_id": place_id, "user_id": user_id,
            "rating": rating, "text": text, "created_at": datetime(2026, 11, 1, 12, 0),
        }

    favorites.add((1, 2))
