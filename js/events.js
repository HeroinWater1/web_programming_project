// Assignment 7: SKIP — only api() changed: it sends the login token (withToken from auth.js)
// Student 1: the logged-in user's calendar events, stored in our backend (/events). Used on both pages:
// calendar.html shows and edits them, index.html uses them for busy days and "Запланировать".
// The site and the API are one app, so paths like "/events" go to our own server.
// currentUser comes from auth.js.

const EVENT_TYPES = {
  study: { name: "Учёба", emoji: "📚" },
  work: { name: "Работа", emoji: "💼" },
  meeting: { name: "Встреча", emoji: "☕" },
  trip: { name: "Прогулка", emoji: "🗺️" },
  other: { name: "Другое", emoji: "📌" }
};

// A copy of the user's events from the server. Pages read it directly, so drawing stays simple and instant.
let events = [];

// Every call to our backend goes through here, with the login token
async function api(path, options) {
  try {
    return await getJson(path, withToken(options));
  } catch (error) {
    // fetch() throws a TypeError when it can't reach the server at all
    if (error instanceof TypeError) {
      throw new Error("сервер almatyHelper не отвечает (запусти: python run.py)");
    }
    throw error; // our API's own message: overlap, past date...
  }
}

// The server sends "10:00:00" and trip_id; the pages use "10:00" and tripId
function fromServer(event) {
  return {
    id: event.id,
    date: event.date,
    time: event.start_time ? event.start_time.slice(0, 5) : "",
    end: event.end_time ? event.end_time.slice(0, 5) : "",
    title: event.title,
    type: event.type,
    tripId: event.trip_id
  };
}

async function loadEvents() {
  if (!currentUser) {
    events = []; // not logged in: no personal events
    return;
  }
  const data = await api("/events?user_id=" + currentUser.id);
  events = data.map(fromServer);
}

// time and end: both "HH:MM" or both "" (all-day event). Throws an Error with the server's message.
async function addEvent(date, title, time, end, type) {
  const data = await api("/events", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      user_id: currentUser.id,
      title: title,
      date: date,
      start_time: time || null,
      end_time: end || null,
      type: type || "other"
    })
  });
  events.push(fromServer(data));
}

async function deleteEvent(id) {
  await api("/events/" + id, { method: "DELETE" });
  events = events.filter(event => event.id !== id);
}

// Date object → "2026-11-05" in local time (toISOString() would use UTC and can shift the day)
function toIsoDate(date) {
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return date.getFullYear() + "-" + month + "-" + day;
}

// All events of one day, earliest time first
function eventsOn(date) {
  return events
    .filter(event => event.date === date)
    .sort((a, b) => a.time.localeCompare(b.time));
}

// "14:05" right now, same format as <input type="time">
function currentTime() {
  return new Date().toTimeString().slice(0, 5);
}

// A past day, or today at a time that has already passed. "YYYY-MM-DD" and "HH:MM" strings compare correctly.
// The server checks this too; here it only hides the form and the past dates in the page.
function isInPast(date, time) {
  const today = toIsoDate(new Date());
  return date < today || (date === today && time !== "" && time < currentTime());
}

// self-checks
console.assert(toIsoDate(new Date(2026, 0, 5)) === "2026-01-05", "toIsoDate is broken");
console.assert(isInPast("2000-01-01", "") && !isInPast("2999-01-01", "00:00"), "isInPast is broken");
console.assert(fromServer({ id: 1, date: "2026-11-05", start_time: "10:00:00", end_time: null, title: "x", type: "work", trip_id: null }).time === "10:00", "fromServer is broken");
