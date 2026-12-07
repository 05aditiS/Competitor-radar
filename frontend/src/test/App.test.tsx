import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { App } from "../App";
import { api, type BusinessProfile } from "../lib/api";

const completeProfile: BusinessProfile = {
  company_name: "Northstar Ledger",
  product: "Accounting software",
  customers: "Small businesses",
  price_point: "$40 per month",
  differentiators: "Automated bookkeeping",
};

function renderApp() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  vi.spyOn(api, "getAuthConfig").mockResolvedValue({
    auth_mode: "all",
    key_required_for_writes: false,
  });
  return render(
    <QueryClientProvider client={client}>
      <App />
    </QueryClientProvider>,
  );
}

describe("application navigation", () => {
  afterEach(() => vi.restoreAllMocks());

  it("redirects to onboarding when the business profile is empty", async () => {
    window.history.replaceState({}, "", "/");
    vi.spyOn(api, "getProfile").mockResolvedValue({
      company_name: "",
      product: "",
      customers: "",
      price_point: "",
      differentiators: "",
    });
    renderApp();
    expect(await screen.findByRole("heading", { name: "Tell Radar what you’re building" })).toBeInTheDocument();
  });

  it("writes feed filters to the URL query string", async () => {
    window.history.replaceState({}, "", "/feed");
    vi.spyOn(api, "getProfile").mockResolvedValue(completeProfile);
    vi.spyOn(api, "listCompetitors").mockResolvedValue([]);
    vi.spyOn(api, "listChanges").mockResolvedValue([]);
    renderApp();
    const category = await screen.findByLabelText("Filter by category");
    fireEvent.change(category, { target: { value: "pricing" } });
    await waitFor(() => expect(window.location.search).toContain("category=pricing"));
  });
});
