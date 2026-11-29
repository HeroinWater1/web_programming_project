# Assignment 7: SKIP — unchanged (defended in assignment 6 or earlier)
"""Nurdaulet: the connection to PostgreSQL and one database session per request.

The address comes from the DATABASE_URL environment variable. Without it, the app uses the PostgreSQL
that `docker compose up -d db` starts (see docker-compose.yml).
"""

import os
from collections.abc import Iterator

from sqlalchemy import MetaData, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

DATABASE_URL = os.environ.get("DATABASE_URL") or "postgresql+psycopg://almaty:almaty@localhost:5433/almatyhelper"
# Railway (like most hosts) gives "postgresql://..." or "postgres://...". SQLAlchemy needs the driver name
# to use psycopg 3 (installed); without it, it looks for psycopg2 (not installed) and fails on start.
for prefix in ("postgresql://", "postgres://"):
    if DATABASE_URL.startswith(prefix):
        DATABASE_URL = "postgresql+psycopg://" + DATABASE_URL[len(prefix):]

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    # Fixed names for keys and constraints, so Alembic migrations stay the same on every machine
    metadata = MetaData(naming_convention={
        "ix": "ix_%(column_0_label)s",
        "uq": "uq_%(table_name)s_%(column_0_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        "pk": "pk_%(table_name)s",
    })


def get_db() -> Iterator[Session]:
    """FastAPI gives every request its own session: saved if the request succeeds, undone if anything fails.

    Routers use Depends(get_db, scope="function"): the save then happens BEFORE the answer is sent.
    Without scope="function", FastAPI runs the code after `yield` only after the answer has left,
    so a client could hear "201 Created" for something that was never saved.
    """
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()  # e.g. a trip whose calendar event overlaps: neither the trip nor the event is kept
        raise
    finally:
        db.close()
