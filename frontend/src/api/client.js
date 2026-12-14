// Thin access layer for the Django API (/api/v1/...).
//
// Stores the access + refresh tokens (localStorage). On a 401 it renews via
// /auth/token/refresh/ automatically and retries the original call once —
// only if that retry also fails (refresh invalid/expired/missing) is the
// session considered over ("auth:session-expired" event, handled by
// AuthContext).

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1";
const ACCESS_TOKEN_KEY = "anki_generator_access_token";
const REFRESH_TOKEN_KEY = "anki_generator_refresh_token";
const SESSION_EXPIRED_EVENT = "auth:session-expired";

export function getAccessToken() {
  return localStorage.getItem(ACCESS_TOKEN_KEY);
}

export function getRefreshToken() {
  return localStorage.getItem(REFRESH_TOKEN_KEY);
}

export function setTokens({ access, refresh }) {
  if (access) localStorage.setItem(ACCESS_TOKEN_KEY, access);
  if (refresh) localStorage.setItem(REFRESH_TOKEN_KEY, refresh);
}

export function clearTokens() {
  localStorage.removeItem(ACCESS_TOKEN_KEY);
  localStorage.removeItem(REFRESH_TOKEN_KEY);
}

export function onSessionExpired(handler) {
  window.addEventListener(SESSION_EXPIRED_EVENT, handler);
  return () => window.removeEventListener(SESSION_EXPIRED_EVENT, handler);
}

function notifySessionExpired() {
  clearTokens();
  window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT));
}

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

function rawFetch(path, options, token) {
  return fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...options.headers,
    },
  });
}

// Shared between concurrent calls: if two requests get a 401 at the same
// time (e.g. Home firing /reviews/ and /decks/{id}/ close together), only one
// real /auth/token/refresh/ is made — saves a call from the rate-limit
// budget and avoids a race.
let refreshPromise = null;

async function refreshAccessToken() {
  if (!refreshPromise) {
    refreshPromise = (async () => {
      const refresh = getRefreshToken();
      if (!refresh) {
        throw new ApiError("No refresh token available", 401);
      }

      const response = await rawFetch("/auth/token/refresh/", {
        method: "POST",
        body: JSON.stringify({ refresh }),
      });

      if (!response.ok) {
        throw new ApiError("Refresh token invalid or expired", response.status);
      }

      const data = await response.json();
      setTokens({ access: data.access, refresh: data.refresh });
      return data.access;
    })().finally(() => {
      refreshPromise = null;
    });
  }

  return refreshPromise;
}

// Login/Google login must not carry a stored access token — if a stale or
// invalid token is left in localStorage from a previous session, DRF rejects
// the whole request with 401 as soon as it sees an invalid Authorization
// header, before even checking e-mail/password. A real bug: "login doesn't
// work" turned out to be correct credentials blocked by a stale token.
const UNAUTHENTICATED_PATHS = [
  "/auth/login/",
  "/auth/google/",
  "/auth/password/reset/",
  "/auth/password/reset/confirm/",
];

export async function apiFetch(path, options = {}, { isRetry = false } = {}) {
  const token = UNAUTHENTICATED_PATHS.includes(path) ? null : getAccessToken();
  const response = await rawFetch(path, options, token);

  if (response.status === 401 && !isRetry && !path.startsWith("/auth/")) {
    try {
      await refreshAccessToken();
    } catch {
      notifySessionExpired();
      throw new ApiError(`${options.method || "GET"} ${path} failed with 401: session expired`, 401);
    }
    return apiFetch(path, options, { isRetry: true });
  }

  // 403 is distinct from other errors: with group-based permissions it can
  // really happen — an authenticated user without permission for this
  // action. Show a clear message instead of the generic technical text below.
  if (response.status === 403) {
    throw new ApiError("You do not have permission to perform this action.", 403);
  }

  if (!response.ok) {
    const body = await response.text().catch(() => "");
    throw new ApiError(
      `${options.method || "GET"} ${path} failed with ${response.status}${body ? `: ${body}` : ""}`,
      response.status,
    );
  }

  if (response.status === 204) {
    return null;
  }

  return response.json();
}
