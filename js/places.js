// Assignment 7: SKIP — the website, already defended
// Student 2: search places with 2GIS, open/closed now, distance, budget check, favorites

// avgCheck is our own guess of the average bill, 2GIS doesn't give prices
const CATEGORIES = [
  { name: "☕ Кофейни", query: "кофейня", avgCheck: 2000 },
  { name: "🍽️ Рестораны", query: "ресторан", avgCheck: 7000 },
  { name: "🌳 Парки", query: "парк", avgCheck: 0, outdoor: true },
  { name: "🎬 Кино", query: "кинотеатр", avgCheck: 3000 },
  { name: "🛍️ ТРЦ", query: "торговый центр", avgCheck: 5000 },
  { name: "🎳 Боулинг", query: "боулинг", avgCheck: 4000 },
  { name: "🏛️ Музеи", query: "музей", avgCheck: 1500 }
];

let favorites = JSON.parse(localStorage.getItem("favorites")) || [];

// ---------- Open now? ----------

const DAY_KEYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

// shortcut: hours that pass midnight (e.g. 18:00–02:00) show as "closed" after midnight; fine for a demo
function getOpenText(schedule, now) {
  if (!schedule) return "";
  if (schedule.is_24x7) return "🟢 Круглосуточно";
  const today = schedule[DAY_KEYS[now.getDay()]];
  if (!today) return "🔴 Сегодня выходной";

  const time = now.toTimeString().slice(0, 5); // "14:30"; "HH:MM" strings compare correctly
  for (const hours of today.working_hours) {
    if (time >= hours.from && time < hours.to) return "🟢 Открыто до " + hours.to;
  }
  return "🔴 Закрыто, сегодня " + today.working_hours[0].from + "–" + today.working_hours[0].to;
}

// self-check
const testSchedule = { Mon: { working_hours: [{ from: "08:00", to: "23:00" }] } };
console.assert(getOpenText(testSchedule, new Date("2026-11-02T12:00")) === "🟢 Открыто до 23:00", "getOpenText open");
console.assert(getOpenText(testSchedule, new Date("2026-11-02T23:30")).startsWith("🔴 Закрыто"), "getOpenText closed");
console.assert(getOpenText(testSchedule, new Date("2026-11-03T12:00")) === "🔴 Сегодня выходной", "getOpenText day off");

// ---------- Search ----------

// 2GIS item → our simple place object (same shape for search results, favorites and backup data)
function toPlace(item, avgCheck) {
  return {
    id: item.id,
    name: item.name,
    category: item.rubrics && item.rubrics.length > 0 ? item.rubrics[0].name : "",
    rating: item.reviews ? item.reviews.general_rating : null,
    reviews: item.reviews ? item.reviews.general_review_count : 0,
    address: item.address_name || item.full_name || "",
    lat: item.point.lat,
    lon: item.point.lon,
    openText: getOpenText(item.schedule, new Date()),
    avgCheck: avgCheck
  };
}

async function searchPlaces(query, category) {
  const note = document.getElementById("places-note");
  const from = userPoint || ALMATY; // userPoint comes from transport.js
  note.textContent = "🔍 Ищу «" + query + "» в 2GIS...";

  // Weather tip: rain + an outdoor category → suggest going inside
  const badWeather = currentWeather && (currentWeather.condition === "rain" || currentWeather.condition === "snow");
  const weatherTip = badWeather && category && category.outdoor ? " 🌧️ На улице " + currentWeather.description + " — может, лучше ТРЦ или кино?" : "";

  const params = new URLSearchParams({
    q: query + " Алматы",
    fields: "items.point,items.reviews,items.address,items.schedule,items.rubrics",
    sort: document.getElementById("sort").value, // "rating" or "distance"
    sort_point: from.lon + "," + from.lat,       // 2GIS wants lon first
    page_size: 9,
    key: KEYS.twoGis
  });

  try {
    const data = await getJson("https://catalog.api.2gis.com/3.0/items?" + params);
    if (data.meta.code !== 200) {
      note.textContent = "🤷 Ничего не нашлось по запросу «" + query + "»";
      renderPlaces([], "places-list");
      return;
    }
    const places = data.result.items
      .filter(item => item.point) // some results (streets, districts) have no point
      .map(item => toPlace(item, category ? category.avgCheck : null));
    note.textContent = "Найдено в 2GIS: " + data.result.total + ", показываю " + places.length + "." + weatherTip;
    renderPlaces(places, "places-list");
  } catch (error) {
    note.textContent = "⚠️ 2GIS недоступен (" + error.message + "). Показываю нашу подборку с сервера almatyHelper.";
    try {
      await loadBackupPlaces();
    } catch (serverError) {
      note.textContent = "⚠️ 2GIS недоступен, и наш сервер тоже: " + serverError.message;
    }
  }
}

// Our backend uses English categories; the page shows them in Russian
const CATEGORY_NAMES = {
  park: "Парк", nature: "Природа", mountains: "Горы", mall: "ТРЦ", street: "Улица",
  sport: "Спорт", restaurant: "Ресторан", cafe: "Кафе", cinema: "Кино", museum: "Музей"
};

// Backup: places from our own backend (GET /places, best rating first). The rating is the average of the reviews there.
async function loadBackupPlaces() {
  const data = await api("/places?sort_by=rating"); // api() is in events.js
  const places = data.map(place => ({
    id: "api-" + place.id, // must not clash with 2GIS ids in favorites
    name: place.name,
    category: CATEGORY_NAMES[place.category] || place.category,
    rating: place.rating,
    reviews: place.reviews_count,
    address: place.district + " район",
    lat: place.lat,
    lon: place.lon,
    openText: "",
    avgCheck: place.avg_check
  }));
  renderPlaces(places, "places-list");
}

// ---------- Cards ----------

function budgetText(avgCheck) {
  if (avgCheck === null) return "";
  const budget = Number(document.getElementById("budget").value);
  if (avgCheck === 0) return "<p>💰 Бесплатно ✅</p>";
  if (avgCheck <= budget) return "<p>💰 Средний чек ~" + avgCheck + " тг ✅</p>";
  return "<p class='no'>💰 Средний чек ~" + avgCheck + " тг — дороже бюджета</p>";
}

function isFavorite(place) {
  return favorites.some(fav => fav.id === place.id);
}

function toggleFavorite(place) {
  if (isFavorite(place)) {
    favorites = favorites.filter(fav => fav.id !== place.id);
  } else {
    favorites.push({ ...place, openText: "" }); // "open now" would be out of date by the next visit
  }
  localStorage.setItem("favorites", JSON.stringify(favorites));
  renderPlaces(favorites, "favorites-list");
}

// Draws place cards into the element with id = containerId
function renderPlaces(places, containerId) {
  const list = document.getElementById(containerId);
  list.innerHTML = "";
  if (places.length === 0 && containerId === "favorites-list") {
    list.innerHTML = "<p class='muted'>Нажми ☆ на карточке, чтобы сохранить место</p>";
  }

  for (const place of places) {
    const distance = userPoint ? distanceKm(userPoint, place).toFixed(1) + " км от тебя" : "";
    const rating = place.rating ? "⭐ " + place.rating + (place.reviews ? " (" + place.reviews + " отзывов)" : "") : "нет оценок";
    const link = "https://2gis.kz/almaty/search/" + encodeURIComponent(place.name + " " + place.address);

    const card = document.createElement("div");
    card.className = "place";
    card.innerHTML =
      "<h3>" + escapeHtml(place.name) + "</h3>" +
      "<p class='muted'>" + escapeHtml(place.category) + " · " + rating + "</p>" +
      "<p>📍 " + escapeHtml(place.address) + (distance ? " · " + distance : "") + "</p>" +
      (place.openText ? "<p>" + escapeHtml(place.openText) + "</p>" : "") +
      budgetText(place.avgCheck) +
      "<div class='actions'>" +
      "<button class='route'>🗺️ Маршрут</button>" +
      "<button class='fav small' aria-label='Избранное'>" + (isFavorite(place) ? "★" : "☆") + "</button>" +
      // double quotes: encodeURIComponent leaves ' as is, so a name like "Domino's" would break href='...'
      "<a href=\"" + link + "\" target=\"_blank\" rel=\"noopener\">2GIS ↗</a>" +
      "</div>";

    card.querySelector(".route").addEventListener("click", () => showTrip(place)); // transport.js
    card.querySelector(".fav").addEventListener("click", function () {
      toggleFavorite(place);
      this.textContent = isFavorite(place) ? "★" : "☆";
    });
    list.appendChild(card);
  }
}

// ---------- Buttons and form ----------

// Category buttons are created from the CATEGORIES list
let lastSearch = null; // remembered so changing "sort" repeats the same search

for (const category of CATEGORIES) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "category";
  button.textContent = category.name;
  button.addEventListener("click", function () {
    // highlight only the clicked category
    document.querySelectorAll(".category").forEach(other => other.classList.remove("active"));
    button.classList.add("active");
    lastSearch = { query: category.query, category: category };
    searchPlaces(category.query, category);
  });
  document.getElementById("categories").appendChild(button);
}

document.getElementById("search-form").addEventListener("submit", function (e) {
  e.preventDefault();
  const query = document.getElementById("search").value.trim();
  lastSearch = { query: query, category: null };
  searchPlaces(query, null);
});

document.getElementById("sort").addEventListener("change", function () {
  if (lastSearch) searchPlaces(lastSearch.query, lastSearch.category);
});

renderPlaces(favorites, "favorites-list");
