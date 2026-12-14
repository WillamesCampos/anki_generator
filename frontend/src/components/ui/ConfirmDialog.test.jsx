import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test, vi } from "vitest";

import ConfirmDialog from "./ConfirmDialog";

describe("ConfirmDialog", () => {
  test("does not render when closed", () => {
    render(<ConfirmDialog open={false} title="Delete deck" onConfirm={() => {}} onCancel={() => {}} />);

    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  test("warns about the seven days and requires explicit confirmation", async () => {
    const user = userEvent.setup();
    const onConfirm = vi.fn();
    const onCancel = vi.fn();

    render(
      <ConfirmDialog
        open
        title="Delete deck"
        message="This deck will enter the retention window before permanent removal."
        onConfirm={onConfirm}
        onCancel={onCancel}
      />,
    );

    expect(screen.getByRole("dialog", { name: "Delete deck" })).toHaveTextContent("7 days");

    await user.click(screen.getByRole("button", { name: "Cancel" }));
    await user.click(screen.getByRole("button", { name: "Confirm deletion" }));

    expect(onCancel).toHaveBeenCalledOnce();
    expect(onConfirm).toHaveBeenCalledOnce();
  });
});
