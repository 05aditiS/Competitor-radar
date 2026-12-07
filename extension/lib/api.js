export class ApiError extends Error {
  constructor(message, { status = 0, code = "unknown", detail = "" } = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.detail = detail;
  }
}

export function normalizeBackendUrl(value) {
  let url;
  try {
    url = new URL(value);
  } catch {
    throw new ApiError("Enter a valid backend URL.", { code: "invalid_url" });
  }
  const localHost = url.hostname === "localhost" || url.hostname === "127.0.0.1";
  if ((url.protocol !== "https:" && !(localHost && url.protocol === "http:")) ||
      url.username || url.password || url.search || url.hash ||
      (url.pathname !== "/" && url.pathname !== "")) {
    throw new ApiError("Use a local HTTP URL or a remote HTTPS origin without a path.", {
      code: "invalid_url",
    });
  }
  return url.origin;
}

function messageFromDetail(detail) {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((item) => item?.msg).filter(Boolean).join("; ");
  }
  return "";
}

function errorForStatus(status, detail) {
  if (status === 401) {
    return new ApiError("Wrong API key. Check your key in extension settings.", {
      status,
      code: "unauthorized",
      detail,
    });
  }
  if (status === 409) {
    return new ApiError("This page is already monitored.", {
      status,
      code: "duplicate",
      detail,
    });
  }
  if (status === 422) {
    const suffix = detail ? ` ${detail}` : "";
    return new ApiError(`Some details are invalid. Check the name, URL, and CSS selector.${suffix}`, {
      status,
      code: "validation",
      detail,
    });
  }
  return new ApiError(detail || `Backend request failed (${status}).`, {
    status,
    code: "http_error",
    detail,
  });
}

export function createApiClient({
  backendUrl,
  apiKey = "",
  fetchImpl = globalThis.fetch,
} = {}) {
  const baseUrl = normalizeBackendUrl(backendUrl);

  async function request(path, { method = "GET", body } = {}) {
    const headers = { Accept: "application/json" };
    if (apiKey) headers["X-API-Key"] = apiKey;
    const options = { method, headers };
    if (body !== undefined) {
      headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(body);
    }

    let response;
    try {
      response = await fetchImpl(`${baseUrl}/api/v1${path}`, options);
    } catch (error) {
      throw new ApiError("Can't reach the backend. Check that it is running and the URL is correct.", {
        code: "network",
        detail: error instanceof Error ? error.message : "",
      });
    }

    if (!response.ok) {
      let payload = {};
      try {
        payload = await response.json();
      } catch {
        payload = {};
      }
      const detail = messageFromDetail(payload.detail);
      throw errorForStatus(response.status, detail);
    }
    if (response.status === 204) return undefined;
    return response.json();
  }

  return {
    getLlmStatus: () => request("/llm/status"),
    listCompetitors: (url) => {
      const query = url === undefined ? "" : `?${new URLSearchParams({ url })}`;
      return request(`/competitors${query}`);
    },
    findCompetitor: async (url) => {
      const items = await request(`/competitors?${new URLSearchParams({ url })}`);
      return items.find((item) => item.url === url) ?? null;
    },
    addCompetitor: (competitor) =>
      request("/competitors", { method: "POST", body: competitor }),
    scrapeCompetitor: (id) => request(`/competitors/${encodeURIComponent(id)}/scrape`, { method: "POST" }),
    unreadCount: () => request("/changes/unread-count"),
    highImpactUnread: () => {
      const params = new URLSearchParams({
        unread_only: "true",
        min_impact: "7",
        limit: "1",
      });
      return request(`/changes?${params}`);
    },
    recentHighImpactUnread: () => {
      const params = new URLSearchParams({
        unread_only: "true",
        min_impact: "7",
        sort: "newest",
        limit: "3",
      });
      return request(`/changes?${params}`);
    },
    markAllRead: () => request("/changes/read-all", { method: "POST" }),
  };
}
