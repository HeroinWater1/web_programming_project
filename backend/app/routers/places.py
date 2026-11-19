# Assignment 6: SKIP — already defended in assignment 5; the only new thing is Depends(get_db, scope="function"): Nurdaulet explains it (point 6)
"""Akzhol: /places, their /reviews, and a user's /favorites."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import ERROR_RESPONSES
from app.schemas.places import Category, PlaceCreate, PlaceOut, PlaceUpdate, ReviewCreate, ReviewOut, SortBy
from app.services import places as service

router = APIRouter(tags=["Places, reviews, favorites"], responses=ERROR_RESPONSES)


@router.get("/places", response_model=list[PlaceOut], summary="Search places with filters and sorting")
def search_places(
    category: Category | None = None,
    search: str | None = Query(default=None, min_length=2, description="Part of the name"),
    max_check: int | None = Query(default=None, ge=0, description="Max average bill, тг"),
    min_rating: float | None = Query(default=None, ge=1, le=5),
    near_lat: float | None = Query(default=None, ge=43.0, le=43.45),
    near_lon: float | None = Query(default=None, ge=76.6, le=77.2),
    sort_by: SortBy = SortBy.rating,
    db: Session = Depends(get_db, scope="function"),
):
    return service.search_places(db, category, search, max_check, min_rating, near_lat, near_lon, sort_by)


@router.post("/places", response_model=PlaceOut, status_code=201, summary="Add a place")
def create_place(data: PlaceCreate, db: Session = Depends(get_db, scope="function")):
    return service.create_place(db, data)


@router.get("/places/{place_id}", response_model=PlaceOut, summary="Get one place with its rating")
def get_place(place_id: int, db: Session = Depends(get_db, scope="function")):
    return service.place_out(service.get_place(db, place_id))


@router.patch("/places/{place_id}", response_model=PlaceOut, summary="Change a place")
def update_place(place_id: int, data: PlaceUpdate, db: Session = Depends(get_db, scope="function")):
    return service.update_place(db, place_id, data)


@router.delete("/places/{place_id}", status_code=204, summary="Delete a place (only if no trips use it)")
def delete_place(place_id: int, db: Session = Depends(get_db, scope="function")):
    service.delete_place(db, place_id)


@router.get("/places/{place_id}/reviews", response_model=list[ReviewOut], summary="Reviews of a place, newest first")
def list_reviews(place_id: int, db: Session = Depends(get_db, scope="function")):
    return service.list_reviews(db, place_id)


@router.post("/places/{place_id}/reviews", response_model=ReviewOut, status_code=201, summary="Review a place (once per user)")
def add_review(place_id: int, data: ReviewCreate, db: Session = Depends(get_db, scope="function")):
    return service.add_review(db, place_id, data)


@router.delete("/places/{place_id}/reviews/{review_id}", status_code=204, summary="Delete a review")
def delete_review(place_id: int, review_id: int, db: Session = Depends(get_db, scope="function")):
    service.delete_review(db, place_id, review_id)


@router.get("/users/{user_id}/favorites", response_model=list[PlaceOut], summary="A user's favorite places")
def list_favorites(user_id: int, db: Session = Depends(get_db, scope="function")):
    return service.list_favorites(db, user_id)


@router.post("/users/{user_id}/favorites/{place_id}", response_model=PlaceOut, status_code=201, summary="Add to favorites")
def add_favorite(user_id: int, place_id: int, db: Session = Depends(get_db, scope="function")):
    return service.add_favorite(db, user_id, place_id)


@router.delete("/users/{user_id}/favorites/{place_id}", status_code=204, summary="Remove from favorites")
def remove_favorite(user_id: int, place_id: int, db: Session = Depends(get_db, scope="function")):
    service.remove_favorite(db, user_id, place_id)
