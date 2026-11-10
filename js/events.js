// Student 1: the list of events, saved in localStorage. Used on both pages:
// calendar.html shows and edits it, index.html uses it for busy days and "Запланировать".

const EVENT_TYPES = {
  study: { name: "Учёба", emoji: "📚" },
  work: { name: "Работа", emoji: "💼" },
  meet: { name: "Встреча", emoji: "☕" },
  trip: { name: "Прогулка", emoji: "🗺️" },
  other: { name: "Другое", emoji: "📌" }
};

let events = JSON.parse(localStorage.getItem("events")) || [];

// Events saved by the older version of the site had no id, time or type
events.forEach((event, index) => {
  if (!event.id) event.id = Date.now() + index;
  if (!event.time) event.time = "";
  if (!EVENT_TYPES[event.type]) event.type = "other";
});

function saveEvents() {
  localStorage.setItem("events", JSON.stringify(events));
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
function isInPast(date, time) {
  const today = toIsoDate(new Date());
  return date < today || (date === today && time !== "" && time < currentTime());
}

// Returns false (and saves nothing) if the date is in the past
function addEvent(date, title, time, type) {
  if (isInPast(date, time || "")) return false;
  events.push({ id: Date.now(), date: date, title: title, time: time || "", type: type || "other" });
  saveEvents();
  return true;
}

function deleteEvent(id) {
  events = events.filter(event => event.id !== id);
  saveEvents();
}

// self-checks
console.assert(toIsoDate(new Date(2026, 0, 5)) === "2026-01-05", "toIsoDate is broken");
console.assert(isInPast("2000-01-01", "") && !isInPast("2999-01-01", "00:00"), "isInPast is broken");
console.assert(!isInPast(toIsoDate(new Date()), ""), "isInPast: today without time is allowed");
