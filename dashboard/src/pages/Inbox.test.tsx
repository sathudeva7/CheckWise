import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { fetchTickets } from "../lib/api";
import { InboxPage } from "./Inbox";

vi.mock("../lib/api", () => ({
  fetchTickets: vi.fn(() => Promise.resolve({ items: [], next_cursor: null })),
  fetchDepartments: vi.fn(() => Promise.resolve([])),
}));

afterEach(cleanup);

describe("Inbox", () => {
  it("lists the newest tickets first unless the officer picks another order", async () => {
    render(
      <MemoryRouter>
        <InboxPage />
      </MemoryRouter>,
    );
    await waitFor(() => expect(fetchTickets).toHaveBeenCalledWith({}, "newest"));
    expect((screen.getByLabelText("Order") as HTMLSelectElement).value).toBe("newest");
    expect(screen.getByText("Every department · Newest first")).toBeTruthy();
  });
});
