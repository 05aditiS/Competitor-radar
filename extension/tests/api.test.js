import test from "node:test";
import assert from "node:assert/strict";
import { ApiError, createApiClient } from "../lib/api.js";

const response = (status, body = {}) => ({
  ok: status >= 200 && status < 300,
  status,
  json: async () => body,
});

test("adds the X-API-Key header to API requests", async () => {
  let captured;
  const api = createApiClient({
    backendUrl: "http://localhost:8000",
    apiKey: "test-secret",
    fetchImpl: async (url, options) => {
      captured = { url, options };
      return response(200, { enabled: false });
    },
  });

  await api.getLlmStatus();

  assert.equal(captured.url, "http://localhost:8000/api/v1/llm/status");
  assert.equal(captured.options.headers["X-API-Key"], "test-secret");
});

test("maps 401, 409, and 422 responses to actionable errors", async (t) => {
  const cases = [
    [401, { detail: "Invalid API key" }, "unauthorized", /Wrong API key/],
    [409, { detail: "URL is already monitored" }, "duplicate", /already monitored/],
    [422, { detail: [{ msg: "URL must be valid" }] }, "validation", /URL must be valid/],
  ];
  for (const [status, payload, code, message] of cases) {
    await t.test(String(status), async () => {
      const api = createApiClient({
        backendUrl: "http://localhost:8000",
        fetchImpl: async () => response(status, payload),
      });
      await assert.rejects(api.getLlmStatus(), (error) => {
        assert.ok(error instanceof ApiError);
        assert.equal(error.status, status);
        assert.equal(error.code, code);
        assert.match(error.message, message);
        return true;
      });
    });
  }
});

test("maps fetch failures to a network error", async () => {
  const api = createApiClient({
    backendUrl: "https://radar.example.com",
    fetchImpl: async () => {
      throw new TypeError("fetch failed");
    },
  });
  await assert.rejects(api.getLlmStatus(), (error) => {
    assert.equal(error.code, "network");
    assert.match(error.message, /Can't reach the backend/);
    return true;
  });
});
