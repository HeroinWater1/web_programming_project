// Assignment 7: SKIP — the website, already defended
// Student 2: current weather + 5-day forecast + air quality (Open-Meteo, free, no API key), outfit tips

let currentWeather = null; // used by places.js and transport.js; null until loaded
let forecastDays = [];     // one item per day, drawn together with busy days from events.js
let selectedDay = null;    // the date of the day whose details are shown under the forecast

// Open-Meteo returns a number (WMO weather code). This table turns it into text + emoji.
const WEATHER_CODES = {
  0: "☀️ ясно",
  1: "🌤️ почти ясно",
  2: "⛅ переменная облачность",
  3: "☁️ пасмурно",
  45: "🌫️ туман",
  48: "🌫️ изморозь",
  51: "🌦️ лёгкая морось",
  53: "🌦️ морось",
  55: "🌧️ сильная морось",
  61: "🌦️ небольшой дождь",
  63: "🌧️ дождь",
  65: "🌧️ сильный дождь",
  71: "🌨️ небольшой снег",
  73: "🌨️ снег",
  75: "❄️ сильный снег",
  77: "🌨️ снежная крупа",
  80: "🌦️ ливень",
  81: "🌧️ сильный ливень",
  82: "⛈️ очень сильный ливень",
  85: "🌨️ снегопад",
  86: "❄️ сильный снегопад",
  95: "⛈️ гроза",
  96: "⛈️ гроза с градом",
  99: "⛈️ сильная гроза с градом"
};

// Weather code → one of the keys of weather_multipliers in traffic.json
function codeToCondition(code) {
  if (code === 0) return "clear";
  if (code <= 3) return "cloudy";
  if (code === 45 || code === 48) return "fog";
  if ((code >= 71 && code <= 77) || code === 85 || code === 86) return "snow";
  return "rain"; // drizzle, rain, showers, thunderstorm
}

// "2026-11-05" → "чт, 5"
function dayName(date) {
  return new Date(date + "T12:00").toLocaleDateString("ru-RU", { weekday: "short", day: "numeric" });
}

// "🌤️ почти ясно" → "почти ясно" (our texts always start with one emoji and a space)
function textOnly(text) {
  return text.slice(text.indexOf(" ") + 1);
}

// Greeting and sky color depend on the time of day. The CSS colors the sky by the class on <body>.
function showGreeting() {
  const hour = new Date().getHours();
  let part = "night";
  let greeting = "Доброй ночи";
  if (hour >= 5 && hour < 11) {
    part = "morning";
    greeting = "Доброе утро";
  } else if (hour >= 11 && hour < 17) {
    part = "day";
    greeting = "Добрый день";
  } else if (hour >= 17 && hour < 22) {
    part = "evening";
    greeting = "Добрый вечер";
  }
  document.body.className = "sky-" + part; // "sky-" so it never clashes with other classes like .day
  document.getElementById("greeting").textContent = greeting + ", Алматы!";
}

function getOutfitTips(weather) {
  const tips = [];
  if (weather.feelsLike < 0) tips.push("🧥 Тёплая куртка, шапка и перчатки");
  else if (weather.feelsLike < 10) tips.push("🧥 Куртка или пальто");
  else if (weather.feelsLike < 18) tips.push("👕 Лёгкая куртка или худи");
  else tips.push("👕 Футболка и лёгкая одежда");

  if (weather.condition === "rain") tips.push("☔ Возьми зонт или непромокаемую куртку");
  if (weather.condition === "snow") tips.push("🥾 Непромокаемая обувь — на улице снег");
  if (weather.wind > 5) tips.push("💨 Ветрено — пригодится ветровка");
  tips.push("🏔️ В горах (Медеу, Шымбулак) на 5–8°C холоднее — возьми слой потеплее");
  tips.push("🌇 Темнеет в " + weather.sunset);
  return tips;
}

// One request gives both the weather now and the forecast for the next days
async function loadWeather() {
  const chip = document.getElementById("weather-chip");
  const info = document.getElementById("weather-info");
  try {
    const url = "https://api.open-meteo.com/v1/forecast?latitude=" + ALMATY.lat + "&longitude=" + ALMATY.lon +
      "&current=temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m" +
      "&daily=weather_code,temperature_2m_max,temperature_2m_min,apparent_temperature_max," +
      "precipitation_probability_max,wind_speed_10m_max,sunset" +
      "&timezone=Asia%2FAlmaty&forecast_days=6&wind_speed_unit=ms";
    const data = await getJson(url);

    currentWeather = {
      temp: Math.round(data.current.temperature_2m),
      feelsLike: Math.round(data.current.apparent_temperature),
      humidity: data.current.relative_humidity_2m,
      wind: Math.round(data.current.wind_speed_10m),
      description: WEATHER_CODES[data.current.weather_code] || "осадки",
      condition: codeToCondition(data.current.weather_code),
      sunset: data.daily.sunset[0].slice(11, 16) // "2026-11-03T16:41" → "16:41"
    };

    const tips = getOutfitTips(currentWeather);
    chip.textContent = "🌡️ " + currentWeather.temp + "°C, " + currentWeather.description;
    document.getElementById("summary").textContent =
      "Сейчас " + currentWeather.temp + "°C, " + textOnly(currentWeather.description) + ". " +
      textOnly(tips[0]) + " — в самый раз.";
    info.innerHTML =
      "<p class='big'>" + currentWeather.temp + "°C</p>" +
      "<p>" + currentWeather.description + ", ощущается как " + currentWeather.feelsLike + "°C</p>" +
      "<p class='muted'>Влажность " + currentWeather.humidity + "% · ветер " + currentWeather.wind + " м/с</p>";
    document.getElementById("outfit").innerHTML = tips
      .map(tip => "<li>" + tip + "</li>")
      .join("");

    // daily.* are parallel arrays: daily.time[i] goes with daily.temperature_2m_max[i], and so on.
    // Index 0 is today, so we start from 1 to get the next 5 days.
    forecastDays = [];
    for (let i = 1; i < data.daily.time.length; i++) {
      forecastDays.push({
        date: data.daily.time[i], // "2026-11-05", same format as the calendar
        max: Math.round(data.daily.temperature_2m_max[i]),
        min: Math.round(data.daily.temperature_2m_min[i]),
        description: WEATHER_CODES[data.daily.weather_code[i]] || "осадки",
        condition: codeToCondition(data.daily.weather_code[i]),
        // the same names as currentWeather, so getOutfitTips() works for any day
        feelsLike: Math.round(data.daily.apparent_temperature_max[i]),
        wind: Math.round(data.daily.wind_speed_10m_max[i]),
        rainChance: data.daily.precipitation_probability_max[i],
        sunset: data.daily.sunset[i].slice(11, 16)
      });
    }
    selectedDay = forecastDays[0].date; // tomorrow is open first
    renderForecast();
  } catch (error) {
    chip.textContent = "🌡️ Погода недоступна";
    info.textContent = "Не удалось загрузить погоду: " + error.message;
    document.getElementById("summary").textContent = "Погоду сейчас не узнать, но места и маршруты работают.";
  }
}

// Best day = not busy, no rain or snow, and the warmest of those
function findBestDay(days, busyDates) {
  let best = null;
  for (const day of days) {
    const dry = day.condition !== "rain" && day.condition !== "snow";
    if (dry && !busyDates.includes(day.date) && (best === null || day.max > best.max)) {
      best = day;
    }
  }
  return best;
}

// self-check: the busy warm day is skipped, the rainy day is skipped
console.assert(findBestDay([
  { date: "d1", max: 25, condition: "clear" },
  { date: "d2", max: 30, condition: "rain" },
  { date: "d3", max: 20, condition: "fog" }
], ["d1"]).date === "d3", "findBestDay is broken");

// Also called from transport.js after "Запланировать", so busy days update right away
function renderForecast() {
  if (forecastDays.length === 0) return;
  const busyDates = events.map(event => event.date); // events come from events.js
  const best = findBestDay(forecastDays, busyDates);
  const box = document.getElementById("forecast");
  box.innerHTML = "";

  for (const day of forecastDays) {
    const busy = busyDates.includes(day.date);
    const isBest = best !== null && day.date === best.date;
    // each day is a button: a click shows that day's details below
    const card = document.createElement("button");
    card.type = "button";
    card.className = "day";
    if (busy) card.classList.add("busy");
    if (day.date === selectedDay) card.classList.add("selected");
    card.setAttribute("aria-pressed", day.date === selectedDay);
    card.innerHTML =
      "<b>" + dayName(day.date) + "</b>" +
      "<span class='emoji'>" + day.description.split(" ")[0] + "</span>" +
      "<span>" + day.min + "° … " + day.max + "°</span>" +
      "<small>" + (busy ? "📌 занят" : textOnly(day.description)) + "</small>" +
      (isBest ? "<small class='best-badge'>🌟 лучший</small>" : "");
    card.addEventListener("click", function () {
      selectedDay = day.date;
      renderForecast();
    });
    box.appendChild(card);
  }

  renderDayDetails(forecastDays.find(day => day.date === selectedDay), best, busyDates);

  document.getElementById("best-day").textContent = best
    ? "🌟 Лучший свободный день для прогулки: " + dayName(best.date) + ", до " + best.max + "°C, " + best.description
    : "😕 В ближайшие дни нет свободного дня без осадков";
}

// The description of the chosen day: weather, what to wear, and the user's plans that day
function renderDayDetails(day, best, busyDates) {
  const fullDate = new Date(day.date + "T12:00").toLocaleDateString("ru-RU", { weekday: "long", day: "numeric", month: "long" });
  const plans = events.filter(event => event.date === day.date).map(event => escapeHtml(event.title));

  let walk = "🌂 Не лучший день для прогулки: " + textOnly(day.description) + ".";
  if (busyDates.includes(day.date)) walk = "📌 В этот день у тебя планы: " + plans.join(", ") + ".";
  else if (best !== null && day.date === best.date) walk = "🌟 Лучший свободный день для прогулки на этой неделе.";
  else if (day.condition !== "rain" && day.condition !== "snow") walk = "🙂 Подходит для прогулки.";

  document.getElementById("day-details").innerHTML =
    "<h4>" + fullDate + " — " + day.description + "</h4>" +
    "<p>От " + day.min + "° до " + day.max + "°C, днём ощущается как " + day.feelsLike + "°C. " +
    "Вероятность осадков " + day.rainChance + "%, ветер до " + day.wind + " м/с.</p>" +
    "<p>" + walk + "</p>" +
    "<ul>" + getOutfitTips(day).map(tip => "<li>" + tip + "</li>").join("") + "</ul>";
}

async function loadAirQuality() {
  const chip = document.getElementById("air-chip");
  try {
    const url = "https://air-quality-api.open-meteo.com/v1/air-quality?latitude=" + ALMATY.lat +
      "&longitude=" + ALMATY.lon + "&current=us_aqi,pm2_5";
    const data = await getJson(url);
    const aqi = data.current.us_aqi;
    const text = " (AQI " + aqi + ", PM2.5 " + Math.round(data.current.pm2_5) + ")";

    if (aqi <= 50) {
      chip.textContent = "💨 Воздух хороший" + text;
      chip.className = "chip good";
    } else if (aqi <= 100) {
      chip.textContent = "💨 Воздух умеренный" + text;
      chip.className = "chip warn";
    } else {
      chip.textContent = "💨 Воздух вредный — лучше в помещении" + text;
      chip.className = "chip bad";
    }
  } catch (error) {
    chip.textContent = "💨 Нет данных о воздухе";
  }
}

showGreeting();
loadWeather();
loadAirQuality();

// Busy days come from our server (events.js), only for a logged-in user (auth.js).
// Whichever arrives last, the forecast or the events, redraws it.
userReady
  .then(loadEvents)
  .then(renderForecast)
  .catch(error => console.log("События с сервера не загрузились: " + error.message));
