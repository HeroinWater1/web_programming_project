# Assignment 7: DEFEND — Akzhol: get_review (the router checks the review's author). The rest: SKIP
"""Akzhol: places search, reviews (rating = their average) and favorites."""

from statistics import mean

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import BusinessRuleError, ConflictError, NotFoundError
from app.models import Place, Review, Trip
from app.schemas.places import Category, PlaceCreate, PlaceUpdate, ReviewCreate, SortBy
from app.services.users import get_user
from app.utils import distance_km, now_in_almaty

PLACE_FIELDS = ("id", "name", "category", "district", "lat", "lon", "avg_check")


def get_place(db: Session, place_id: int) -> Place:
    place = db.get(Place, place_id)
    if place is None:
        raise NotFoundError(f"Place {place_id} not found")
    return place


def place_out(place: Place, near_lat: float | None = None, near_lon: float | None = None) -> dict:
    """The stored place + rating and review count (always fresh, from its reviews) + optional distance."""
    ratings = [review.rating for review in place.reviews]
    distance = None
    if near_lat is not None and near_lon is not None:
        distance = round(distance_km(near_lat, near_lon, place.lat, place.lon), 1)
    return {
        **{field: getattr(place, field) for field in PLACE_FIELDS},
        "rating": round(mean(ratings), 1) if ratings else None,
        "reviews_count": len(ratings),
        "distance_km": distance,
    }


def search_places(db: Session, category: Category | None = None, search: str | None = None,
                  max_check: int | None = None, min_rating: float | None = None, near_lat: float | None = None,
                  near_lon: float | None = None, sort_by: SortBy = SortBy.rating) -> list[dict]:
    if (near_lat is None) != (near_lon is None):
        raise BusinessRuleError("near_lat and near_lon must be given together")
    if sort_by == SortBy.distance and near_lat is None:
        raise BusinessRuleError("sort_by=distance needs near_lat and near_lon")

    query = select(Place).order_by(Place.id)
    if category is not None:
        query = query.where(Place.category == category)
    if search is not None:
        query = query.where(func.lower(Place.name).contains(search.lower()))
    if max_check is not None:
        query = query.where(Place.avg_check <= max_check)

    result = [place_out(place, near_lat, near_lon) for place in db.scalars(query)]
    if min_rating is not None:  # the rating is computed from the reviews, so this filter runs here
        result = [place for place in result if place["rating"] is not None and place["rating"] >= min_rating]

    if sort_by == SortBy.rating:
        result.sort(key=lambda place: place["rating"] or 0, reverse=True)  # places without reviews go last
    elif sort_by == SortBy.price:
        result.sort(key=lambda place: place["avg_check"])
    else:
        result.sort(key=lambda place: place["distance_km"])
    return result


def _check_name_free(db: Session, name: str, ignore_id: int | None = None) -> None:
    other = db.scalar(select(Place).where(func.lower(Place.name) == name.lower(), Place.id != ignore_id))
    if other is not None:
        raise ConflictError(f"Place «{name}» already exists (id {other.id})")


def create_place(db: Session, data: PlaceCreate) -> dict:
    _check_name_free(db, data.name)
    place = Place(**data.model_dump())
    db.add(place)
    db.flush()
    return place_out(place)


def update_place(db: Session, place_id: int, data: PlaceUpdate) -> dict:
    place = get_place(db, place_id)
    changes = data.model_dump(exclude_none=True)
    if "name" in changes:
        _check_name_free(db, changes["name"], ignore_id=place_id)
    for field, value in changes.items():
        setattr(place, field, value)
    db.flush()
    return place_out(place)


def delete_place(db: Session, place_id: int) -> None:
    place = get_place(db, place_id)
    trips = db.scalars(select(Trip.id).where(Trip.place_id == place_id)).all()
    if trips:
        raise ConflictError(f"{len(trips)} trip(s) refer to place {place_id}, so it can't be deleted")
    # its reviews and favorites go with it (ON DELETE CASCADE)
    db.delete(place)
    db.flush()


# ---------- Reviews ----------

def list_reviews(db: Session, place_id: int) -> list[Review]:
    get_place(db, place_id)
    return list(db.scalars(select(Review).where(Review.place_id == place_id).order_by(Review.created_at.desc())))  # newest first


def add_review(db: Session, place_id: int, data: ReviewCreate) -> Review:
    get_place(db, place_id)
    get_user(db, data.user_id)
    existing = db.scalar(select(Review).where(Review.place_id == place_id, Review.user_id == data.user_id))
    if existing is not None:
        raise ConflictError(
            f"User {data.user_id} already reviewed place {place_id} (review {existing.id}). Delete it to write a new one."
        )
    review = Review(place_id=place_id, **data.model_dump(), created_at=now_in_almaty())
    db.add(review)
    db.flush()
    return review


def get_review(db: Session, place_id: int, review_id: int) -> Review:
    get_place(db, place_id)
    review = db.get(Review, review_id)
    if review is None or review.place_id != place_id:
        raise NotFoundError(f"Review {review_id} not found for place {place_id}")
    return review


def delete_review(db: Session, place_id: int, review_id: int) -> None:
    db.delete(get_review(db, place_id, review_id))
    db.flush()


# ---------- Favorites ----------

def list_favorites(db: Session, user_id: int) -> list[dict]:
    return [place_out(place) for place in get_user(db, user_id).favorite_places]


def add_favorite(db: Session, user_id: int, place_id: int) -> dict:
    user = get_user(db, user_id)
    place = get_place(db, place_id)
    if place in user.favorite_places:
        raise ConflictError(f"Place {place_id} is already in user {user_id}'s favorites")
    user.favorite_places.append(place)
    db.flush()
    return place_out(place)


def remove_favorite(db: Session, user_id: int, place_id: int) -> None:
    user = get_user(db, user_id)
    place = get_place(db, place_id)
    if place not in user.favorite_places:
        raise NotFoundError(f"Place {place_id} is not in user {user_id}'s favorites")
    user.favorite_places.remove(place)
    db.flush()
