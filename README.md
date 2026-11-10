# 🏔️ almatyHelper — Personal City Assistant

A city helper for people who live in Almaty: plan your days, find places, and know what a trip will cost before you go.

The project has two parts:
- **`backend/`: the REST API (Python, FastAPI, Pydantic).** This is the team assignment.
- **The website** (`index.html`, `calendar.html`): plain HTML, CSS and JavaScript with live weather, 2GIS places and routes.

---

# ⚙️ Backend: almatyHelper REST API

## 🚀 How to run

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open **http://127.0.0.1:8000/docs** (Swagger UI) to try every endpoint.
Data is kept in memory and resets on every restart. Demo data is loaded on start: users **1** (Алия) and **2** (Тимур), 8 places, 3 reviews, 1 favorite.

Run the tests (from `backend/`): `python -m tests.test_api`. All 16 tests cover successful, invalid and conflicting requests. `pytest` works too, if installed.

## 🧭 The three workflows

| # | Workflow | Business rules |
|---|---|---|
| 1 | **Calendar** (users + events) | Email is unique (case-insensitive). No events in the past. Two timed events of one user can't overlap. Both times or none (all-day). An event created by a trip can only change through the trip. A user with planned trips can't be deleted; deleting a user removes all their data. Free days of a month. |
| 2 | **Places** (places + reviews + favorites) | Search by category, name, max price, min rating; sort by rating, price or distance. A place's rating is the average of its reviews. One review per user per place. A place name is unique. A place used by trips can't be deleted. |
| 3 | **Trips and budget** (users + places + events) | Price quote: distance × road factor, rush hour and weather multipliers (`data/traffic.json`). Walking only up to 3 km. A trip must fit the user's **monthly budget**. Planning a trip **creates a calendar event**, so it can't overlap other plans. Status: `planned` → `completed` (not before its day) or `cancelled` (frees the calendar). Finished trips never change again. |

## 📡 Endpoints

| Method | Path | What it does |
|---|---|---|
| POST, GET | `/users` | Register / list users |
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
| 404 | The id doesn't exist | `{"error": "not_found", "message": "User 99 not found"}` |
| 409 | Clash with existing data (duplicate, overlap, wrong status) | `{"error": "conflict", "message": "..."}` |
| 422 | Wrong types or constraints (Pydantic) | FastAPI's list of field errors |

## 🏗️ Architecture

```
backend/
├── requirements.txt
├── app/
│   ├── main.py          # creates the app, adds the routers, turns our errors into JSON
│   ├── database.py      # in-memory "tables" (dicts) + demo data (seed)
│   ├── errors.py        # NotFoundError (404), ConflictError (409), BusinessRuleError (400)
│   ├── utils.py         # Almaty time, distance, time helpers
│   ├── schemas/         # Pydantic models: what requests and responses look like
│   │   └── users.py  events.py  places.py  trips.py  common.py
│   ├── services/        # business logic: all the rules live here
│   │   └── users.py  events.py  places.py  trips.py
│   └── routers/         # endpoints only: take the request → call a service → return
│       └── users.py  events.py  places.py  trips.py
└── tests/test_api.py
```

A request goes **router → service → database**. When a rule is broken, the service raises an error from `errors.py`, and `main.py` turns it into the JSON response above. Routers contain no logic.

## 👥 Who did what

| Student | Backend | Website |
|---|---|---|
| **Sakhi** | Workflow 1: `schemas/`, `services/`, `routers/` `users.py` + `events.py` | `calendar.html`, `js/calendar.js`, `js/events.js` |
| **Akzhol** | Workflow 2: `schemas/`, `services/`, `routers/` `places.py` | `index.html`, `js/weather.js`, `js/places.js` |
| **Nurdaulet** | Workflow 3: `schemas/`, `services/`, `routers/` `trips.py` + `main.py`, `errors.py`, `database.py`, `utils.py` | `js/transport.js`, `js/utils.js`, `css/style.css`, login `<dialog>` |

📖 The presentation guide (files, line numbers, Swagger demo steps, likely questions) is in [STUDENTS.md](STUDENTS.md).

---

# 🌐 Website (frontend)

Two pages:
- `index.html`: weather, places, routes and budget. The menu has anchors to each part: `#from`, `#weather`, `#places`, `#route`
- `calendar.html`: a month calendar with weather in the days

Both pages have a «Войти» (log in) window. It is only the form, with no account logic behind it.

Built with **plain HTML, CSS and JavaScript** (`async/await` + `fetch`), no frameworks. **The website is connected to our backend:** calendar events and the backup place list come from the API (see below). Weather, 2GIS places and routes come from external APIs, and favorites stay in `localStorage`.

### 🔌 How the website uses the API

| On the site | API call | File |
|---|---|---|
| Calendar page opens, main page forecast marks busy days | `GET /events?user_id=1` | `js/events.js` → `loadEvents()` |
| Calendar: «Добавить в этот день» | `POST /events` (the server refuses past dates and overlapping times, and the page shows its message) | `js/events.js` → `addEvent()` |
| Calendar: ✕ on an event | `DELETE /events/{id}` | `js/events.js` → `deleteEvent()` |
| Main page: «Запланировать» on a route | `POST /events` (type `trip`, all day) | `js/transport.js` |
| Main page: 2GIS doesn't answer | `GET /places?sort_by=rating` (ratings from our reviews) | `js/places.js` → `loadBackupPlaces()` |

- The login window has no logic yet, so the site always acts as **demo user 1** (`USER_ID` in `js/events.js`).
- The API address is `API_URL` in `js/events.js` (`http://127.0.0.1:8000`).
- The website runs on another address than the API (Live Server: port 5500), so the API allows it with **CORS** (`backend/app/main.py`).
- Trips planned through the API (`POST /trips`) appear in the calendar too, without a ✕: they can only change through the trip.
- If the API isn't running, the calendar says so; the rest of the site still works.

## ✨ Features

| Feature | Where the data comes from |
|---|---|
| 🌡️ Weather now, outfit tips, sunset time | Open-Meteo (free, no key) |
| 📆 5-day forecast + best free day for a walk (uses the calendar) | Open-Meteo |
| 💨 Air quality (AQI, PM2.5) | Open-Meteo Air Quality |
| 📍 Your address → coordinates, or the browser's location | 2GIS Geocoder / `navigator.geolocation` |
| 🗺️ Places by category or free search: rating, reviews, open now, distance, budget check | 2GIS Places API |
| ⭐ Favorites | `localStorage` |
| 🚗 Taxi time with real traffic jams + price | 2GIS Routing (car) + `data/traffic.json` |
| 🚌 Bus route: which bus, where to get on and off | 2GIS Public Transport API |
| 💰 Budget table: round trip + average bill, what's left | our own calculation |
| 📅 Month calendar: several events per day with start and end time and type, weather for 14 days in the cells, upcoming events, month stats | **our API** (`/events`) + Open-Meteo |
| 🔗 «Запланировать» on a route adds it to the calendar and links to that day (`calendar.html#2026-11-05`) | **our API** (`POST /events`) |
| 🔑 Login window (form only, no logic) | `<dialog>` |
| 🛟 If 2GIS fails, places come from our own list | **our API** (`GET /places`) |

### How the files talk to each other

They are plain `<script>` tags loaded in order, so a variable or function from an earlier file can be used in a later one:

```
index.html:
config.js    → KEYS                (2GIS key)
utils.js     → getJson, escapeHtml, distanceKm, ALMATY
events.js    → events, eventsOn(), addEvent()  → weather.js (busy days), transport.js ("Запланировать")
weather.js   → currentWeather      → places.js (rain tip), transport.js (taxi price)
             → renderForecast()    ← transport.js calls it after "Запланировать"
transport.js → userPoint           → places.js (distance, "ближе ко мне")
             → showTrip(place)     ← places.js "Маршрут" button
places.js

calendar.html:
utils.js → events.js → calendar.js   (same events in localStorage, so both pages see the same plans)
```

## 🚀 How to run the website

0. Start the API first (see **How to run** above): `cd backend` → `uvicorn app.main:app --reload`. Keep it running.
1. Copy `js/config.example.js` to `js/config.js` and put your 2GIS key there (get one at dev.2gis.com).
   The browser can't read `.env`, which is why the key lives in `js/config.js`.
2. `fetch()` doesn't work from `file://`, so open the site through a small server:
   - **VS Code**: the **Live Server** extension → right-click `index.html` → *Open with Live Server*
   - or in a terminal: `npx serve .`

⚠️ In a frontend-only site, anyone can see the key in DevTools. `js/config.js` is in `.gitignore`.
Don't push it, and don't put a paid key in it.

## 📁 Project structure

```
almatyHelper/
├── backend/              # REST API (see above)
├── index.html            # main page
├── calendar.html         # calendar page
├── css/style.css
├── js/                   # website scripts
└── data/                 # shared by the website and the API
    ├── locations.json    # places (the API's demo data)
    └── traffic.json      # rush hours, price multipliers, fares, speeds
```
