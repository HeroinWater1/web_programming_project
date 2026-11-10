"""Sakhi: user logic."""

from app import database as db
from app.errors import ConflictError, NotFoundError
from app.schemas.users import UserCreate, UserUpdate


def get_user(user_id: int) -> dict:
    user = db.users.get(user_id)
    if user is None:
        raise NotFoundError(f"User {user_id} not found")
    return user


def list_users() -> list[dict]:
    return list(db.users.values())


def _check_email_free(email: str, ignore_id: int | None = None) -> None:
    for user in db.users.values():
        if user["email"] == email and user["id"] != ignore_id:
            raise ConflictError(f"Email {email} is already used by user {user['id']}")


def create_user(data: UserCreate) -> dict:
    email = data.email.lower()  # Aliya@Mail.kz and aliya@mail.kz are the same person
    _check_email_free(email)
    user_id = db.next_id("users")
    user = {"id": user_id, **data.model_dump(), "email": email, "password_hash": None}  # set by auth.register
    db.users[user_id] = user
    return user


def update_user(user_id: int, data: UserUpdate) -> dict:
    user = get_user(user_id)
    changes = data.model_dump(exclude_none=True)  # only the fields that were sent
    if "email" in changes:
        changes["email"] = changes["email"].lower()
        _check_email_free(changes["email"], ignore_id=user_id)
    user.update(changes)
    return user


def delete_user(user_id: int) -> None:
    get_user(user_id)
    planned = [trip for trip in db.trips.values() if trip["user_id"] == user_id and trip["status"] == "planned"]
    if planned:
        raise ConflictError(f"User {user_id} has {len(planned)} planned trip(s). Cancel them first.")

    # Remove everything that belongs to the user, so no record points to a missing user
    for table in (db.events, db.trips, db.reviews):
        for record_id in [record["id"] for record in table.values() if record["user_id"] == user_id]:
            del table[record_id]
    db.favorites.difference_update({pair for pair in db.favorites if pair[0] == user_id})
    for token in [token for token, owner_id in db.sessions.items() if owner_id == user_id]:
        del db.sessions[token]  # log the deleted user out
    del db.users[user_id]
