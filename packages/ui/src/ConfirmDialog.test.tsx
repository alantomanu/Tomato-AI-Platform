import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ConfirmDialog } from "./ConfirmDialog";

describe("ConfirmDialog", () => {
  it("does not render when closed", () => {
    render(
      <ConfirmDialog open={false} title="T" message="Body" onClose={vi.fn()} onConfirm={vi.fn()} />,
    );
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("calls onClose when cancel clicked", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    render(
      <ConfirmDialog
        open
        title="Delete?"
        message="Sure?"
        cancelLabel="No"
        confirmLabel="Yes"
        onClose={onClose}
        onConfirm={vi.fn()}
      />,
    );
    await user.click(screen.getByRole("button", { name: "No" }));
    expect(onClose).toHaveBeenCalled();
  });
});
