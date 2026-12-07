import { createApiClient } from "./lib/api.js";
import { formatBadgeText } from "./lib/badge.js";
import { getSettings } from "./lib/storage.js";

const ALARM_NAME = "competitor-radar-unread-refresh";
const ACCENT = "#2867a7";
const HIGH_IMPACT = "#b54747";
const UNAVAILABLE = "#78838b";

async function ensureAlarm() {
  const existing = await chrome.alarms.get(ALARM_NAME);
  if (!existing) chrome.alarms.create(ALARM_NAME, { periodInMinutes: 1 });
}

async function refreshBadge() {
  try {
    const settings = await getSettings();
    const api = createApiClient(settings);
    const unread = await api.unreadCount();
    const text = formatBadgeText(unread.count);
    let hasHighImpact = false;
    if (unread.count > 0) {
      hasHighImpact = (await api.highImpactUnread()).length > 0;
    }
    await chrome.action.setBadgeText({ text });
    await chrome.action.setBadgeBackgroundColor({
      color: hasHighImpact ? HIGH_IMPACT : ACCENT,
    });
  } catch {
    await chrome.action.setBadgeText({ text: "!" });
    await chrome.action.setBadgeBackgroundColor({ color: UNAVAILABLE });
  }
}

chrome.runtime.onInstalled.addListener(() => {
  void ensureAlarm();
  void refreshBadge();
});

chrome.runtime.onStartup.addListener(() => {
  void ensureAlarm();
  void refreshBadge();
});

chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === ALARM_NAME) void refreshBadge();
});

chrome.runtime.onMessage.addListener((message, sender) => {
  if (message.type === "refresh-badge" || message.type === "options-saved") {
    void refreshBadge();
  } else if (message.type === "element-picker-finished") {
    const tabId = sender.tab?.id;
    if (tabId === undefined) return;
    const result = {
      tabId,
      selector: typeof message.selector === "string" ? message.selector : null,
      createdAt: Number(message.createdAt) || Date.now(),
    };
    void chrome.storage.session.set({ lastElementPickerResult: result });
    void chrome.runtime.sendMessage({ type: "element-picker-finished", ...result }).catch(() => {});
  } else if (message.type === "cancel-element-picker" && sender.tab?.id !== undefined) {
    void chrome.tabs.sendMessage(sender.tab.id, message).catch(() => {});
  }
});

void ensureAlarm();
void refreshBadge();
