import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { Tooltip } from "./Tooltip";

describe("Tooltip", () => {
  it("shows tooltip content on focus for keyboard users", async () => {
    const user = userEvent.setup();
    render(
      <Tooltip label="Full message body">
        <p className="truncate">Short…</p>
      </Tooltip>,
    );
    await user.tab();
    expect(screen.getByRole("tooltip", { name: "Full message body" })).toBeInTheDocument();
  });
});
