# Assignment 6: SKIP — already defended in assignment 5; only the storage changed (dicts → database session db)
"""Sakhi: user logic."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import ConflictError, NotFoundError
from app.models import Trip, User
from app.schemas.users import UserCreate, UserUpdate


def get_user(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError(f"User {user_id} not found")
    return user


def list_users(db: Session) -> list[User]:
    return list(db.scalars(select(User).order_by(User.id)))


def _check_email_free(db: Session, email: str, ignore_id: int | None = None) -> None:
    other = db.scalar(select(User).where(User.email == email, User.id != ignore_id))
    if other is not None:
        raise ConflictError(f"Email {email} is already used by user {other.id}")


def create_user(db: Session, data: UserCreate) -> User:
    email = data.email.lower()  # Aliya@Mail.kz and aliya@mail.kz are the same person
    _check_email_free(db, email)
    user = User(**data.model_dump(), password_hash=None)  # password_hash is set by auth.register
    user.email = email
    db.add(user)
    db.flush()  # now user.id exists
    return user


def update_user(db: Session, user_id: int, data: UserUpdate) -> User:
    user = get_user(db, user_id)
    changes = data.model_dump(exclude_none=True)  # only the fields that were sent
    if "email" in changes:
        changes["email"] = changes["email"].lower()
        _check_email_free(db, changes["email"], ignore_id=user_id)
    for field, value in changes.items():
        setattr(user, field, value)
    db.flush()
    return user


def delete_user(db: Session, user_id: int) -> None:
    user = get_user(db, user_id)
    planned = db.scalars(select(Trip).where(Trip.user_id == user_id, Trip.status == "planned")).all()
    if planned:
        raise ConflictError(f"User {user_id} has {len(planned)} planned trip(s). Cancel them first.")

    # The database deletes everything that belongs to the user (ON DELETE CASCADE):
    # events, trips, reviews, favorites and logins. So no record points to a missing user.
    db.delete(user)
    db.flush()
