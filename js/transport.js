// Assignment 6: SKIP — the website, already defended
// Student 3: where the user is, traffic now, real routes from 2GIS (taxi + bus), budget table

let traffic = null;   // data/traffic.json
let userPoint = null; // { lat, lon, name }, used by places.js for distance and sorting

const ROUTING = "https://routing.api.2gis.com/";

// ---------- Traffic by hour (data/traffic.json) ----------

async function loadTraffic() {
  const chip = document.getElementById("traffic-chip");
  try {
    traffic = await getJson("data/traffic.json");
    const now = getTrafficNow();
    const percent = Math.round((now.multiplier - 1) * 100);
    chip.textContent = "🚗 " + now.label + (percent > 0 ? " (такси +" + percent + "%)" : "");
    chip.className = percent > 50 ? "chip bad" : percent > 20 ? "chip warn" : "chip good";
  } catch (error) {
    chip.textContent = "🚗 Нет данных о трафике";
  }
}

// Returns { multiplier, label } and, during a time period, its end hour
function getTrafficNow() {
  const hour = new Date().getHours();
  const day = new Date().getDay(); // 0 = Sunday, 6 = Saturday

  if (day === 0 || day === 6) {
    if (hour >= 11 && hour <= 19) return { multiplier: 1.3, label: "Выходные — умеренный трафик" };
    return { multiplier: 1.0, label: "Выходные — дороги свободны" };
  }
  const periods = Object.values(traffic.peak_hours).concat(Object.values(traffic.free_hours));
  for (const period of periods) {
    if (hour >= period.start && hour < period.end) return period;
  }
  return { multiplier: 1.0, label: "Ночь — дороги свободны" };
}

function taxiPrice(km, trafficMultiplier) {
  const condition = currentWeather ? currentWeather.condition : "clear";
  const weatherMultiplier = traffic.weather_multipliers[condition] || 1;
  // bad weather adds only half of its multiplier, otherwise rain would make taxis 2x more expensive
  const price = km * traffic.taxi_base_rate_per_km * trafficMultiplier * (1 + (weatherMultiplier - 1) * 0.5);
  return Math.max(600, Math.round(price / 100) * 100); // 600 тг minimum fare, rounded to 100
}

// ---------- Where is the user ----------

function setUserPoint(point) {
  userPoint = point;
  document.getElementById("location-chip").textContent = "📍 " + point.name;
  document.getElementById("location-status").textContent = "✅ " + point.name;
  document.getElementById("address").value = point.name.replace("Алматы, ", "");
  // remembered in the browser, so the address is still there after opening another page
  localStorage.setItem("userPoint", JSON.stringify(point));
}

// Coordinates → the address at that place (2GIS reverse geocoding). Used by «Найти меня».
async function addressAt(point) {
  try {
    const params = new URLSearchParams({ lat: point.lat, lon: point.lon, fields: "items.point", key: KEYS.twoGis });
    const data = await getJson("https://catalog.api.2gis.com/3.0/items/geocode?" + params);
    if (data.meta.code === 200) return data.result.items[0].full_name; // e.g. "Алматы, проспект Абая, 10"
  } catch (error) {
    // no address found: the coordinates still work for routes
  }
  return "Адрес не найден, координаты " + point.lat.toFixed(5) + ", " + point.lon.toFixed(5);
}

// Address text → coordinates, using the 2GIS geocoder
async function findAddress(text) {
  const params = new URLSearchParams({ q: "Алматы, " + text, fields: "items.point", key: KEYS.twoGis });
  const data = await getJson("https://catalog.api.2gis.com/3.0/items/geocode?" + params);
  const item = data.meta.code === 200 ? data.result.items[0] : null;
  // for nonsense text 2GIS returns just the city "Алматы", which is not a real address
  if (!item || !item.point || item.full_name === "Алматы") {
    throw new Error("адрес не найден, попробуй улицу и номер дома");
  }
  return { lat: item.point.lat, lon: item.point.lon, name: item.full_name || text };
}

// error.code from the browser → a message that says what to do
const GEO_ERRORS = {
  1: "доступ к геолокации запрещён — разреши его (значок 🔒 слева от адреса сайта) или введи адрес",
  2: "не удалось определить место — включи геолокацию в настройках Windows или введи адрес",
  3: "геолокация не ответила за 10 секунд — попробуй ещё раз или введи адрес"
};

// navigator.geolocation works with callbacks, so we wrap it in a Promise to be able to use await
function getBrowserLocation() {
  return new Promise((resolve, reject) => {
    navigator.geolocation.getCurrentPosition(
      position => resolve({ lat: position.coords.latitude, lon: position.coords.longitude }), // the address is looked up next
      error => reject(new Error(GEO_ERRORS[error.code])),
      { timeout: 10000 }
    );
  });
}

document.getElementById("from-form").addEventListener("submit", async function (e) {
  e.preventDefault();
  const status = document.getElementById("location-status");
  status.textContent = "🔍 Ищу адрес...";
  try {
    setUserPoint(await findAddress(document.getElementById("address").value));
  } catch (error) {
    status.textContent = "❌ " + error.message;
  }
});

document.getElementById("geo-button").addEventListener("click", async function () {
  const status = document.getElementById("location-status");
  status.textContent = "📡 Определяю местоположение...";
  try {
    const point = await getBrowserLocation();
    status.textContent = "🔍 Ищу адрес...";
    point.name = await addressAt(point);
    setUserPoint(point);
  } catch (error) {
    status.textContent = "❌ " + error.message;
  }
});

// The address and the budget are kept in the browser (localStorage), so they survive switching pages
const savedPoint = JSON.parse(localStorage.getItem("userPoint"));
if (savedPoint) setUserPoint(savedPoint);

const budgetInput = document.getElementById("budget");
if (localStorage.getItem("budget") !== null) budgetInput.value = localStorage.getItem("budget");
budgetInput.addEventListener("input", () => localStorage.setItem("budget", budgetInput.value));

// ---------- Routes from 2GIS ----------

// Car route with real traffic jams → { km, minutes }
async function getCarRoute(from, to) {
  const body = {
    points: [{ type: "stop", lat: from.lat, lon: from.lon }, { type: "stop", lat: to.lat, lon: to.lon }],
    transport: "car",
    route_mode: "fastest",
    traffic_mode: "jam",
    output: "summary"
  };
  const data = await getJson(ROUTING + "routing/7.0.0/global?key=" + KEYS.twoGis, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body)
  });
  if (data === null || !data.result) throw new Error("2GIS не нашёл дорогу на машине");
  const route = data.result[0];
  return { km: route.length / 1000, minutes: Math.round(route.duration / 60) };
}

// Public transport route → { minutes, rides, steps } or null if 2GIS has no route
async function getBusRoute(from, to) {
  const body = {
    source: { point: { lat: from.lat, lon: from.lon } },
    target: { point: { lat: to.lat, lon: to.lon } },
    transport: ["bus", "trolleybus", "tram", "metro"]
  };
  const routes = await getJson(ROUTING + "public_transport/2.0?key=" + KEYS.twoGis, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body)
  });
  if (!Array.isArray(routes) || routes.length === 0) return null;

  const best = routes[0]; // 2GIS puts the best route first
  return {
    minutes: Math.round(best.total_duration / 60),
    rides: best.movements.filter(m => m.type === "passage").length, // every ride is paid separately
    steps: best.movements.map(movementToText).filter(text => text !== "")
  };
}

// One part of the route → one line of text
function movementToText(movement) {
  if (movement.type === "walkway") {
    return movement.waypoint.comment ? "🚶 " + movement.waypoint.comment : "";
  }
  if (movement.type === "passage" && movement.routes) {
    const route = movement.routes[0];
    const stops = movement.platforms ? movement.platforms.names : [];
    const icon = route.subtype === "metro" ? "🚇 " : "🚌 ";
    return icon + route.subtype_name + " №" + route.names.join(", №") +
      ": сесть «" + movement.waypoint.name + "» → выйти «" + stops[stops.length - 1] + "» (" + stops.length + " ост.)";
  }
  return "";
}

// ---------- Trip card ----------

// Called from places.js when the user clicks "Маршрут"
async function showTrip(place) {
  const box = document.getElementById("trip");
  box.scrollIntoView({ behavior: "smooth" });
  if (userPoint === null) {
    box.innerHTML = "👆 Сначала укажи, откуда ты едешь (введи адрес или нажми «Найти меня»).";
    return;
  }
  if (traffic === null) {
    box.textContent = "Данные о трафике ещё не загрузились, попробуй через секунду.";
    return;
  }

  box.textContent = "🗺️ Строю маршрут через 2GIS...";
  try {
    // Both requests start at the same time; Promise.all waits until both have finished
    const [car, bus] = await Promise.all([getCarRoute(userPoint, place), getBusRoute(userPoint, place)]);
    renderTrip(place, car, bus);
  } catch (error) {
    box.textContent = "❌ Не удалось построить маршрут: " + error.message;
  }
}

function renderTrip(place, car, bus) {
  const now = getTrafficNow();
  const budget = Number(document.getElementById("budget").value);
  const avgCheck = place.avgCheck || 0;

  const options = [{ name: "🚗 Такси", minutes: car.minutes, price: taxiPrice(car.km, now.multiplier) }];
  if (bus) options.push({ name: "🚌 Автобус", minutes: bus.minutes, price: bus.rides * traffic.bus_flat_rate });
  if (car.km < 3) options.push({ name: "🚶 Пешком", minutes: Math.round(car.km / traffic.walk_speed_kmh * 60), price: 0 });

  let rows = "";
  for (const option of options) {
    const road = option.price * 2; // there and back
    const left = budget - road - avgCheck;
    const share = budget > 0 ? Math.round(road / budget * 100) : 0;
    rows +=
      "<tr><td>" + option.name + "</td>" +
      "<td>~" + option.minutes + " мин</td>" +
      "<td>" + road + " тг</td>" +
      "<td>" + share + "%" + (share > 30 ? " ⚠️" : "") + "</td>" +
      "<td class='" + (left >= 0 ? "ok" : "no") + "'>" + left + " тг " + (left >= 0 ? "✅" : "❌") + "</td></tr>";
  }

  // Advice: during a peak, how long to wait and how much the taxi gets cheaper
  let advice = "✅ Сейчас хорошее время — выезжай, когда готов.";
  if (now.multiplier > 1.5) {
    const date = new Date();
    const wait = now.end * 60 - (date.getHours() * 60 + date.getMinutes());
    const saving = (taxiPrice(car.km, now.multiplier) - taxiPrice(car.km, 1)) * 2;
    advice = "⚠️ " + now.label + ". Выедешь через " + wait + " мин — такси туда-обратно дешевле на ~" + saving + " тг. Автобус надёжнее.";
  }
  if (currentWeather && currentWeather.condition === "rain") advice += " 🌧️ Дождь — такси дорожает.";

  const steps = bus
    ? "<ol class='steps'>" + bus.steps.map(step => "<li>" + escapeHtml(step) + "</li>").join("") + "</ol>"
    : "<p class='muted'>2GIS не нашёл маршрут на общественном транспорте.</p>";

  document.getElementById("trip").innerHTML =
    "<h3>" + escapeHtml(userPoint.name) + " → " + escapeHtml(place.name) + "</h3>" +
    "<p class='muted'>" + car.km.toFixed(1) + " км по дороге · средний чек ~" + avgCheck + " тг · бюджет " + budget + " тг</p>" +
    "<p>" + advice + "</p>" +
    "<table><tr><th>Транспорт</th><th>Время</th><th>Туда-обратно</th><th>Доля бюджета</th><th>Останется</th></tr>" + rows + "</table>" +
    "<h3>🚌 Как доехать на автобусе" + (bus ? " (~" + bus.minutes + " мин)" : "") + "</h3>" + steps +
    "<div class='plan' id='plan'><input type='date' id='plan-date' min='" + toIsoDate(new Date()) + "' aria-label='Дата'> <button id='plan-button'>📅 Запланировать</button></div>";

  document.getElementById("plan-button").addEventListener("click", async function () {
    const date = document.getElementById("plan-date").value;
    if (date === "") {
      alert("Выбери дату");
      return;
    }
    // min= on the input can be bypassed by typing, so we check here too (events.js)
    if (isInPast(date, "")) {
      alert("Этот день уже прошёл. Выбери сегодня или позже.");
      return;
    }
    // The calendar is personal, so planning needs a login (auth.js)
    if (!currentUser) {
      document.getElementById("plan").innerHTML = "Войди, чтобы планировать: <a href='login.html'>Войти</a> или <a href='register.html'>создать аккаунт</a>.";
      return;
    }
    // events.js: warn if the day already has plans, but let the user decide
    const busy = eventsOn(date);
    if (busy.length > 0 && !confirm("В этот день уже есть: " + busy.map(event => event.title).join(", ") + ". Всё равно добавить?")) {
      return;
    }
    try {
      // saved on our server (events.js → POST /events), as an all-day event; the API allows titles up to 80 characters
      await addEvent(date, place.name.slice(0, 80), "", "", "trip");
    } catch (error) {
      alert("Не получилось запланировать: " + error.message);
      return;
    }
    renderForecast(); // weather.js: the day is busy now
    document.getElementById("plan").innerHTML =
      "✅ Добавлено на " + dayName(date) + ". <a href='calendar.html#" + date + "'>Открыть в календаре</a>";
  });
}

loadTraffic();
