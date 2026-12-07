import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ChangeCard, impactClass } from "../components/ChangeCard";
import { api, type ChangeFeedItem } from "../lib/api";

const sampleChange: ChangeFeedItem = {
  id: "change-1",
  competitor_id: "competitor-1",
  competitor_name: "Northstar Analytics",
  detected_at: new Date().toISOString(),
  similarity: 0.91,
  is_meaningful: true,
  signals: ["structured_price"],
  category: "pricing",
  structured_diff: null,
  formatted_diff_lines: ["Pro: $99 → $79 (-20.0%)"],
  is_read: false,
  impact_score: 7,
  summary: "Lowered its Pro plan price.",
  recommended_action: "Review plan positioning.",
  llm_status: "done",
};

function renderCard(change: ChangeFeedItem) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  vi.spyOn(api, "getAuthConfig").mockResolvedValue({
    auth_mode: "all",
    key_required_for_writes: false,
  });
  return render(
    <QueryClientProvider client={client}>
      <ChangeCard change={change} />
    </QueryClientProvider>,
  );
}

describe("ChangeCard", () => {
  afterEach(() => vi.restoreAllMocks());

  it("renders price diffs and applies the high-impact badge colour", () => {
    renderCard(sampleChange);
    expect(screen.getByRole("listitem")).toHaveTextContent("Pro: $99 → $79 (-20.0%)");
    expect(screen.getByText("7/10")).toHaveClass("impact-high");
    expect(screen.getByText("-20.0%")).toHaveClass("price-down");
  });

  it("shows a clear fallback when the change has not been scored", () => {
    renderCard({ ...sampleChange, impact_score: null, summary: null, llm_status: "pending" });
    expect(screen.getByText("Not scored yet")).toBeInTheDocument();
    expect(screen.getByText("Not scored yet · pending")).toBeInTheDocument();
  });

  it("keeps the impact thresholds aligned with the UI scale", () => {
    expect(impactClass(4)).toContain("impact-low");
    expect(impactClass(5)).toContain("impact-mid");
    expect(impactClass(6)).toContain("impact-mid");
    expect(impactClass(7)).toContain("impact-high");
  });
});
