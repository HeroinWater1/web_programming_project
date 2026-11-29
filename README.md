# 🏔️ almatyHelper — Personal City Assistant

A city helper for people who live in Almaty: plan your days, find places, and know what a trip will cost before you go.

**One app:** a FastAPI server (`backend/`) serves both the website (HTML, CSS, plain JavaScript) and its REST API, with sign-up, JWT login and access rules (user / admin). All data lives in **PostgreSQL** (SQLAlchemy models, Alembic migrations), running in Docker.

## 🌍 Live demo

**https://web-production-b5b2cbeb.up.railway.app**: the website, the API and the database, all online.

- Swagger: https://web-production-b5b2cbeb.up.railway.app/docs
- Demo accounts (password `almaty2026`): `aliya@mail.kz`, `timur@mail.kz` (users), `admin@mail.kz` (admin). Or register your own.

## 🚀 How to run (on your computer)

1. Start **Docker Desktop** (it runs the PostgreSQL database).
2. In the project folder:

```bash
pip install -r requirements.txt
python run.py
```

Then open **http://127.0.0.1:8000**. You can also double-click `run.py`.
`run.py` does everything: starts PostgreSQL (`docker compose up -d db`), waits until it answers, creates or updates the tables (`alembic upgrade head`), and starts the site. If Docker isn't running, it says so.

The same by hand, from the project folder: `docker compose up -d db`, then `cd backend` → `alembic upgrade head` → `uvicorn app.main:app --reload`.

- **Swagger UI** (every API endpoint): http://127.0.0.1:8000/docs
- **Demo accounts** (password `almaty2026`): `aliya@mail.kz` (user 1), `timur@mail.kz` (user 2), `admin@mail.kz` (admin). Or register your own.
- **Swagger with a login:** `POST /auth/login` → copy `access_token` → the **Authorize** button (top right) → paste it. Now every request sends `Authorization: Bearer <token>`.
- **JWT_SECRET** (environment variable): the key that signs tokens. Without it a development key is used; set your own for a real server.
- **Data** stays in PostgreSQL between restarts (Docker volume `pgdata`). On the first start the app adds the demo data (2 users, 8 places, 3 reviews, 1 favorite) to the empty tables, and the admin account if there is no admin yet. To wipe everything and start fresh: `docker compose down -v`.
- **Database address:** the `DATABASE_URL` environment variable. Without it the app uses the Docker database: `postgresql+psycopg://almaty:almaty@localhost:5433/almatyhelper` (port **5433** on your computer, so it never clashes with another PostgreSQL on 5432). To use another database: `set DATABASE_URL=postgresql+psycopg://user:password@host:5432/dbname` (Windows) or `export DATABASE_URL=...` (Mac/Linux) before starting.
- **2GIS key** (places and routes on the home page): copy `js/config.example.js` to `js/config.js` and put your key there (dev.2gis.com). Without it, the site still works and shows our own place list.

**Tests** (from `backend/`): `python -m tests.test_models`, `python -m tests.test_api`, `python -m tests.test_auth`, `python -m tests.test_security`, `python -m tests.test_pages`. They run on a fresh in-memory SQLite database built from the same models (`tests/fresh_db.py`), so they don't need Docker and never touch your PostgreSQL data. `pytest` works too, if installed.

## ☁️ Deployment (Railway)

The whole app runs on **Railway**, one project with two services:

| Service | What it is |
|---|---|
| `web` | our FastAPI app, built from the `Dockerfile`: it serves the website (pages, CSS, JS) **and** the API, on one address |
| `Postgres` | Railway's PostgreSQL database |

**How it starts** (`Dockerfile`): install `requirements.txt` → `alembic upgrade head` (creates or updates the tables in Railway's PostgreSQL) → `uvicorn` on the port Railway gives in `$PORT`. On the first start the app adds the demo data.

**Environment variables** (set on the `web` service in Railway, never in the code):

| Variable | Value | Used in |
|---|---|---|
| `DATABASE_URL` | `${{Postgres.DATABASE_URL}}`: a reference, Railway fills in the database address | `backend/app/db.py` |
| `JWT_SECRET` | a long random string | `backend/app/security.py`: signs the login tokens |
| `TWOGIS_KEY` | our 2GIS key | `backend/app/routers/pages.py`: served as `/js/config.js` |
| `PORT` | set by Railway itself | `Dockerfile` |

**Deploying a new version:** `railway up --service web` from the project folder (Railway CLI, after `railway login`).

Because the website and the API share one address, the browser sends the JWT (`Authorization: Bearer …`) to the same server, and no CORS setup is needed.

## 🐞 Debugging: problems we found and fixed

| Problem | How we found it | Fix |
|---|---|---|
| Online, the app couldn't connect to the database: Railway gives `postgresql://…`, and SQLAlchemy then looks for the `psycopg2` driver, which we don't use | reading the database address format of the host, before the first deploy | `db.py` turns `postgresql://` / `postgres://` into `postgresql+psycopg://` (psycopg 3) |
| An empty `DATABASE_URL` (a broken variable reference) crashed the app on start | a local run with the variable set but empty: `Could not parse SQLAlchemy URL` | an empty value falls back to the local database address |
| Places and routes didn't work online: the 2GIS key lives in `js/config.js`, which is in `.gitignore`, so it never reached the server | the file list of the deployed app; `/js/config.js` was missing | the server builds `/js/config.js` from the `TWOGIS_KEY` variable |
| Railway warned that `railway.json` (our start command) stops working on 2026-12-01, during our defense week | the Railway CLI warning during deploy | a standard `Dockerfile` instead |
| Real API keys were inside an old zip in the first commit | checking every commit for key files before the first push to GitHub | the zip was removed from the history before publishing |
| After an update the browser kept showing old pages and scripts | browser DevTools, Network tab: the old `weather.js` came from the cache | `Cache-Control: no-cache` on every response, and `?v=2` on script links |

**Tools we used:** Railway build and runtime logs (`railway logs`: the migrations and the server start), browser DevTools (Network: status codes and the `Authorization` header; Console: JavaScript errors), Swagger (every endpoint with and without a token), and `curl` for quick checks of the live site.

**AI assistance:** we used an AI assistant to read error messages and logs and to suggest fixes. Every suggestion was checked before keeping it: we ran it locally, then on the live site, and checked the status codes and the data in the database.

**Checked on the live site:** register (201), the same email again (409), a short password (422), a wrong password (401), login → token, no token / a bad token (401), a calendar event (201), an overlapping event (409), another user's data (403), deleting your own account (204, after which the token no longer works).

---

# ⚙️ Backend: REST API

## 🧭 The three workflows

| # | Workflow | Business rules |
|---|---|---|
| 1 | **Calendar** (users + events) | Email is unique (case-insensitive). No events in the past. Two timed events of one user can't overlap. Both times or none (all-day). An event created by a trip can only change through the trip. A user with planned trips can't be deleted; deleting a user removes all their data. Free days of a month. |
| 2 | **Places** (places + reviews + favorites) | Search by category, name, max price, min rating; sort by rating, price or distance. A place's rating is the average of its reviews. One review per user per place. A place name is unique. A place used by trips can't be deleted. |
| 3 | **Trips and budget** (users + places + events) | Price quote: distance × road factor, rush hour and weather multipliers (`data/traffic.json`). Walking only up to 3 km. A trip must fit the user's **monthly budget**. Planning a trip **creates a calendar event**, so it can't overlap other plans. Status: `planned` → `completed` (not before its day) or `cancelled` (frees the calendar). Finished trips never change again. |

**Sign-up, login and access rules** (`backend/app/security.py`):
- The password must be at least 8 characters, and the email can't be taken already (409).
- Passwords are stored only as a salted PBKDF2-SHA256 hash (600 000 rounds), never as typed.
- `POST /auth/login` returns a **JWT access token** (valid 60 minutes). Every protected endpoint needs `Authorization: Bearer <token>`; without one, or with a wrong or expired one: **401**.
- Roles: `user` and `admin`. **Anyone** (no login) may read places and their reviews. A **user** may read and change only their **own** profile, events, trips, reviews, favorites and budget; someone else's: **403**. An **admin** may do everything, and is the only one who can list or add users and add, change or delete places.
- The website keeps the token in `localStorage` and sends it with every request to our API. Logout = forgetting the token. `calendar.html` sends you to the login page if you have no valid token.

## 📡 Endpoints

| Method | Path | What it does |
|---|---|---|
| POST | `/auth/register` | Sign up (name, email, password) |
| POST | `/auth/login` | Log in: returns `{"access_token": ..., "token_type": "bearer"}` |
| GET | `/auth/me` | Who is logged in (401 without a valid token) |
| POST, GET | `/users` | Create / list users (admin only) |
| GET, PATCH, DELETE | `/users/{user_id}` | One user |
| POST, GET | `/events` | Add an event / list with `?user_id=&date_from=&date_to=&type=` |
| GET, PATCH, DELETE | `/events/{event_id}` | One event |
| GET | `/users/{user_id}/free-days?year=&month=` | Days without events |
| GET, POST | `/places` | Search with `?category=&search=&max_check=&min_rating=&near_lat=&near_lon=&sort_by=` (no login) / add (admin) |
| GET, PATCH, DELETE | `/places/{place_id}` | One place with its rating (no login); change / delete (admin) |
| GET, POST | `/places/{place_id}/reviews` | Reviews of a place |
| DELETE | `/places/{place_id}/reviews/{review_id}` | Delete a review |
| GET | `/users/{user_id}/favorites` | Favorite places |
| POST, DELETE | `/users/{user_id}/favorites/{place_id}` | Add / remove a favorite |
| GET | `/trips/quote?user_id=&place_id=&date=&start_time=&transport=&weather=` | Price a trip without saving |
| POST, GET | `/trips` | Plan a trip / list with `?user_id=&status=` |
| GET, PATCH, DELETE | `/trips/{trip_id}` | One trip; PATCH changes its status |
| GET | `/users/{user_id}/budget?year=&month=` | Spent, planned and left this month |

## ❗ Status codes and errors

| Code | When | Body |
|---|---|---|
| 200 / 201 / 204 | OK / created / deleted | the resource / nothing |
| 400 | A business rule is broken (past date, over budget, too far to walk) | `{"error": "business_rule", "message": "..."}` |
| 401 | No token, a wrong or expired token, or wrong email or password | `{"error": "unauthorized", "message": "Wrong email or password"}` |
| 403 | Logged in, but not allowed (someone else's data, or admin only) | `{"error": "forbidden", "message": "You can only access your own data"}` |
| 404 | The id doesn't exist | `{"error": "not_found", "message": "User 99 not found"}` |
| 409 | Clash with existing data (duplicate, overlap, wrong status) | `{"error": "conflict", "message": "..."}` |
| 422 | Wrong types or constraints (Pydantic) | FastAPI's list of field errors |

## 🗄️ Database (PostgreSQL)

| Table | What | Keys and rules |
|---|---|---|
| `users` | name, email, home location, monthly budget, password hash, role | email unique; budget ≥ 0; role `user` or `admin` |
| `places` | name, category, district, location, average bill | name unique in any case (`lower(name)`); bill ≥ 0 |
| `events` | a user's calendar: title, date, start/end time, type | → `users` (deleted with the user); both times or none, end after start; `trip_id` → `trips` for a trip's event |
| `trips` | user, place, date, transport, weather, status, prices | → `users` (deleted with the user), → `places` (a place with trips can't be deleted); status planned / completed / cancelled |
| `reviews` | rating 1–5 and text of a place by a user | → `places`, → `users`; one review per user per place |
| `favorites` | which user likes which place | link table: (`user_id`, `place_id`) is the key |

**Relationships:** one-to-many: a user has many events, trips and reviews; a place has many reviews and trips. One-to-one: a trip has its calendar event. Many-to-many: users ↔ favorite places (through `favorites`). In code: `relationship()` in `backend/app/models.py`.

**Migrations** (from `backend/`, with the database running):
- `alembic upgrade head`: create or update the tables (`run.py` does this on every start).
- After changing `app/models.py`: `alembic revision --autogenerate -m "what changed"`, read the new file in `alembic/versions/`, then `alembic upgrade head`. Commit the file.
- `alembic downgrade base` drops everything; `alembic upgrade head` builds it again.

**Sessions:** every request gets its own SQLAlchemy session (`get_db` in `app/db.py`): it's saved (commit) when the request succeeds, before the answer is sent (`Depends(get_db, scope="function")`), and undone (rollback) if anything fails, so a trip whose calendar event clashes leaves nothing behind. A database rule the services didn't catch first becomes `409 {"error": "conflict", "message": "This change conflicts with existing data"}`.

## 🏗️ Architecture

```
run.py                   # starts everything: python run.py
docker-compose.yml       # PostgreSQL 16 in Docker
requirements.txt
backend/
├── alembic.ini, alembic/ # migrations: alembic/versions/*_initial.py creates all tables
├── app/
│   ├── main.py          # creates the app, adds demo data on start, turns errors into JSON, website folders
│   ├── db.py            # DATABASE_URL, the engine, one session per request (get_db)
│   ├── models.py        # the tables and their relationships (SQLAlchemy)
│   ├── seed.py          # demo data for empty tables
│   ├── security.py      # password hashes, JWT, get_current_user, require_admin, check_owner
│   ├── errors.py        # NotFoundError (404), UnauthorizedError (401), ForbiddenError (403), ConflictError (409), BusinessRuleError (400)
│   ├── utils.py         # Almaty time, distance, password hash
│   ├── schemas/         # Pydantic models: what requests and responses look like
│   │   └── auth.py  users.py  events.py  places.py  trips.py  common.py
│   ├── services/        # business logic: all the rules live here
│   │   └── auth.py  users.py  events.py  places.py  trips.py
│   └── routers/         # endpoints only: take the request → call a service → return
│       └── auth.py  users.py  events.py  places.py  trips.py  pages.py (the website's pages)
└── tests/               # fresh_db.py (test database)  test_models.py  test_api.py  test_auth.py  test_security.py  test_pages.py
```

A request goes **router → service → database**: the router gets a session from `get_db` and passes it on, the service checks the rules and reads or writes the models, and `get_db` commits at the end. When a rule is broken, the service raises an error from `errors.py`, and `main.py` turns it into the JSON response above. Routers contain no business logic; they only check who is calling (`security.py`: `get_current_user`, `check_owner`, `require_admin`).

## 👥 Who did what

| Student | Backend | Website |
|---|---|---|
| **Sakhi** | Workflow 1: `schemas/`, `services/`, `routers/` `users.py` + `events.py` | `calendar.html`, `js/calendar.js`, `js/events.js` |
| **Akzhol** | Workflow 2: `schemas/`, `services/`, `routers/` `places.py` | `index.html`, `js/weather.js`, `js/places.js` |
| **Nurdaulet** | Workflow 3: `schemas/`, `services/`, `routers/` `trips.py`; sign-up and login (`auth.py` ×3, `routers/pages.py`); the core: `main.py`, `db.py`, `models.py`, `seed.py`, Alembic, `docker-compose.yml`, `errors.py`, `utils.py`, `run.py` | `login.html`, `register.html`, `js/auth.js`, `js/transport.js`, `js/utils.js`, `css/style.css` |

📖 The presentation guide (files, line numbers, demo steps, likely questions) is in [STUDENTS.md](STUDENTS.md).

---

# 🌐 Website

Four pages share one menu: Главная, Адрес, Погода, Места, Маршрут, Календарь, and Войти / Регистрация (or «👤 Name» and «Выйти» when logged in).
- `index.html`: weather, places, routes and budget. Anyone can open it; «Запланировать» needs a login.
- `calendar.html`: your month calendar, with weather in the days. **Logged-in users only.**
- `login.html`, `register.html`: the forms. After success you land on Главная.

Built with **plain HTML, CSS and JavaScript** (`async/await` + `fetch`), no frameworks. The pages and the API come from the same server, and `js/auth.js` adds the login token to every request to our API.

### 🔌 How the website uses the API

| On the site | API call | File |
|---|---|---|
| Every page opens: who is logged in? | `GET /auth/me` | `js/auth.js` |
| Login / register forms, «Выйти» | `POST /auth/login`, `/auth/register` | `js/auth.js` |
| Calendar page opens, main page forecast marks busy days | `GET /events?user_id=<you>` | `js/events.js` → `loadEvents()` |
| Calendar: «Добавить в этот день» | `POST /events` (the server refuses past dates and overlapping times, and the page shows its message) | `js/events.js` → `addEvent()` |
| Calendar: ✕ on an event | `DELETE /events/{id}` | `js/events.js` → `deleteEvent()` |
| Main page: «Запланировать» on a route | `POST /events` (type `trip`, all day) | `js/transport.js` |
| Main page: 2GIS doesn't answer | `GET /places?sort_by=rating` (ratings from our reviews) | `js/places.js` → `loadBackupPlaces()` |

Trips planned through the API (`POST /trips`) appear in the calendar too, without a ✕: they can only change through the trip.

## ✨ Features

| Feature | Where the data comes from |
|---|---|
| 🔑 Sign-up, login, logout; the calendar is private | **our API** (`/auth/*`) |
| 🌡️ Weather now, outfit tips, sunset time | Open-Meteo (free, no key) |
| 📆 5-day forecast: click a day for its description (temperatures, rain chance, wind, what to wear, your plans); the best free day for a walk is marked | Open-Meteo |
| 💨 Air quality (AQI, PM2.5) | Open-Meteo Air Quality |
| 📍 Your address → coordinates, or «Найти меня» → your exact address; address and budget are remembered between pages | 2GIS Geocoder / `navigator.geolocation` / `localStorage` |
| 🗺️ Places by category or free search: rating, reviews, open now, distance, budget check | 2GIS Places API |
| ⭐ Favorites | `localStorage` |
| 🚗 Taxi time with real traffic jams + price | 2GIS Routing (car) + `data/traffic.json` |
| 🚌 Bus route: which bus, where to get on and off | 2GIS Public Transport API |
| 💰 Budget table: round trip + average bill, what's left | our own calculation |
| 📅 Month calendar: several events per day with start and end time and type, weather for 14 days in the cells, upcoming events, month stats | **our API** (`/events`) + Open-Meteo |
| 🔗 «Запланировать» on a route adds it to the calendar and links to that day (`calendar.html#2026-11-05`) | **our API** (`POST /events`) |
| 🛟 If 2GIS fails, places come from our own list | **our API** (`GET /places`) |

### How the files talk to each other

They are plain `<script>` tags loaded in order, so a variable or function from an earlier file can be used in a later one:

```
index.html:
config.js    → KEYS                (2GIS key)
utils.js     → getJson, escapeHtml, distanceKm, ALMATY
auth.js      → currentUser, userReady  → events.js (whose events), transport.js (login needed to plan)
events.js    → events, eventsOn(), addEvent()  → weather.js (busy days), transport.js ("Запланировать")
weather.js   → currentWeather      → places.js (rain tip), transport.js (taxi price)
             → renderForecast()    ← transport.js calls it after "Запланировать"
transport.js → userPoint           → places.js (distance, "ближе ко мне")
             → showTrip(place)     ← places.js "Маршрут" button
places.js

calendar.html:  utils.js → auth.js → events.js → calendar.js
login.html, register.html:  utils.js → auth.js
```

⚠️ The 2GIS key in `js/config.js` is visible in the browser. `js/config.js` is in `.gitignore`: don't push it, and don't put a paid key in it.

## 📁 Project structure

```
almatyHelper/
├── run.py                # python run.py → http://127.0.0.1:8000
├── docker-compose.yml    # PostgreSQL
├── requirements.txt
├── backend/              # FastAPI app (see above)
├── index.html            # home page
├── calendar.html         # calendar page (login needed)
├── login.html, register.html
├── css/style.css
├── js/                   # website scripts
└── data/
    ├── locations.json    # places for the demo data
    └── traffic.json      # rush hours, price multipliers, fares, speeds
```
