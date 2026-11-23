# Assignment 7: SKIP — only the user count changed (the demo admin is the third user)
"""The database tables: demo data, relationships, constraints, cascades.

Run from the backend folder:   python -m tests.test_models
"""

from contextlib import contextmanager
from datetime import date, datetime, time

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.models import Event, Place, Review, User, favorites
from app.seed import seed_demo_data
from tests.fresh_db import reset, session


def count(db, model, *where):
    return db.scalar(select(func.count()).select_from(model).where(*where))


@contextmanager
def raises_integrity_error(db):
    """The block must break a database rule; afterwards the session is usable again."""
    try:
        yield
        db.flush()
    except IntegrityError:
        db.rollback()
        return
    raise AssertionError("expected an IntegrityError")


def setup_function():
    reset()


def test_seed_inserts_demo_data_once():
    with session() as db:
        seed_demo_data(db)  # a second start must not add the demo data again
        db.commit()
        assert count(db, User) == 3  # Алия, Тимур and the admin
        assert count(db, Place) == 8
        assert count(db, Review) == 3
        assert [place.id for place in db.get(User, 1).favorite_places] == [2]
        assert db.get(User, 1).password_hash != "almaty2026"


def test_relationships():
    with session() as db:
        aliya = db.get(User, 1)
        assert sorted(review.place_id for review in aliya.reviews) == [1, 2]
        assert {review.user.name for review in db.get(Place, 1).reviews} == {"Алия", "Тимур"}


def test_constraints():
    with session() as db:
        now = datetime(2030, 1, 1)
        with raises_integrity_error(db):
            db.add(Review(place_id=1, user_id=1, rating=5, text="", created_at=now))  # Алия already reviewed place 1
        with raises_integrity_error(db):
            db.add(Review(place_id=3, user_id=1, rating=6, text="", created_at=now))  # rating must be 1–5
        # Name unique in any case. Latin letters here: SQLite's lower() skips Cyrillic (PostgreSQL's doesn't).
        db.add(Place(name="Kinopark", category="cinema", district="Медеуский", lat=43.22, lon=76.93, avg_check=3000))
        db.flush()
        with raises_integrity_error(db):
            db.add(Place(name="KINOPARK", category="cinema", district="Медеуский", lat=43.22, lon=76.93, avg_check=3000))
        with raises_integrity_error(db):
            db.add(Event(user_id=1, title="x", date=date(2030, 1, 1), start_time=time(10), end_time=None, type="other"))
        with raises_integrity_error(db):
            db.add(Event(user_id=99, title="x", date=date(2030, 1, 1), type="other"))  # no such user
        with raises_integrity_error(db):
            db.add(Event(user_id=1, title="x", date=date(2030, 1, 1), type="party"))  # only the listed event types


def test_user_delete_cascades():
    with session() as db:
        db.add(Event(user_id=1, title="Пары", date=date(2030, 1, 1), type="study"))
        db.commit()
        db.delete(db.get(User, 1))
        db.commit()
        assert count(db, Review, Review.user_id == 1) == 0
        assert count(db, Event, Event.user_id == 1) == 0
        assert db.execute(select(favorites)).all() == []


if __name__ == "__main__":
    tests = [function for name, function in list(globals().items()) if name.startswith("test_")]
    for test in tests:
        setup_function()
        test()
        print("ok ", test.__name__)
    print(f"\nAll {len(tests)} tests passed")
