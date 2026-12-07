import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../lib/api";

describe("API client", () => {
  afterEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it("adds the saved X-API-Key header", async () => {
    localStorage.setItem("competitor-radar-api-key", "test-key");
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({
        company_name: "Example",
        product: "Service",
        customers: "Teams",
        price_point: "$20",
        differentiators: "Fast",
        updated_at: null,
      }), { status: 200, headers: { "Content-Type": "application/json" } }),
    );
    vi.stubGlobal("fetch", fetchMock);
    await api.getProfile();
    const requestInit = fetchMock.mock.calls[0][1] as RequestInit;
    expect(new Headers(requestInit.headers).get("X-API-Key")).toBe("test-key");
  });
});
