# Assignment 7: DEFEND — Akzhol: the demo admin account (point 5). The rest: SKIP
"""Akzhol: demo data, added when the app starts and the tables are still empty.

Each table is checked on its own: deleting every user must not make the next start fail on the places.
"""

import json
from datetime import datetime
from pathlib import Path

from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.models import Place, Review, User
from app.schemas.users import Role
from app.security import hash_password

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
DEMO_PASSWORD = "almaty2026"  # every demo account logs in with it
ADMIN_EMAIL = "admin@mail.kz"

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


def seed_demo_data(db: Session) -> None:
    users = []
    if not db.scalar(select(exists().where(User.id.is_not(None)))):
        users = [
            User(name="Алия", email="aliya@mail.kz", home_lat=43.2421, home_lon=76.9461, monthly_budget=30000),
            User(name="Тимур", email="timur@mail.kz", home_lat=43.2267, home_lon=76.8573, monthly_budget=10000),
        ]
        demo_hash = hash_password(DEMO_PASSWORD)  # hashing is slow on purpose, so once for all demo users
        for user in users:
            user.password_hash = demo_hash
        db.add_all(users)

    # One admin, added on its own: databases from assignment 6 already have users but no admin
    if not db.scalar(select(exists().where(User.role == Role.admin))):
        db.add(User(name="Админ", email=ADMIN_EMAIL, home_lat=43.2389, home_lon=76.9286, monthly_budget=0,
                    password_hash=hash_password(DEMO_PASSWORD), role=Role.admin))

    places = []
    if not db.scalar(select(exists().where(Place.id.is_not(None)))):
        locations = json.loads((DATA_DIR / "locations.json").read_text(encoding="utf-8"))["locations"]
        places = [
            Place(
                name=location["name"],
                category=CATEGORY_FROM_RU[location["category"]],
                district=location["district"],
                lat=location["coords"]["lat"],
                lon=location["coords"]["lon"],
                avg_check=location["avg_check"],
            )
            for location in locations
        ]
        db.add_all(places)

    # Reviews and the favorite connect the demo users to the demo places, so only when both are new
    if users and places:
        aliya, timur = users
        for user, place, rating, text in [
            (aliya, places[0], 5, "Отлично для прогулки с друзьями"),
            (timur, places[0], 4, "Много людей в выходные"),
            (aliya, places[1], 5, "Красиво, но холодно — берите куртку"),
        ]:
            db.add(Review(user=user, place=place, rating=rating, text=text, created_at=datetime(2026, 11, 1, 12, 0)))
        aliya.favorite_places.append(places[1])
    db.flush()
