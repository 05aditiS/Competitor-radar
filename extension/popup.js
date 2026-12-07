import { ApiError, createApiClient } from "./lib/api.js";
import { extractCompetitorName } from "./lib/naming.js";
import { getSettings } from "./lib/storage.js";

const setupMessage = document.querySelector("#setup-message");
const setupCopy = document.querySelector("#setup-copy");
const popupContent = document.querySelector("#popup-content");
const form = document.querySelector("#competitor-form");
const nameInput = document.querySelector("#competitor-name");
const urlInput = document.querySelector("#competitor-url");
const selectorInput = document.querySelector("#css-selector");
const scrapeNowInput = document.querySelector("#scrape-now");
const addButton = document.querySelector("#add-competitor");
const pickButton = document.querySelector("#pick-element");
const popupStatus = document.querySelector("#popup-status");
const alreadyMonitored = document.querySelector("#already-monitored");
const recentChanges = document.querySelector("#recent-changes");
const unreadCount = document.querySelector("#unread-count");
const dashboardLink = document.querySelector("#dashboard-link");
const openDashboard = document.querySelector("#open-dashboard");
const optionsLink = document.querySelector("#options-link");

let activeTabId = null;
let configuredSettings = null;
let api = null;
let pickerStarted = false;

function setStatus(message, kind = "") {
  popupStatus.textContent = message;
  popupStatus.dataset.kind = kind;
}

function showSetup(message) {
  setupCopy.textContent = message;
  setupMessage.hidden = false;
  popupContent.hidden = true;
}

function competitorDashboardUrl(id) {
  const base = configuredSettings?.dashboardUrl || "http://localhost:5173";
  return new URL(`/competitors/${encodeURIComponent(id)}`, base).href;
}

function setAlreadyMonitored(competitor) {
  alreadyMonitored.replaceChildren();
  const label = document.createElement("span");
  label.textContent = "Already monitored";
  const link = document.createElement("a");
  link.href = competitorDashboardUrl(competitor.id);
  link.target = "_blank";
  link.rel = "noreferrer";
  link.textContent = `View ${competitor.name} in dashboard`;
  alreadyMonitored.append(label, document.createElement("br"), link);
  alreadyMonitored.hidden = false;
  addButton.disabled = true;
}

async function inspectActiveTab() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab?.id || !tab.url) throw new Error("Open a regular website tab to add a competitor.");
  const parsedUrl = new URL(tab.url);
  if (parsedUrl.protocol !== "http:" && parsedUrl.protocol !== "https:") {
    throw new Error("This page cannot be monitored. Open an HTTP or HTTPS website.");
  }
  activeTabId = tab.id;
  const [injected] = await chrome.scripting.executeScript({
    target: { tabId: tab.id },
    func: readPageMetadata,
  });
  const metadata = injected?.result ?? {};
  return {
    url: parsedUrl.href,
    name: extractCompetitorName({
      ogSiteName: metadata.ogSiteName,
      title: tab.title || metadata.title,
      hostname: parsedUrl.hostname,
    }),
  };
}

function readPageMetadata() {
  return {
    ogSiteName: document.querySelector('meta[property="og:site_name"]')?.content ?? "",
    title: document.title,
  };
}

function renderRecentChanges(changes) {
  recentChanges.replaceChildren();
  if (!changes.length) {
    const empty = document.createElement("p");
    empty.className = "empty-recent";
    empty.textContent = "No high-impact unread changes.";
    recentChanges.append(empty);
    return;
  }

  for (const change of changes.slice(0, 3)) {
    const card = document.createElement("a");
    card.className = "recent-item";
    card.href = competitorDashboardUrl(change.competitor_id);
    card.target = "_blank";
    card.rel = "noreferrer";

    const competitor = document.createElement("span");
    competitor.className = "recent-competitor";
    competitor.textContent = change.competitor_name;

    const impact = document.createElement("span");
    impact.className = "impact impact-high";
    impact.textContent = `${change.impact_score}/10`;

    const summary = document.createElement("span");
    summary.className = "recent-summary";
    summary.textContent = change.summary || "Not scored yet";
    card.append(competitor, impact, summary);
    recentChanges.append(card);
  }
}

async function refreshRecentChanges() {
  try {
    const [count, changes] = await Promise.all([
      api.unreadCount(),
      api.recentHighImpactUnread(),
    ]);
    unreadCount.textContent = String(count.count);
    renderRecentChanges(changes);
  } catch (error) {
    if (error.code === "network") {
      showSetup("Backend isn't reachable. Start it or update the backend URL in settings.");
    } else if (error.code === "unauthorized") {
      showSetup("Wrong API key. Update it in extension settings.");
    } else {
      setStatus(error.message, "error");
    }
  }
}

async function checkExisting() {
  const competitor = await api.findCompetitor(urlInput.value);
  if (competitor) setAlreadyMonitored(competitor);
}

function dashboardRoot(settings) {
  return new URL("/", settings.dashboardUrl).href;
}

async function consumePickerResult() {
  const stored = await chrome.storage.session.get("lastElementPickerResult");
  const result = stored.lastElementPickerResult;
  if (!result || result.tabId !== activeTabId || Date.now() - result.createdAt > 5 * 60 * 1000) return;
  await chrome.storage.session.remove("lastElementPickerResult");
  if (result.selector) {
    selectorInput.value = result.selector;
    setStatus("Element selector added.", "success");
  } else {
    setStatus("Element picker cancelled.");
  }
}

async function initialize() {
  document.querySelector("#open-options").addEventListener("click", () => {
    void chrome.runtime.openOptionsPage();
  });
  optionsLink.addEventListener("click", (event) => {
    event.preventDefault();
    void chrome.runtime.openOptionsPage();
  });

  try {
    configuredSettings = await getSettings();
    if (!configuredSettings.backendUrl) {
      showSetup("Set your backend URL in extension settings to get started.");
      return;
    }
    api = createApiClient(configuredSettings);
    dashboardLink.href = dashboardRoot(configuredSettings);
    openDashboard.href = dashboardRoot(configuredSettings);
    const tabInfo = await inspectActiveTab();
    nameInput.value = tabInfo.name;
    urlInput.value = tabInfo.url;
    popupContent.hidden = false;
    setupMessage.hidden = true;

    const [unread, existing] = await Promise.all([
      api.unreadCount(),
      api.findCompetitor(urlInput.value),
    ]);
    if (existing) setAlreadyMonitored(existing);
    await consumePickerResult();
    unreadCount.textContent = String(unread.count);
    renderRecentChanges(await api.recentHighImpactUnread());
  } catch (error) {
    if (error.code === "unauthorized") {
      showSetup("Wrong API key. Update it in extension settings.");
    } else if (error.code === "network") {
      showSetup("Backend isn't reachable. Start it or update the backend URL in settings.");
    } else {
      showSetup(error instanceof Error ? error.message : "Could not connect to Competitor Radar.");
    }
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!api || addButton.disabled) return;
  setStatus("");
  addButton.disabled = true;
  try {
    const competitor = await api.addCompetitor({
      name: nameInput.value.trim(),
      url: urlInput.value.trim(),
      css_selector: selectorInput.value.trim() || null,
    });
    if (scrapeNowInput.checked) {
      try {
        await api.scrapeCompetitor(competitor.id);
        setStatus("Competitor added and scraped.", "success");
      } catch (error) {
        setStatus(`Competitor added, but the first scrape failed: ${error.message}`, "error");
      }
    } else {
      setStatus("Competitor added.", "success");
    }
    await chrome.runtime.sendMessage({ type: "refresh-badge" });
    await refreshRecentChanges();
    await checkExisting();
  } catch (error) {
    if (error instanceof ApiError && error.code === "duplicate") {
      try {
        const existing = await api.findCompetitor(urlInput.value.trim());
        if (existing) {
          setAlreadyMonitored(existing);
          setStatus("This page is already monitored.", "error");
        } else {
          setStatus(error.message, "error");
          addButton.disabled = false;
        }
      } catch (lookupError) {
        setStatus(lookupError.message, "error");
        addButton.disabled = false;
      }
    } else {
      setStatus(error.message || "Could not add this competitor.", "error");
      addButton.disabled = false;
    }
  }
});

pickButton.addEventListener("click", async () => {
  if (!activeTabId || pickerStarted) return;
  try {
    pickerStarted = true;
    pickButton.disabled = true;
    setStatus("Click a page element to capture its selector. Press Esc to cancel.");
    await chrome.scripting.executeScript({
      target: { tabId: activeTabId },
      files: ["picker.js"],
    });
  } catch {
    pickerStarted = false;
    pickButton.disabled = false;
    setStatus("Could not start the element picker on this page.", "error");
  }
});

document.querySelector("#mark-all-read").addEventListener("click", async () => {
  if (!api) return;
  try {
    await api.markAllRead();
    await chrome.runtime.sendMessage({ type: "refresh-badge" });
    await refreshRecentChanges();
    setStatus("All changes marked as read.", "success");
  } catch (error) {
    setStatus(error.message, "error");
  }
});

chrome.runtime.onMessage.addListener((message) => {
  if (message.type !== "element-picker-finished" || message.tabId !== activeTabId) return;
  pickerStarted = false;
  pickButton.disabled = false;
  if (message.selector) {
    selectorInput.value = message.selector;
    setStatus("Element selector added.", "success");
  } else {
    setStatus("Element picker cancelled.");
  }
});

void initialize();
