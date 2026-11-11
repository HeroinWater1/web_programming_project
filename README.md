# 🏔️ almatyHelper — Personal City Assistant

A city helper for people who live in Almaty: plan your days, find places, and know what a trip will cost before you go.

**One app:** a FastAPI server (`backend/`) serves both the website (HTML, CSS, plain JavaScript) and its REST API, with sign-up and login.

## 🚀 How to run

```bash
pip install -r requirements.txt
python run.py
```

Then open **http://127.0.0.1:8000**. You can also double-click `run.py`.
The same with uvicorn directly, from the project folder: `uvicorn app.main:app --reload --app-dir backend`.

- **Swagger UI** (every API endpoint): http://127.0.0.1:8000/docs
- **Demo accounts:** `aliya@mail.kz` and `timur@mail.kz`, password `almaty2026`. Or register your own.
- **Data** is kept in memory and saved to `data/db.json` after every change. On first start that file is created with the demo data (2 users, 8 places, 3 reviews, 1 favorite). Delete it to start fresh.
- **2GIS key** (places and routes on the home page): copy `js/config.example.js` to `js/config.js` and put your key there (dev.2gis.com). Without it, the site still works and shows our own place list.

**Tests** (from `backend/`): `python -m tests.test_api`, `python -m tests.test_auth`, `python -m tests.test_pages`, `python -m tests.test_storage`. They use a temp file, never your `data/db.json`. `pytest` works too, if installed.

---

# ⚙️ Backend: REST API

## 🧭 The three workflows

| # | Workflow | Business rules |
|---|---|---|
| 1 | **Calendar** (users + events) | Email is unique (case-insensitive). No events in the past. Two timed events of one user can't overlap. Both times or none (all-day). An event created by a trip can only change through the trip. A user with planned trips can't be deleted; deleting a user removes all their data. Free days of a month. |
| 2 | **Places** (places + reviews + favorites) | Search by category, name, max price, min rating; sort by rating, price or distance. A place's rating is the average of its reviews. One review per user per place. A place name is unique. A place used by trips can't be deleted. |
| 3 | **Trips and budget** (users + places + events) | Price quote: distance × road factor, rush hour and weather multipliers (`data/traffic.json`). Walking only up to 3 km. A trip must fit the user's **monthly budget**. Planning a trip **creates a calendar event**, so it can't overlap other plans. Status: `planned` → `completed` (not before its day) or `cancelled` (frees the calendar). Finished trips never change again. |

**Sign-up and login:**
- The password must be at least 8 characters, and the email can't be taken already.
- Passwords are stored only as a SHA-256 hash, never as typed.
- Login keeps a random token in the `session` cookie. Logout ends it.
- `calendar.html` is only for logged-in users; others are sent to the login page.

## 📡 Endpoints

| Method | Path | What it does |
|---|---|---|
| POST | `/auth/register` | Sign up (name, email, password) and log in |
| POST | `/auth/login`, `/auth/logout` | Log in (sets the `session` cookie) / log out |
| GET | `/auth/me` | Who is logged in (401 if nobody) |
| POST, GET | `/users` | Create / list users |
| GET, PATCH, DELETE | `/users/{user_id}` | One user |
| POST, GET | `/events` | Add an event / list with `?user_id=&date_from=&date_to=&type=` |
| GET, PATCH, DELETE | `/events/{event_id}` | One event |
| GET | `/users/{user_id}/free-days?year=&month=` | Days without events |
| GET, POST | `/places` | Search with `?category=&search=&max_check=&min_rating=&near_lat=&near_lon=&sort_by=` / add |
| GET, PATCH, DELETE | `/places/{place_id}` | One place with its rating |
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
| 401 | Not logged in, or wrong email or password | `{"error": "unauthorized", "message": "Wrong email or password"}` |
| 404 | The id doesn't exist | `{"error": "not_found", "message": "User 99 not found"}` |
| 409 | Clash with existing data (duplicate, overlap, wrong status) | `{"error": "conflict", "message": "..."}` |
| 422 | Wrong types or constraints (Pydantic) | FastAPI's list of field errors |

## 🏗️ Architecture

```
run.py                   # starts the app: python run.py
requirements.txt
backend/
├── app/
│   ├── main.py          # creates the app, loads the data, saves after changes, website folders
│   ├── database.py      # "tables" (dicts) + data/db.json load/save + demo data (seed)
│   ├── errors.py        # NotFoundError (404), UnauthorizedError (401), ConflictError (409), BusinessRuleError (400)
│   ├── utils.py         # Almaty time, distance, password hash
│   ├── schemas/         # Pydantic models: what requests and responses look like
│   │   └── auth.py  users.py  events.py  places.py  trips.py  common.py
│   ├── services/        # business logic: all the rules live here
│   │   └── auth.py  users.py  events.py  places.py  trips.py
│   └── routers/         # endpoints only: take the request → call a service → return
│       └── auth.py  users.py  events.py  places.py  trips.py  pages.py (the website's pages)
└── tests/               # test_api.py  test_auth.py  test_pages.py  test_storage.py
```

A request goes **router → service → database**. When a rule is broken, the service raises an error from `errors.py`, and `main.py` turns it into the JSON response above. Routers contain no logic. After every POST, PATCH or DELETE, `main.py` saves all data to `data/db.json`.

## 👥 Who did what

| Student | Backend | Website |
|---|---|---|
| **Sakhi** | Workflow 1: `schemas/`, `services/`, `routers/` `users.py` + `events.py` | `calendar.html`, `js/calendar.js`, `js/events.js` |
| **Akzhol** | Workflow 2: `schemas/`, `services/`, `routers/` `places.py` | `index.html`, `js/weather.js`, `js/places.js` |
| **Nurdaulet** | Workflow 3: `schemas/`, `services/`, `routers/` `trips.py`; sign-up and login (`auth.py` ×3, `routers/pages.py`); the core: `main.py`, `database.py`, `errors.py`, `utils.py`, `run.py` | `login.html`, `register.html`, `js/auth.js`, `js/transport.js`, `js/utils.js`, `css/style.css` |

📖 The presentation guide (files, line numbers, demo steps, likely questions) is in [STUDENTS.md](STUDENTS.md).

---

# 🌐 Website

Four pages share one menu: Главная, Адрес, Погода, Места, Маршрут, Календарь, and Войти / Регистрация (or «👤 Name» and «Выйти» when logged in).
- `index.html`: weather, places, routes and budget. Anyone can open it; «Запланировать» needs a login.
- `calendar.html`: your month calendar, with weather in the days. **Logged-in users only.**
- `login.html`, `register.html`: the forms. After success you land on Главная.

Built with **plain HTML, CSS and JavaScript** (`async/await` + `fetch`), no frameworks. The pages and the API come from the same server, so the browser sends the `session` cookie with every request by itself.

### 🔌 How the website uses the API

| On the site | API call | File |
|---|---|---|
| Every page opens: who is logged in? | `GET /auth/me` | `js/auth.js` |
| Login / register forms, «Выйти» | `POST /auth/login`, `/auth/register`, `/auth/logout` | `js/auth.js` |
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
├── requirements.txt
├── backend/              # FastAPI app (see above)
├── index.html            # home page
├── calendar.html         # calendar page (login needed)
├── login.html, register.html
├── css/style.css
├── js/                   # website scripts
└── data/
    ├── db.json           # all data, created on first start (not in git)
    ├── locations.json    # places for the demo data
    └── traffic.json      # rush hours, price multipliers, fares, speeds
```
