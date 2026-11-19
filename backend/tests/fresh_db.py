# Assignment 6: DEFEND — Nurdaulet (point 6: the test database, dependency_overrides[get_db])
"""A fresh, empty database for tests: SQLite in memory, built from the same models as PostgreSQL.

Tests don't need Docker this way. The real PostgreSQL path is checked by running the app (see README).
"""

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.seed import seed_demo_data

# StaticPool: one shared connection, so every session sees the same in-memory database
engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)


@event.listens_for(engine, "connect")
def turn_on_foreign_keys(connection, _record):
    connection.execute("PRAGMA foreign_keys=ON")  # SQLite ignores foreign keys (and ON DELETE CASCADE) without this


TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_test_db():
    """Same as app.db.get_db (commit after the request, undo on any error), but on the test database."""
    db = TestingSession()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


# The API under test talks to the test database. No "with TestClient(...)", so the app's startup
# (which seeds the real PostgreSQL) doesn't run here.
from fastapi.testclient import TestClient  # noqa: E402

from app.db import get_db  # noqa: E402
from app.main import app  # noqa: E402

app.dependency_overrides[get_db] = get_test_db
client = TestClient(app)


def reset() -> None:
    """Empty database with the demo data, like a first start."""
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with TestingSession() as db:
        seed_demo_data(db)
        db.commit()


def session():
    """A new database session, for checking the data directly in a test."""
    return TestingSession()
