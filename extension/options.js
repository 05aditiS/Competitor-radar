import { createApiClient, normalizeBackendUrl } from "./lib/api.js";
import {
  DEFAULT_SETTINGS,
  getSettings,
  isLocalBackend,
  permissionPattern,
  saveSettings,
} from "./lib/storage.js";

const form = document.querySelector("#settings-form");
const backendInput = document.querySelector("#backend-url");
const keyInput = document.querySelector("#api-key");
const dashboardInput = document.querySelector("#dashboard-url");
const statusMessage = document.querySelector("#connection-status");
const submitButton = form.querySelector('button[type="submit"]');

function showStatus(message, kind = "") {
  statusMessage.textContent = message;
  statusMessage.dataset.kind = kind;
}

async function loadSettings() {
  const settings = await getSettings();
  backendInput.value = settings.backendUrl || DEFAULT_SETTINGS.backendUrl;
  keyInput.value = settings.apiKey || "";
  dashboardInput.value = settings.dashboardUrl || DEFAULT_SETTINGS.dashboardUrl;
}

function requestBackendPermission(backendUrl) {
  const origin = normalizeBackendUrl(backendUrl);
  if (isLocalBackend(origin)) return Promise.resolve(true);
  const pattern = permissionPattern(origin);
  return chrome.permissions.request({ origins: [pattern] });
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  submitButton.disabled = true;
  showStatus("Checking connection…");
  try {
    const settings = {
      backendUrl: normalizeBackendUrl(backendInput.value.trim()),
      apiKey: keyInput.value.trim(),
      dashboardUrl: new URL(dashboardInput.value.trim()).origin,
    };
    const allowed = await requestBackendPermission(settings.backendUrl);
    if (!allowed) {
      showStatus("Backend permission was not granted. Allow it and try again.", "error");
      return;
    }

    await saveSettings(settings);
    const api = createApiClient(settings);
    try {
      await api.getLlmStatus();
      showStatus("Connected. Your settings are saved.", "success");
    } catch (error) {
      if (error.code === "unauthorized") {
        showStatus("Wrong API key (401). Check the key and try again. Settings are saved.", "error");
      } else if (error.code === "network") {
        showStatus("Can't reach backend. Start it and verify the backend URL.", "error");
      } else {
        showStatus(`Connection failed: ${error.message}`, "error");
      }
    }
    await chrome.runtime.sendMessage({ type: "options-saved" });
  } catch (error) {
    showStatus(error instanceof Error ? error.message : "Could not save settings.", "error");
  } finally {
    submitButton.disabled = false;
  }
});

void loadSettings().catch((error) => {
  showStatus(error instanceof Error ? error.message : "Could not load settings.", "error");
});
