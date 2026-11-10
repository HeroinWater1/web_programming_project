"""almatyHelper API. Run from the backend folder:  uvicorn app.main:app --reload   then open /docs"""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.errors import AppError
from app.routers import events, places, trips, users

app = FastAPI(
    title="almatyHelper API",
    version="1.0.0",
    description=(
        "City helper for Almaty: users, calendar events, places with reviews and favorites, "
        "and trips that check the budget and block time in the calendar. "
        "Data is kept in memory and resets on restart (demo users 1 and 2 and 8 places are loaded)."
    ),
)

# CORS: the website runs on another address (Live Server: 127.0.0.1:5500), and the browser blocks
# its requests to this API unless the API allows them. "*" = any site; fine for a local demo without logins.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

app.include_router(users.router)
app.include_router(events.router)
app.include_router(places.router)
app.include_router(trips.router)


@app.exception_handler(AppError)
async def handle_app_error(request: Request, error: AppError):
    """Every NotFoundError / ConflictError / BusinessRuleError becomes {"error": ..., "message": ...}."""
    return JSONResponse(status_code=error.status_code, content={"error": error.error, "message": error.message})


@app.get("/", tags=["Info"], summary="API info")
def root():
    return {"name": "almatyHelper API", "docs": "/docs"}
