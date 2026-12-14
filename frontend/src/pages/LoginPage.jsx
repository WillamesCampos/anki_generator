import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { loginWithGoogle, loginWithPassword } from "../api/auth";
import Button from "../components/ui/Button";
import Input from "../components/ui/Input";
import useAuth from "../context/useAuth";
import "./LoginPage.css";

// Public Client ID of the same OAuth project whose Client ID/Secret go in
// django/.env (GOOGLE_OAUTH_CLIENT_ID/SECRET) — see frontend/.env.example.
// Without it, the Google button is replaced by a configuration hint.
const GOOGLE_CLIENT_ID = import.meta.env.VITE_GOOGLE_CLIENT_ID;

export default function LoginPage() {
  const navigate = useNavigate();
  const { markAuthenticated } = useAuth();
  const tokenClientRef = useRef(null);

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!GOOGLE_CLIENT_ID || !window.google?.accounts?.oauth2) return;

    // OAuth2 "token client" flow (access_token), not the newer Google
    // Identity Services "Sign In" button (which returns an ID token/JWT) —
    // the backend (allauth's GoogleOAuth2Adapter/OAuth2Client, see
    // apps/accounts/views.py) expects a real OAuth2 access_token.
    tokenClientRef.current = window.google.accounts.oauth2.initTokenClient({
      client_id: GOOGLE_CLIENT_ID,
      scope: "openid email profile",
      callback: async (response) => {
        if (!response.access_token) return;
        await loginWithGoogle(response.access_token);
        markAuthenticated();
        navigate("/", { replace: true });
      },
    });
  }, [markAuthenticated, navigate]);

  function handleGoogleLogin() {
    if (!tokenClientRef.current) {
      console.error("Google Identity Services did not load (VITE_GOOGLE_CLIENT_ID missing or script blocked).");
      return;
    }
    tokenClientRef.current.requestAccessToken();
  }

  async function handlePasswordLogin(event) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await loginWithPassword(email, password);
      markAuthenticated();
      navigate("/", { replace: true });
    } catch {
      setError("Incorrect e-mail or password.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="login-page">
      <h1 className="login-page__title">Anki Generator</h1>

      <form className="login-page__form" onSubmit={handlePasswordLogin}>
        <Input
          label="E-mail"
          type="email"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          required
        />
        <Input
          label="Password"
          type="password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          required
        />
        {error && <p className="login-page__error">{error}</p>}
        <Button type="submit">{submitting ? "Signing in…" : "Sign in"}</Button>
        <Link to="/forgot-password" className="login-page__divider">
          Forgot my password
        </Link>
      </form>

      <div className="login-page__divider">or</div>

      {GOOGLE_CLIENT_ID ? (
        <Button onClick={handleGoogleLogin} variant="secondary">
          Sign in with Google
        </Button>
      ) : (
        <p className="login-page__google-message">
          Google login is not configured yet (<code>VITE_GOOGLE_CLIENT_ID</code> is empty). See{" "}
          <code>frontend/README.md</code>.
        </p>
      )}
    </main>
  );
}
