# How the app is built and started online (Railway builds this file by itself).
# Locally you don't need it: python run.py starts everything.
FROM python:3.13-slim

WORKDIR /app
# Dependencies first: Docker reuses this step when only our code changed, so rebuilds are fast
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

# 1. create / update the tables (Alembic), 2. start the app on the port the host gives in $PORT
CMD ["sh", "-c", "cd backend && alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
