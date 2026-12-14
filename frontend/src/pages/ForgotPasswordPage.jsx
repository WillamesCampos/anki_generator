import { useState } from "react";
import { Link } from "react-router-dom";

import { requestPasswordReset } from "../api/auth";
import Button from "../components/ui/Button";
import Input from "../components/ui/Input";
import "./LoginPage.css";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [submitted, setSubmitted] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setSubmitting(true);
    try {
      await requestPasswordReset(email);
    } catch {
      // Ignored on purpose: always show the same message on success or
      // error — the backend never reveals whether the e-mail exists (always
      // 200), and the frontend follows the same principle.
    } finally {
      setSubmitting(false);
      setSubmitted(true);
    }
  }

  return (
    <main className="login-page">
      <h1 className="login-page__title">Forgot my password</h1>

      {submitted ? (
        <p className="login-page__google-message">
          If that e-mail is registered, you will receive a link to reset your password.
        </p>
      ) : (
        <form className="login-page__form" onSubmit={handleSubmit}>
          <Input
            label="E-mail"
            type="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            required
          />
          <Button type="submit">{submitting ? "Sending…" : "Send link"}</Button>
        </form>
      )}

      <Link to="/login" className="login-page__divider">
        Back to login
      </Link>
    </main>
  );
}
