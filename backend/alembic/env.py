# Assignment 6: DEFEND — Akzhol (point 3, Alembic: reads DATABASE_URL and our models)
"""Alembic: applies the migrations in alembic/versions to the database in DATABASE_URL (see app/db.py).

From the backend folder:  alembic upgrade head            → create / update the tables
                          alembic revision --autogenerate -m "what changed"   → after changing app/models.py
"""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine

import app.models  # noqa: F401  (loads every table into Base.metadata)
from app.db import DATABASE_URL, Base

if context.config.config_file_name is not None:
    fileConfig(context.config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """`alembic upgrade head --sql`: print the SQL instead of running it."""
    context.configure(url=DATABASE_URL, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    with create_engine(DATABASE_URL).connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
