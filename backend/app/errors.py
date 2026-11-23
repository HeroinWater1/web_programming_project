# Assignment 7: DEFEND — Akzhol: ForbiddenError and the 401/403 responses (point 5). The rest: SKIP
"""Errors that services raise. main.py turns each one into a JSON response with its status code.

Services don't know about HTTP; they only say *what* went wrong.
"""

from pydantic import BaseModel


class AppError(Exception):
    status_code = 400
    error = "bad_request"

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class NotFoundError(AppError):
    """The resource with this id does not exist."""
    status_code = 404
    error = "not_found"


class UnauthorizedError(AppError):
    """Not logged in (no token, bad or expired token), or wrong email or password."""
    status_code = 401
    error = "unauthorized"


class ForbiddenError(AppError):
    """Logged in, but not allowed: someone else's data, or an admin-only action."""
    status_code = 403
    error = "forbidden"


class ConflictError(AppError):
    """The request clashes with existing data (duplicate, overlap, wrong status)."""
    status_code = 409
    error = "conflict"


class BusinessRuleError(AppError):
    """The data is valid, but our rules forbid it (past date, over budget, too far to walk)."""
    status_code = 400
    error = "business_rule"


class ErrorOut(BaseModel):
    """Shape of every error response, shown in Swagger."""
    error: str
    message: str


# Added to every router, so Swagger lists these responses for each endpoint
ERROR_RESPONSES = {
    400: {"model": ErrorOut, "description": "Business rule broken"},
    401: {"model": ErrorOut, "description": "Not logged in (missing, invalid or expired token)"},
    403: {"model": ErrorOut, "description": "Not allowed (someone else's data, or admin only)"},
    404: {"model": ErrorOut, "description": "Resource not found"},
    409: {"model": ErrorOut, "description": "Conflict with existing data"},
}
