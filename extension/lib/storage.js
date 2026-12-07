export const DEFAULT_SETTINGS = Object.freeze({
  backendUrl: "http://localhost:8000",
  apiKey: "",
  dashboardUrl: "http://localhost:5173",
});

export async function getSettings(storage = chrome.storage.sync) {
  const saved = await storage.get(DEFAULT_SETTINGS);
  return { ...DEFAULT_SETTINGS, ...saved };
}

export async function saveSettings(settings, storage = chrome.storage.sync) {
  await storage.set({
    backendUrl: settings.backendUrl,
    apiKey: settings.apiKey,
    dashboardUrl: settings.dashboardUrl,
  });
}

export function isLocalBackend(value) {
  try {
    const url = new URL(value);
    return url.protocol === "http:" &&
      (url.hostname === "localhost" || url.hostname === "127.0.0.1");
  } catch {
    return false;
  }
}

export function permissionPattern(value) {
  const origin = new URL(value).origin;
  return `${origin}/*`;
}
