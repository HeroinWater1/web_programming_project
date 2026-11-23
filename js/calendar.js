// Assignment 7: SKIP — the website, already defended
// Student 1: the calendar page. Month grid, weather in the cells, events of the chosen day, upcoming events.

const TODAY = toIsoDate(new Date());

let shownMonth = new Date();  // which month is on screen
shownMonth.setDate(1);
let selectedDate = TODAY;     // which day is open in the side panel
let dayWeather = {};          // "2026-11-05" → "☀️ 12°", filled by loadCalendarWeather()

// calendar.html#2026-11-07 opens that day (the main page links here after "Запланировать")
if (/^\d{4}-\d{2}-\d{2}$/.test(location.hash.slice(1))) {
  selectedDate = location.hash.slice(1);
  shownMonth = new Date(selectedDate + "T12:00");
  shownMonth.setDate(1);
}

// "2026-11-05" → "четверг, 5 ноября"
function longDate(date) {
  return new Date(date + "T12:00").toLocaleDateString("ru-RU", { weekday: "long", day: "numeric", month: "long" });
}

// ---------- Weather for the next 14 days (Open-Meteo, no key) ----------

function weatherEmoji(code) {
  if (code === 0) return "☀️";
  if (code <= 3) return "⛅";
  if (code === 45 || code === 48) return "🌫️";
  if ((code >= 71 && code <= 77) || code === 85 || code === 86) return "❄️";
  return "🌧️";
}

async function loadCalendarWeather() {
  try {
    const url = "https://api.open-meteo.com/v1/forecast?latitude=" + ALMATY.lat + "&longitude=" + ALMATY.lon +
      "&daily=weather_code,temperature_2m_max&timezone=Asia%2FAlmaty&forecast_days=14";
    const data = await getJson(url);
    for (let i = 0; i < data.daily.time.length; i++) {
      dayWeather[data.daily.time[i]] = weatherEmoji(data.daily.weather_code[i]) + " " + Math.round(data.daily.temperature_2m_max[i]) + "°";
    }
    renderMonth();
  } catch (error) {
    // the calendar works without weather, so we only log it
    console.log("Погода для календаря не загрузилась: " + error.message);
  }
}

// ---------- Month grid ----------

function renderMonth() {
  const grid = document.getElementById("month-grid");
  const year = shownMonth.getFullYear();
  const month = shownMonth.getMonth();
  const daysInMonth = new Date(year, month + 1, 0).getDate(); // day 0 of next month = last day of this one
  // getDay() gives 0 for Sunday. Our week starts on Monday, so Monday → 0 ... Sunday → 6
  const emptyCells = (new Date(year, month, 1).getDay() + 6) % 7;

  // month name alone ("ноябрь") + year, to avoid the "2026 г." ending
  document.getElementById("month-title").textContent =
    shownMonth.toLocaleDateString("ru-RU", { month: "long" }) + " " + year;
  grid.innerHTML = "";

  for (let i = 0; i < emptyCells; i++) {
    grid.appendChild(document.createElement("div"));
  }

  let eventCount = 0;
  let freeDays = 0;

  for (let day = 1; day <= daysInMonth; day++) {
    const date = toIsoDate(new Date(year, month, day));
    const dayEvents = eventsOn(date);
    eventCount += dayEvents.length;
    if (dayEvents.length === 0) freeDays++;

    const cell = document.createElement("button");
    cell.type = "button";
    cell.className = "cell";
    if (date === TODAY) cell.classList.add("today");
    if (date === selectedDate) cell.classList.add("selected");
    if (date < TODAY) cell.classList.add("past");
    if (dayEvents.length > 0) cell.classList.add("busy-day");
    cell.setAttribute("aria-label", longDate(date) + ", событий: " + dayEvents.length);

    let html = "<span class='num'>" + day + "</span>";
    if (dayWeather[date]) html += "<span class='wx'>" + dayWeather[date] + "</span>";
    // show at most 2 events in a cell, the rest as "+N"
    for (const event of dayEvents.slice(0, 2)) {
      html += "<span class='tag " + event.type + "'>" + EVENT_TYPES[event.type].emoji + " " + escapeHtml(event.title) + "</span>";
    }
    if (dayEvents.length > 2) html += "<span class='more'>ещё " + (dayEvents.length - 2) + "</span>";
    cell.innerHTML = html;

    cell.addEventListener("click", function () {
      selectedDate = date;
      renderAll();
    });
    grid.appendChild(cell);
  }

  document.getElementById("month-stats").textContent =
    "В этом месяце событий: " + eventCount + ", свободных дней: " + freeDays + ".";
}

// ---------- Side panel: the chosen day ----------

function renderDay() {
  document.getElementById("day-title").textContent = longDate(selectedDate);
  const list = document.getElementById("day-events");
  const dayEvents = eventsOn(selectedDate);
  list.innerHTML = "";

  // Past days: show the events, but hide the form (events.js also refuses past dates)
  const isPastDay = selectedDate < TODAY;
  document.getElementById("event-form").hidden = isPastDay;
  document.getElementById("past-note").hidden = !isPastDay;
  // Today: the browser itself won't accept a start time earlier than now
  document.getElementById("event-time").min = selectedDate === TODAY ? currentTime() : "";

  if (dayEvents.length === 0) {
    list.innerHTML = isPastDay
      ? "<li class='muted'>В этот день ничего не было.</li>"
      : "<li class='muted'>Свободный день. Добавь что-нибудь ниже.</li>";
  }
  for (const event of dayEvents) {
    const item = document.createElement("li");
    item.className = "event " + event.type;
    item.innerHTML =
      "<span class='time'>" + (event.time ? event.time + "–" + event.end : "весь день") + "</span>" +
      "<span>" + EVENT_TYPES[event.type].emoji + " " + escapeHtml(event.title) +
      "<small>" + EVENT_TYPES[event.type].name + (event.tripId ? " · поездка №" + event.tripId : "") + "</small></span>";
    // An event made by a trip belongs to that trip: the server refuses to delete it (409), so we show no button
    if (!event.tripId) {
      const button = document.createElement("button");
      button.className = "small";
      button.textContent = "✕";
      button.setAttribute("aria-label", "Удалить «" + event.title + "»");
      button.addEventListener("click", async function () {
        try {
          await deleteEvent(event.id);
          renderAll();
        } catch (error) {
          alert("Не удалось удалить: " + error.message);
        }
      });
      item.appendChild(button);
    }
    list.appendChild(item);
  }
}

// ---------- Upcoming events ----------

function renderUpcoming() {
  const list = document.getElementById("upcoming");
  const upcoming = events
    .filter(event => event.date >= TODAY)
    .sort((a, b) => (a.date + a.time).localeCompare(b.date + b.time))
    .slice(0, 5);
  list.innerHTML = "";

  if (upcoming.length === 0) {
    list.innerHTML = "<li class='muted'>Впереди ничего не запланировано.</li>";
  }
  for (const event of upcoming) {
    const item = document.createElement("li");
    const link = document.createElement("button");
    link.className = "link";
    link.textContent = EVENT_TYPES[event.type].emoji + " " + longDate(event.date) + (event.time ? ", " + event.time : "") + " — " + event.title;
    link.addEventListener("click", function () {
      selectedDate = event.date;
      shownMonth = new Date(event.date + "T12:00");
      shownMonth.setDate(1);
      renderAll();
    });
    item.appendChild(link);
    list.appendChild(item);
  }
}

function renderAll() {
  renderMonth();
  renderDay();
  renderUpcoming();
}

// ---------- Buttons and form ----------

function changeMonth(step) {
  shownMonth.setMonth(shownMonth.getMonth() + step);
  renderMonth();
}

document.getElementById("prev-month").addEventListener("click", () => changeMonth(-1));
document.getElementById("next-month").addEventListener("click", () => changeMonth(1));
document.getElementById("today-button").addEventListener("click", function () {
  selectedDate = TODAY;
  shownMonth = new Date();
  shownMonth.setDate(1);
  renderAll();
});

// Event type options come from EVENT_TYPES, so a new type only has to be added in events.js
for (const key in EVENT_TYPES) {
  const option = document.createElement("option");
  option.value = key;
  option.textContent = EVENT_TYPES[key].emoji + " " + EVENT_TYPES[key].name;
  document.getElementById("event-type").appendChild(option);
}

document.getElementById("event-form").addEventListener("submit", async function (e) {
  e.preventDefault();
  const time = document.getElementById("event-time").value;
  const end = document.getElementById("event-end").value;
  if ((time === "") !== (end === "")) {
    alert("Укажи и начало, и конец — или оставь оба пустыми, если событие на весь день.");
    return;
  }
  try {
    // the server checks the rules: not in the past, end after start, no overlap with other events
    await addEvent(selectedDate, document.getElementById("event-title").value, time, end, document.getElementById("event-type").value);
  } catch (error) {
    alert("Не получилось добавить: " + error.message);
    return;
  }
  e.target.reset();
  renderAll();
});

// Start: draw the empty calendar right away, then fill it when the events arrive from the server
async function start() {
  renderAll();
  loadCalendarWeather();
  try {
    await userReady; // auth.js: who is logged in (the server only shows this page to logged-in users)
    await loadEvents();
    renderAll();
  } catch (error) {
    const note = document.getElementById("server-note");
    note.textContent = "⚠️ События не загрузились: " + error.message;
    note.hidden = false;
  }
}

start();
