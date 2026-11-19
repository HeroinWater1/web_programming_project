// Assignment 6: SKIP — the website, already defended
// Nurdaulet: who is logged in, the login/logout part of the menu, and the login and register forms.
// Loaded on every page, right after utils.js. The server keeps the login in a "session" cookie,
// and the browser sends that cookie with every request to our app by itself.

let currentUser = null; // the logged-in user from GET /auth/me, or null

// Every page waits for this before it asks the server for the user's own data
const userReady = loadCurrentUser();

async function loadCurrentUser() {
  try {
    currentUser = await getJson("/auth/me");
  } catch (error) {
    currentUser = null; // 401: not logged in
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

async function logout() {
  await getJson("/auth/logout", { method: "POST" });
  location.href = "index.html";
}

// Sends a login or register form to the server; on success goes to the home page, on error shows why
async function sendAuthForm(event, url, body) {
  event.preventDefault();
  const error = document.getElementById("auth-error");
  error.textContent = "";
  try {
    await getJson(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body)
    });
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
