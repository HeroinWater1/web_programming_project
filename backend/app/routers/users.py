"""Sakhi: /users endpoints. Routers only take the request, call a service and return the result."""

from fastapi import APIRouter

from app.errors import ERROR_RESPONSES
from app.schemas.users import UserCreate, UserOut, UserUpdate
from app.services import users as service

router = APIRouter(tags=["Users"], responses=ERROR_RESPONSES)


@router.post("/users", response_model=UserOut, status_code=201, summary="Register a user")
def create_user(data: UserCreate):
    return service.create_user(data)


@router.get("/users", response_model=list[UserOut], summary="List users")
def list_users():
    return service.list_users()


@router.get("/users/{user_id}", response_model=UserOut, summary="Get one user")
def get_user(user_id: int):
    return service.get_user(user_id)


@router.patch("/users/{user_id}", response_model=UserOut, summary="Change name, email, home or budget")
def update_user(user_id: int, data: UserUpdate):
    return service.update_user(user_id, data)


@router.delete("/users/{user_id}", status_code=204, summary="Delete a user and all their data")
def delete_user(user_id: int):
    service.delete_user(user_id)
