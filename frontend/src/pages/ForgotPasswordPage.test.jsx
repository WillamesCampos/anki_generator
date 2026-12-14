import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, test, vi } from "vitest";

import { requestPasswordReset } from "../api/auth";
import ForgotPasswordPage from "./ForgotPasswordPage";

vi.mock("../api/auth", () => ({
  requestPasswordReset: vi.fn(),
}));

function renderPage() {
  return render(
    <MemoryRouter>
      <ForgotPasswordPage />
    </MemoryRouter>,
  );
}

describe("forgot password", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  test("sends the e-mail and shows the same message on success", async () => {
    const user = userEvent.setup();
    requestPasswordReset.mockResolvedValue({ detail: "ok" });

    renderPage();

    await user.type(screen.getByLabelText("E-mail"), "ana@example.com");
    await user.click(screen.getByRole("button", { name: "Send link" }));

    expect(
      await screen.findByText(
        "If that e-mail is registered, you will receive a link to reset your password.",
      ),
    ).toBeInTheDocument();
    expect(requestPasswordReset).toHaveBeenCalledWith("ana@example.com");
  });

  test("shows the same message even when the call fails (never reveals whether the e-mail exists)", async () => {
    const user = userEvent.setup();
    requestPasswordReset.mockRejectedValue(new Error("network error"));

    renderPage();

    await user.type(screen.getByLabelText("E-mail"), "does-not-exist@example.com");
    await user.click(screen.getByRole("button", { name: "Send link" }));

    expect(
      await screen.findByText(
        "If that e-mail is registered, you will receive a link to reset your password.",
      ),
    ).toBeInTheDocument();
  });
});
