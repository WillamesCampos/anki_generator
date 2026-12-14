import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, test, vi } from "vitest";

import { confirmPasswordReset } from "../api/auth";
import ResetPasswordPage from "./ResetPasswordPage";

vi.mock("../api/auth", () => ({
  confirmPasswordReset: vi.fn(),
}));

function renderPage(search = "?uid=1&token=abc-123") {
  return render(
    <MemoryRouter initialEntries={[`/reset-password${search}`]}>
      <Routes>
        <Route path="/reset-password" element={<ResetPasswordPage />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("reset password", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  test("a link without uid/token shows the invalid-link state", () => {
    renderPage("");

    expect(screen.getByRole("heading", { name: "Invalid link" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Request a new link" })).toHaveAttribute(
      "href",
      "/forgot-password",
    );
  });

  test("mismatched passwords never call the API", async () => {
    const user = userEvent.setup();
    renderPage();

    await user.type(screen.getByLabelText("New password"), "new-password-123");
    await user.type(screen.getByLabelText("Confirm new password"), "something-else");
    await user.click(screen.getByRole("button", { name: "Reset password" }));

    expect(await screen.findByText("Passwords do not match.")).toBeInTheDocument();
    expect(confirmPasswordReset).not.toHaveBeenCalled();
  });

  test("success shows a confirmation and calls the API with the URL's uid/token", async () => {
    const user = userEvent.setup();
    confirmPasswordReset.mockResolvedValue({ detail: "ok" });
    renderPage();

    await user.type(screen.getByLabelText("New password"), "new-password-123");
    await user.type(screen.getByLabelText("Confirm new password"), "new-password-123");
    await user.click(screen.getByRole("button", { name: "Reset password" }));

    expect(await screen.findByRole("heading", { name: "Password reset" })).toBeInTheDocument();
    expect(confirmPasswordReset).toHaveBeenCalledWith({
      uid: "1",
      token: "abc-123",
      newPassword1: "new-password-123",
      newPassword2: "new-password-123",
    });
  });

  test("an invalid/expired token shows an error message", async () => {
    const user = userEvent.setup();
    confirmPasswordReset.mockRejectedValue(new Error("400"));
    renderPage();

    await user.type(screen.getByLabelText("New password"), "new-password-123");
    await user.type(screen.getByLabelText("Confirm new password"), "new-password-123");
    await user.click(screen.getByRole("button", { name: "Reset password" }));

    expect(
      await screen.findByText(
        "Could not reset the password. The link may have expired or already been used.",
      ),
    ).toBeInTheDocument();
  });
});
