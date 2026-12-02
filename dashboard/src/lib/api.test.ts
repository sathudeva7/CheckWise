import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("./auth", () => ({ getToken: () => Promise.resolve("test-token") }));

import { ApiError, fetchDepartments, fetchTickets } from "./api";

function reply(body: BodyInit | null, init: ResponseInit): void {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(body, init)));
}

afterEach(() => vi.unstubAllGlobals());

describe("the desk API client", () => {
  it("returns the backend's JSON", async () => {
    reply(JSON.stringify([{ code: "BANK", name: "Banking Fraud Desk" }]), { status: 200 });
    expect(await fetchDepartments()).toEqual([{ code: "BANK", name: "Banking Fraud Desk" }]);
  });

  it("says the backend is unreachable when a 200 answer is a web page, not JSON", async () => {
    reply("<!doctype html><title>Authority Desk</title>", {
      status: 200,
      headers: { "content-type": "text/html" },
    });
    await expect(fetchTickets({})).rejects.toMatchObject({
      status: 502,
      message: expect.stringContaining("could not reach its backend"),
    });
    await expect(fetchTickets({})).rejects.toBeInstanceOf(ApiError);
  });

  it("passes on the backend's own error message", async () => {
    reply(JSON.stringify({ detail: "not an Authority Desk officer" }), { status: 403 });
    await expect(fetchDepartments()).rejects.toMatchObject({
      status: 403,
      message: "not an Authority Desk officer",
    });
  });
});
