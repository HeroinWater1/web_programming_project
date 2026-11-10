"""Akzhol: places search, reviews (rating = their average) and favorites."""

from statistics import mean

from app import database as db
from app.errors import BusinessRuleError, ConflictError, NotFoundError
from app.schemas.places import Category, PlaceCreate, PlaceUpdate, ReviewCreate, SortBy
from app.services.users import get_user
from app.utils import distance_km, now_in_almaty


def get_place(place_id: int) -> dict:
    place = db.places.get(place_id)
    if place is None:
        raise NotFoundError(f"Place {place_id} not found")
    return place


def place_out(place: dict, near_lat: float | None = None, near_lon: float | None = None) -> dict:
    """The stored place + rating and review count (always fresh) + optional distance."""
    ratings = [review["rating"] for review in db.reviews.values() if review["place_id"] == place["id"]]
    distance = None
    if near_lat is not None and near_lon is not None:
        distance = round(distance_km(near_lat, near_lon, place["lat"], place["lon"]), 1)
    return {
        **place,
        "rating": round(mean(ratings), 1) if ratings else None,
        "reviews_count": len(ratings),
        "distance_km": distance,
    }


def search_places(category: Category | None = None, search: str | None = None, max_check: int | None = None,
                  min_rating: float | None = None, near_lat: float | None = None, near_lon: float | None = None,
                  sort_by: SortBy = SortBy.rating) -> list[dict]:
    if (near_lat is None) != (near_lon is None):
        raise BusinessRuleError("near_lat and near_lon must be given together")
    if sort_by == SortBy.distance and near_lat is None:
        raise BusinessRuleError("sort_by=distance needs near_lat and near_lon")

    result = []
    for place in db.places.values():
        out = place_out(place, near_lat, near_lon)
        if category is not None and place["category"] != category:
            continue
        if search is not None and search.lower() not in place["name"].lower():
            continue
        if max_check is not None and place["avg_check"] > max_check:
            continue
        if min_rating is not None and (out["rating"] is None or out["rating"] < min_rating):
            continue
        result.append(out)

    if sort_by == SortBy.rating:
        result.sort(key=lambda place: place["rating"] or 0, reverse=True)  # places without reviews go last
    elif sort_by == SortBy.price:
        result.sort(key=lambda place: place["avg_check"])
    else:
        result.sort(key=lambda place: place["distance_km"])
    return result


def _check_name_free(name: str, ignore_id: int | None = None) -> None:
    for place in db.places.values():
        if place["name"].lower() == name.lower() and place["id"] != ignore_id:
            raise ConflictError(f"Place «{name}» already exists (id {place['id']})")


def create_place(data: PlaceCreate) -> dict:
    _check_name_free(data.name)
    place_id = db.next_id("places")
    place = {"id": place_id, **data.model_dump()}
    db.places[place_id] = place
    return place_out(place)


def update_place(place_id: int, data: PlaceUpdate) -> dict:
    place = get_place(place_id)
    changes = data.model_dump(exclude_none=True)
    if "name" in changes:
        _check_name_free(changes["name"], ignore_id=place_id)
    place.update(changes)
    return place_out(place)


def delete_place(place_id: int) -> None:
    get_place(place_id)
    trips = [trip for trip in db.trips.values() if trip["place_id"] == place_id]
    if trips:
        raise ConflictError(f"{len(trips)} trip(s) refer to place {place_id}, so it can't be deleted")
    for review_id in [review["id"] for review in db.reviews.values() if review["place_id"] == place_id]:
        del db.reviews[review_id]
    db.favorites.difference_update({pair for pair in db.favorites if pair[1] == place_id})
    del db.places[place_id]


# ---------- Reviews ----------

def list_reviews(place_id: int) -> list[dict]:
    get_place(place_id)
    place_reviews = [review for review in db.reviews.values() if review["place_id"] == place_id]
    return sorted(place_reviews, key=lambda review: review["created_at"], reverse=True)  # newest first


def add_review(place_id: int, data: ReviewCreate) -> dict:
    get_place(place_id)
    get_user(data.user_id)
    for review in db.reviews.values():
        if review["place_id"] == place_id and review["user_id"] == data.user_id:
            raise ConflictError(
                f"User {data.user_id} already reviewed place {place_id} (review {review['id']}). Delete it to write a new one."
            )
    review_id = db.next_id("reviews")
    review = {"id": review_id, "place_id": place_id, **data.model_dump(), "created_at": now_in_almaty()}
    db.reviews[review_id] = review
    return review


def delete_review(place_id: int, review_id: int) -> None:
    get_place(place_id)
    review = db.reviews.get(review_id)
    if review is None or review["place_id"] != place_id:
        raise NotFoundError(f"Review {review_id} not found for place {place_id}")
    del db.reviews[review_id]


# ---------- Favorites ----------

def list_favorites(user_id: int) -> list[dict]:
    get_user(user_id)
    return [place_out(db.places[place_id]) for (owner_id, place_id) in sorted(db.favorites) if owner_id == user_id]


def add_favorite(user_id: int, place_id: int) -> dict:
    get_user(user_id)
    place = get_place(place_id)
    if (user_id, place_id) in db.favorites:
        raise ConflictError(f"Place {place_id} is already in user {user_id}'s favorites")
    db.favorites.add((user_id, place_id))
    return place_out(place)


def remove_favorite(user_id: int, place_id: int) -> None:
    get_user(user_id)
    get_place(place_id)
    if (user_id, place_id) not in db.favorites:
        raise NotFoundError(f"Place {place_id} is not in user {user_id}'s favorites")
    db.favorites.discard((user_id, place_id))
