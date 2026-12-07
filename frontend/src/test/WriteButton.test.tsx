import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { WriteButton } from "../components/WriteButton";
import { api } from "../lib/api";

function renderButton(onClick = vi.fn()) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return { onClick, ...render(
    <QueryClientProvider client={client}>
      <WriteButton onClick={onClick}>Run pipeline</WriteButton>
    </QueryClientProvider>,
  ) };
}

describe("write access controls", () => {
  afterEach(() => {
    cleanup();
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("disables write actions and shows the settings tooltip when a key is required", async () => {
    vi.spyOn(api, "getAuthConfig").mockResolvedValue({
      auth_mode: "writes",
      key_required_for_writes: true,
    });
    const { getByRole, container } = renderButton();

    await waitFor(() => {
      expect(container.querySelector(".write-action")).toHaveAttribute(
        "title",
        "API key required (Settings)",
      );
      expect(getByRole("button", { name: "Run pipeline" })).toBeDisabled();
    });
    expect(getByRole("button", { name: "Run pipeline" })).toHaveAttribute("title", "API key required (Settings)");
  });

  it("allows writes when the saved API key is present", async () => {
    localStorage.setItem("competitor-radar-api-key", "test-key");
    vi.spyOn(api, "getAuthConfig").mockResolvedValue({
      auth_mode: "writes",
      key_required_for_writes: true,
    });
    const { onClick, getByRole } = renderButton();

    await waitFor(() => expect(getByRole("button", { name: "Run pipeline" })).toBeEnabled());
    const button = getByRole("button", { name: "Run pipeline" });
    expect(button).toBeEnabled();
    fireEvent.click(button);
    expect(onClick).toHaveBeenCalledOnce();
  });
});
