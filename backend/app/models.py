# Assignment 6: DEFEND — Sakhi: choice, User, Event, LoginSession (point 2); Akzhol: favorites, Place, the lower(name) index, Review (point 2); Nurdaulet: Trip (one-to-one)
"""The database tables. Each class is one table; relationship() links them (one-to-many and many-to-many).

Column names are the same as the fields of the API's responses, so the Pydantic *Out schemas read them directly.
"""

import datetime as dt

from sqlalchemy import CheckConstraint, Column, Enum, ForeignKey, Index, String, Table, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.schemas.events import EventType
from app.schemas.places import Category
from app.schemas.trips import TripStatus, Transport, Weather


def choice(enum_class) -> Enum:
    """Store a Python Enum as its short text value, checked by the database (no PostgreSQL enum type)."""
    return Enum(
        enum_class, native_enum=False, create_constraint=True, length=20,  # create_constraint: the CHECK on the allowed values
        values_callable=lambda e: [item.value for item in e],
    )


# Many-to-many: a user has many favorite places, a place is a favorite of many users
favorites = Table(
    "favorites",
    Base.metadata,
    Column("user_id", ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    Column("place_id", ForeignKey("places.id", ondelete="CASCADE"), primary_key=True),
)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("monthly_budget >= 0", name="budget_not_negative"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50))
    email: Mapped[str] = mapped_column(String(254), unique=True)  # always stored in lower case
    home_lat: Mapped[float]
    home_lon: Mapped[float]
    monthly_budget: Mapped[int]
    password_hash: Mapped[str | None] = mapped_column(String(64))  # empty for users made with POST /users

    # One-to-many: deleting a user deletes these too
    events: Mapped[list["Event"]] = relationship(back_populates="user", cascade="all, delete-orphan", passive_deletes=True)
    trips: Mapped[list["Trip"]] = relationship(back_populates="user", cascade="all, delete-orphan", passive_deletes=True)
    reviews: Mapped[list["Review"]] = relationship(back_populates="user", cascade="all, delete-orphan", passive_deletes=True)
    favorite_places: Mapped[list["Place"]] = relationship(secondary=favorites, order_by="Place.id")


class Place(Base):
    __tablename__ = "places"
    __table_args__ = (CheckConstraint("avg_check >= 0", name="avg_check_not_negative"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    category: Mapped[Category] = mapped_column(choice(Category))
    district: Mapped[str] = mapped_column(String(50))
    lat: Mapped[float]
    lon: Mapped[float]
    avg_check: Mapped[int]

    reviews: Mapped[list["Review"]] = relationship(back_populates="place", cascade="all, delete-orphan", passive_deletes=True)
    trips: Mapped[list["Trip"]] = relationship(back_populates="place")


# "Медеу" and "медеу" are the same place. Declared after the class: it needs the real Place.name column.
Index("uq_places_name_lower", func.lower(Place.name), unique=True)


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (
        # both times or none (all-day), and the end after the start
        CheckConstraint("(start_time IS NULL) = (end_time IS NULL)", name="times_together"),
        CheckConstraint("start_time IS NULL OR end_time > start_time", name="end_after_start"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(80))
    date: Mapped[dt.date]
    start_time: Mapped[dt.time | None]
    end_time: Mapped[dt.time | None]
    type: Mapped[EventType] = mapped_column(choice(EventType))
    # Set when a trip made this event; one event per trip
    trip_id: Mapped[int | None] = mapped_column(ForeignKey("trips.id", ondelete="CASCADE"), unique=True)

    user: Mapped[User] = relationship(back_populates="events")
    trip: Mapped["Trip | None"] = relationship(back_populates="event")


class Trip(Base):
    __tablename__ = "trips"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    place_id: Mapped[int] = mapped_column(ForeignKey("places.id", ondelete="RESTRICT"), index=True)
    date: Mapped[dt.date]
    start_time: Mapped[dt.time]
    transport: Mapped[Transport] = mapped_column(choice(Transport))
    weather: Mapped[Weather] = mapped_column(choice(Weather))
    status: Mapped[TripStatus] = mapped_column(choice(TripStatus))
    distance_km: Mapped[float]
    travel_minutes: Mapped[int]
    transport_cost: Mapped[int]
    avg_check: Mapped[int]
    total_cost: Mapped[int]

    user: Mapped[User] = relationship(back_populates="trips")
    place: Mapped[Place] = relationship(back_populates="trips")
    # One-to-one: the calendar event this trip created (deleted with the trip)
    event: Mapped[Event | None] = relationship(back_populates="trip", cascade="all, delete-orphan", passive_deletes=True)

    # The API shows these two as fields; they come from the linked place and event
    @property
    def place_name(self) -> str:
        return self.place.name

    @property
    def event_id(self) -> int | None:
        return self.event.id if self.event else None


class Review(Base):
    __tablename__ = "reviews"
    __table_args__ = (
        CheckConstraint("rating BETWEEN 1 AND 5", name="rating_1_to_5"),
        # one review per user per place
        Index("uq_reviews_user_place", "user_id", "place_id", unique=True),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    place_id: Mapped[int] = mapped_column(ForeignKey("places.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    rating: Mapped[int]
    text: Mapped[str] = mapped_column(String(500))
    created_at: Mapped[dt.datetime]

    place: Mapped[Place] = relationship(back_populates="reviews")
    user: Mapped[User] = relationship(back_populates="reviews")


class LoginSession(Base):
    """A login: the token in the browser's "session" cookie → whose it is. Kept in the database, so logins survive a restart."""
    __tablename__ = "sessions"

    token: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
