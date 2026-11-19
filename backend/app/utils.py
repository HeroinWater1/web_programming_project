# Assignment 6: SKIP — already defended in assignment 5
"""Small helpers used by several services."""

import hashlib
from datetime import date, datetime, time, timedelta, timezone
from math import asin, cos, radians, sin, sqrt

# Almaty is UTC+5 all year (no daylight saving), so a fixed offset is enough
ALMATY_TZ = timezone(timedelta(hours=5))


def now_in_almaty() -> datetime:
    """Current date and time in Almaty, without timezone info (easy to compare with dates from requests)."""
    return datetime.now(ALMATY_TZ).replace(tzinfo=None)


def is_in_past(day: date, start: time | None) -> bool:
    """A past day, or today at a time that has already passed."""
    now = now_in_almaty()
    return day < now.date() or (day == now.date() and start is not None and start < now.time())


def add_minutes(start: time, minutes: int) -> time:
    """start + minutes, but never past 23:59 of the same day."""
    end = datetime.combine(date.today(), start) + timedelta(minutes=minutes)
    if end.date() != date.today():
        return time(23, 59)
    return end.time()


def hash_password(password: str) -> str:
    """Passwords are never stored as they are, only this SHA-256 fingerprint of them."""
    return hashlib.sha256(password.encode()).hexdigest()


def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Straight-line distance between two points on Earth (haversine formula)."""
    d_lat = radians(lat2 - lat1)
    d_lon = radians(lon2 - lon1)
    h = sin(d_lat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(d_lon / 2) ** 2
    return 6371 * 2 * asin(sqrt(h))
