# Assignment 6: SKIP — already defended in assignment 5; the only new thing is Depends(get_db, scope="function"): Nurdaulet explains it (point 6)
"""Sakhi: /users endpoints. Routers only take the request, call a service and return the result."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import ERROR_RESPONSES
from app.schemas.users import UserCreate, UserOut, UserUpdate
from app.services import users as service

router = APIRouter(tags=["Users"], responses=ERROR_RESPONSES)


@router.post("/users", response_model=UserOut, status_code=201, summary="Register a user")
def create_user(data: UserCreate, db: Session = Depends(get_db, scope="function")):
    return service.create_user(db, data)


@router.get("/users", response_model=list[UserOut], summary="List users")
def list_users(db: Session = Depends(get_db, scope="function")):
    return service.list_users(db)


@router.get("/users/{user_id}", response_model=UserOut, summary="Get one user")
def get_user(user_id: int, db: Session = Depends(get_db, scope="function")):
    return service.get_user(db, user_id)


@router.patch("/users/{user_id}", response_model=UserOut, summary="Change name, email, home or budget")
def update_user(user_id: int, data: UserUpdate, db: Session = Depends(get_db, scope="function")):
    return service.update_user(db, user_id, data)


@router.delete("/users/{user_id}", status_code=204, summary="Delete a user and all their data")
def delete_user(user_id: int, db: Session = Depends(get_db, scope="function")):
    service.delete_user(db, user_id)
