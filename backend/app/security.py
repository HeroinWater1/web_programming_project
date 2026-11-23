# Assignment 7: DEFEND — Sakhi: hash_password, verify_password (point 1); Nurdaulet: JWT, get_current_user (points 3, 4); Akzhol: require_admin, check_owner, own_user_id (point 5)
"""Who is calling, and what they may do.

1. Passwords: stored only as a salted PBKDF2 hash (Python's hashlib, no extra library).
2. Login gives a JWT access token: {"sub": user id, "exp": expiry}, signed with JWT_SECRET.
3. Protected endpoints take `me: User = Depends(get_current_user)`; the client sends "Authorization: Bearer <token>".
4. Authorization: an admin may do everything; a user only touches their own data (check_owner).
"""

import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import ForbiddenError, UnauthorizedError
from app.models import User
from app.schemas.users import Role

# The key that signs tokens. Set JWT_SECRET in production; anyone who knows it can make tokens.
JWT_SECRET = os.environ.get("JWT_SECRET", "almatyhelper-dev-secret-change-me-in-production")
JWT_ALGORITHM = "HS256"
TOKEN_MINUTES = 60
ITERATIONS = 600_000  # slow on purpose: guessing passwords from a stolen hash takes very long


# ---------- passwords ----------

def hash_password(password: str) -> str:
    """A random salt makes two equal passwords get different hashes."""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), ITERATIONS).hex()
    return f"pbkdf2_sha256${ITERATIONS}${salt}${digest}"


def verify_password(password: str, stored: str | None) -> bool:
    if not stored or not stored.startswith("pbkdf2_sha256$"):
        return False  # no password (made with POST /users) or an unknown format
    _, iterations, salt, digest = stored.split("$")
    attempt = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), int(iterations)).hex()
    return hmac.compare_digest(attempt, digest)  # compare_digest: takes the same time wherever they differ


# ---------- JWT ----------

def create_access_token(user_id: int) -> str:
    expires = datetime.now(timezone.utc) + timedelta(minutes=TOKEN_MINUTES)
    return jwt.encode({"sub": str(user_id), "exp": expires}, JWT_SECRET, algorithm=JWT_ALGORITHM)


# auto_error=False: we send our own 401 JSON instead of FastAPI's. Also adds the "Authorize" button to Swagger.
bearer = HTTPBearer(auto_error=False, description="Paste the access_token from POST /auth/login")


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db, scope="function"),
) -> User:
    """The reusable dependency: the logged-in user, or 401 (no token, bad or expired token, deleted user)."""
    if credentials is None:
        raise UnauthorizedError("Not logged in: send Authorization: Bearer <token>")
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise UnauthorizedError("Token expired, log in again")
    except jwt.InvalidTokenError:
        raise UnauthorizedError("Invalid token")
    user = db.get(User, int(payload["sub"]))
    if user is None:
        raise UnauthorizedError("User of this token no longer exists")
    return user


# ---------- authorization ----------

def require_admin(me: User = Depends(get_current_user)) -> User:
    if me.role != Role.admin:
        raise ForbiddenError("Only an admin can do this")
    return me


def check_owner(me: User, owner_id: int) -> None:
    """403 unless it's my own data or I'm an admin."""
    if me.role != Role.admin and me.id != owner_id:
        raise ForbiddenError("You can only access your own data")


def own_user_id(me: User, user_id: int | None) -> int | None:
    """For list filters (?user_id=): a user always gets their own list; an admin may see anyone's, or everyone's."""
    if me.role == Role.admin:
        return user_id
    if user_id is not None:
        check_owner(me, user_id)
    return me.id
