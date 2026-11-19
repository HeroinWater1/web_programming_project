# Assignment 6: DEFEND — Nurdaulet (point 1: starts Docker, waits for PostgreSQL, alembic upgrade head, starts the app)
"""Start almatyHelper (database + website + API):  python run.py   or double-click this file.

1. starts PostgreSQL in Docker (docker-compose.yml)   2. waits until it answers
3. creates / updates the tables (Alembic migrations)   4. starts the website on http://127.0.0.1:8000
Stop with Ctrl+C. The database keeps running in Docker; stop it with:  docker compose stop
"""

import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"


def stop(message: str) -> None:
    print(message)
    try:
        input("Нажми Enter, чтобы закрыть...")  # so a double-clicked window doesn't close at once
    except EOFError:
        pass  # no keyboard (e.g. started from another program): just exit
    raise SystemExit(1)


try:
    import uvicorn
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine
except ImportError:
    stop("Сначала установи зависимости:  pip install -r requirements.txt")


def start_database() -> None:
    try:
        result = subprocess.run(["docker", "compose", "up", "-d", "db"], cwd=ROOT)
    except FileNotFoundError:
        stop("Docker не установлен. Установи Docker Desktop: https://www.docker.com/products/docker-desktop/")
    if result.returncode != 0:
        stop("Запусти Docker Desktop и попробуй снова.")


def wait_for_database(url: str, seconds: int = 30) -> None:
    engine = create_engine(url)
    for _ in range(seconds):
        try:
            with engine.connect():
                return
        except Exception:
            time.sleep(1)  # PostgreSQL needs a few seconds after the container starts
    stop(f"PostgreSQL не отвечает уже {seconds} секунд ({url}). Проверь Docker Desktop.")


if __name__ == "__main__":
    sys.path.insert(0, str(BACKEND))  # so "app" can be imported from here, like uvicorn does with app_dir
    from app.db import DATABASE_URL

    start_database()
    wait_for_database(DATABASE_URL)
    command.upgrade(Config(str(BACKEND / "alembic.ini")), "head")  # create or update the tables

    print("almatyHelper → http://127.0.0.1:8000   (Swagger: http://127.0.0.1:8000/docs, stop: Ctrl+C)")
    # app_dir: the app's code is in the backend folder; an absolute path works from any working directory
    uvicorn.run("app.main:app", app_dir=str(BACKEND), host="127.0.0.1", port=8000, reload=True)
