import { apiFetch, clearTokens, getRefreshToken, setTokens } from "./client";

// Response shape confirmed against the installed dj-rest-auth 7.2.0
// (JWTSerializer): {"access": ..., "refresh": ..., "user": {...}}.
//
// Login only — sign-up and linking a Google account with the same e-mail
// are in the PRD backlog, pending the e-mail verification decision.
export async function loginWithPassword(email, password) {
  const data = await apiFetch("/auth/login/", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
  setTokens({ access: data.access, refresh: data.refresh });
  return data.user;
}

export async function loginWithGoogle(googleAccessToken) {
  const data = await apiFetch("/auth/google/", {
    method: "POST",
    body: JSON.stringify({ access_token: googleAccessToken }),
  });
  setTokens({ access: data.access, refresh: data.refresh });
  return data.user;
}

// Always resolves (the backend returns 200 even for unknown e-mails, so it
// never reveals whether an account exists — see
// apps/accounts/tests/test_password_reset.py).
export function requestPasswordReset(email) {
  return apiFetch("/auth/password/reset/", {
    method: "POST",
    body: JSON.stringify({ email }),
  });
}

// `uid`/`token` come from the query string of the e-mailed link (see
// apps/accounts/serializers.py — custom url_generator).
export function confirmPasswordReset({ uid, token, newPassword1, newPassword2 }) {
  return apiFetch("/auth/password/reset/confirm/", {
    method: "POST",
    body: JSON.stringify({
      uid,
      token,
      new_password1: newPassword1,
      new_password2: newPassword2,
    }),
  });
}

export async function logout() {
  const refresh = getRefreshToken();
  try {
    if (refresh) {
      await apiFetch("/auth/logout/", {
        method: "POST",
        body: JSON.stringify({ refresh }),
      });
    }
  } finally {
    clearTokens();
  }
}
