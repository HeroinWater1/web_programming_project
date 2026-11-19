// Assignment 6: SKIP — the website, already defended
// Shared helpers used by all three students

// Center of Almaty, used when the user hasn't entered an address yet
const ALMATY = { lat: 43.2389, lon: 76.9286 };

// fetch + error check + JSON in one place, so every API call is just: await getJson(url)
async function getJson(url, options) {
  const response = await fetch(url, options);
  // 204 = "No Content": empty body, e.g. 2GIS found no bus route. response.json() would crash on it.
  if (response.status === 204) return null;
  const data = await response.json();
  if (!response.ok) {
    // our backend and 2GIS send {"message": ...}; FastAPI validation errors (422) send {"detail": [{"msg": ...}]}
    const detail = Array.isArray(data.detail) ? data.detail[0].msg : data.detail;
    throw new Error(data.message || detail || "ошибка " + response.status);
  }
  return data;
}

// API data goes into innerHTML, so we escape it: a place called "<script>" must stay plain text
function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text;
  return div.innerHTML;
}

// Straight-line distance between two points on Earth (haversine formula)
function distanceKm(a, b) {
  const toRad = deg => deg * Math.PI / 180;
  const dLat = toRad(b.lat - a.lat);
  const dLon = toRad(b.lon - a.lon);
  const h = Math.sin(dLat / 2) ** 2 +
    Math.cos(toRad(a.lat)) * Math.cos(toRad(b.lat)) * Math.sin(dLon / 2) ** 2;
  return 6371 * 2 * Math.asin(Math.sqrt(h));
}

// self-check: Парк Горького → Медеу is about 15.5 km
console.assert(Math.abs(distanceKm({ lat: 43.2567, lon: 76.9286 }, { lat: 43.1597, lon: 77.0661 }) - 15.5) < 0.1, "distanceKm is broken");
