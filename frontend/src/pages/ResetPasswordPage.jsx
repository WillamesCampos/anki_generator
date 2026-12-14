import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { confirmPasswordReset } from "../api/auth";
import Button from "../components/ui/Button";
import Input from "../components/ui/Input";
import "./LoginPage.css";

export default function ResetPasswordPage() {
  const [searchParams] = useSearchParams();
  const uid = searchParams.get("uid");
  const token = searchParams.get("token");

  const [newPassword1, setNewPassword1] = useState("");
  const [newPassword2, setNewPassword2] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [done, setDone] = useState(false);

  if (!uid || !token) {
    return (
      <main className="login-page">
        <h1 className="login-page__title">Invalid link</h1>
        <p className="login-page__error">
          This password reset link is incomplete or invalid.
        </p>
        <Link to="/forgot-password" className="login-page__divider">
          Request a new link
        </Link>
      </main>
    );
  }

  if (done) {
    return (
      <main className="login-page">
        <h1 className="login-page__title">Password reset</h1>
        <p className="login-page__google-message">Your password was changed successfully.</p>
        <Link to="/login" className="login-page__divider">
          Go to login
        </Link>
      </main>
    );
  }

  async function handleSubmit(event) {
    event.preventDefault();

    if (newPassword1 !== newPassword2) {
      setError("Passwords do not match.");
      return;
    }

    setError("");
    setSubmitting(true);
    try {
      await confirmPasswordReset({ uid, token, newPassword1, newPassword2 });
      setDone(true);
    } catch {
      setError("Could not reset the password. The link may have expired or already been used.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="login-page">
      <h1 className="login-page__title">Create a new password</h1>

      <form className="login-page__form" onSubmit={handleSubmit}>
        <Input
          label="New password"
          type="password"
          value={newPassword1}
          onChange={(event) => setNewPassword1(event.target.value)}
          required
        />
        <Input
          label="Confirm new password"
          type="password"
          value={newPassword2}
          onChange={(event) => setNewPassword2(event.target.value)}
          required
        />
        {error && <p className="login-page__error">{error}</p>}
        <Button type="submit">{submitting ? "Saving…" : "Reset password"}</Button>
      </form>
    </main>
  );
}
