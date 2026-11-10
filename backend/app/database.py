"""In-memory storage: plain Python dicts. Everything resets when the server restarts.

Each table is {id: record}. Records are dicts, so services read and change them like record["name"].
"""

import json
from datetime import datetime
from pathlib import Path

# The same data folder the website uses
DATA_DIR = Path(__file__).resolve().parents[2] / "data"

users: dict[int, dict] = {}
events: dict[int, dict] = {}
places: dict[int, dict] = {}
reviews: dict[int, dict] = {}
trips: dict[int, dict] = {}
favorites: set[tuple[int, int]] = set()  # pairs (user_id, place_id)

# Prices, speeds and rush hours for trip calculations
traffic: dict = json.loads((DATA_DIR / "traffic.json").read_text(encoding="utf-8"))

_last_ids: dict[str, int] = {}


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
    for table in (users, events, places, reviews, trips, favorites):
        table.clear()
    _last_ids.clear()

    for user in [
        {"name": "Алия", "email": "aliya@mail.kz", "home_lat": 43.2421, "home_lon": 76.9461, "monthly_budget": 30000},
        {"name": "Тимур", "email": "timur@mail.kz", "home_lat": 43.2267, "home_lon": 76.8573, "monthly_budget": 10000},
    ]:
        user_id = next_id("users")
        users[user_id] = {"id": user_id, **user}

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


seed()
