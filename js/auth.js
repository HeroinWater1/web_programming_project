// Assignment 7: DEFEND — Nurdaulet (the website side of JWT: keep the token, send it as "Authorization: Bearer")
// Nurdaulet: who is logged in, the login/logout part of the menu, and the login and register forms.
// Loaded on every page, right after utils.js. POST /auth/login gives a JWT access token; we keep it in
// localStorage and send it with every request to our API (withToken). Logging out = forgetting the token.

let currentUser = null; // the logged-in user from GET /auth/me, or null

// Every page waits for this before it asks the server for the user's own data
const userReady = loadCurrentUser();

// Adds our token to fetch options: { headers: { Authorization: "Bearer <token>" } }. Only for our own API.
function withToken(options = {}) {
  const token = localStorage.getItem("token");
  if (!token) return options;
  return { ...options, headers: { ...options.headers, Authorization: "Bearer " + token } };
}

async function loadCurrentUser() {
  try {
    currentUser = localStorage.getItem("token") ? await getJson("/auth/me", withToken()) : null;
  } catch (error) {
    currentUser = null; // 401: the token expired or is wrong
    localStorage.removeItem("token");
  }
  // The calendar is personal: without a login, go to the login page
  if (!currentUser && location.pathname.endsWith("calendar.html")) {
    location.href = "login.html";
  }
  renderAuthNav();
  return currentUser;
}

// Logged in: "👤 Name" + «Выйти». Logged out: the «Войти» and «Регистрация» links already in the HTML.
function renderAuthNav() {
  const box = document.getElementById("auth-nav");
  if (!box || !currentUser) return;
  box.innerHTML = "<span>👤 " + escapeHtml(currentUser.name) + "</span> <button type='button' class='secondary'>Выйти</button>";
  box.querySelector("button").addEventListener("click", logout);
}

function logout() {
  localStorage.removeItem("token"); // a JWT can't be "closed" on the server; it simply expires in 60 minutes
  location.href = "index.html";
}

function postJson(url, body) {
  return getJson(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
}

// Sends a login or register form; registering is followed by a login. Then keeps the token and goes home.
async function sendAuthForm(event, url, body) {
  event.preventDefault();
  const error = document.getElementById("auth-error");
  error.textContent = "";
  try {
    if (url === "/auth/register") await postJson(url, body);
    const token = await postJson("/auth/login", { email: body.email, password: body.password });
    localStorage.setItem("token", token.access_token);
    location.href = "index.html";
  } catch (problem) {
    error.textContent = problem.message; // e.g. "Wrong email or password"
  }
}

const loginForm = document.getElementById("login-form");
if (loginForm) {
  loginForm.addEventListener("submit", event => sendAuthForm(event, "/auth/login", {
    email: document.getElementById("login-email").value,
    password: document.getElementById("login-password").value
  }));
}

const registerForm = document.getElementById("register-form");
if (registerForm) {
  registerForm.addEventListener("submit", event => sendAuthForm(event, "/auth/register", {
    name: document.getElementById("reg-name").value,
    email: document.getElementById("reg-email").value,
    password: document.getElementById("reg-password").value
  }));
}
