# Assignment 7: SKIP — automated tests aren't presented (the teacher checks in Swagger); just run them before the defense
"""A fresh, empty database for tests: SQLite in memory, built from the same models as PostgreSQL.

Tests don't need Docker this way. The real PostgreSQL path is checked by running the app (see README).
"""

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base
from app import security
from app.security import create_access_token
from app.seed import seed_demo_data

# Fewer hashing rounds in tests only: the real 600 000 make every reset() take a second
security.ITERATIONS = 1_000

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


# The demo accounts after reset(): users 1 and 2, and the admin 3 (all with password almaty2026)
ALIYA, TIMUR, ADMIN = 1, 2, 3


def log_in_as(user_id: int | None) -> None:
    """Every next request of the test client sends this user's token; None = logged out.

    The token is made directly (no POST /auth/login), because checking a password is slow on purpose.
    test_auth.py tests the real login.
    """
    client.headers.pop("Authorization", None)
    if user_id is not None:
        client.headers["Authorization"] = f"Bearer {create_access_token(user_id)}"
