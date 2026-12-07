(() => {
  if (window.__competitorRadarPickerCleanup) window.__competitorRadarPickerCleanup();

  let hovered = null;
  let timer = null;
  const originalStyles = new Map();
  const messageListener = (message) => {
    if (message.type === "cancel-element-picker") finish(null);
  };

  function restore(element) {
    if (!element || !originalStyles.has(element)) return;
    const original = originalStyles.get(element);
    element.style.outline = original.outline;
    element.style.outlineOffset = original.outlineOffset;
    originalStyles.delete(element);
  }

  function cleanup() {
    if (timer !== null) window.clearTimeout(timer);
    restore(hovered);
    hovered = null;
    document.removeEventListener("pointerover", onPointerOver, true);
    document.removeEventListener("click", onClick, true);
    document.removeEventListener("keydown", onKeyDown, true);
    chrome.runtime.onMessage.removeListener(messageListener);
    delete window.__competitorRadarPickerCleanup;
  }

  async function finish(selector) {
    cleanup();
    chrome.runtime.sendMessage({
      type: "element-picker-finished",
      selector,
      createdAt: Date.now(),
    }).catch(() => {});
  }

  function onPointerOver(event) {
    const next = event.target instanceof Element ? event.target : event.target?.parentElement;
    if (!next || next === document.documentElement || next === document.body || next === hovered) return;
    restore(hovered);
    hovered = next;
    originalStyles.set(next, {
      outline: next.style.outline,
      outlineOffset: next.style.outlineOffset,
    });
    next.style.outline = "2px solid #2867a7";
    next.style.outlineOffset = "2px";
  }

  async function onClick(event) {
    event.preventDefault();
    event.stopPropagation();
    const element = event.target instanceof Element ? event.target : event.target?.parentElement;
    if (!element) return finish(null);
    try {
      const { buildUniqueSelector } = await import(chrome.runtime.getURL("lib/selector.js"));
      await finish(buildUniqueSelector(element));
    } catch {
      await finish(null);
    }
  }

  function onKeyDown(event) {
    if (event.key === "Escape") {
      event.preventDefault();
      void finish(null);
    }
  }

  window.__competitorRadarPickerCleanup = cleanup;
  document.addEventListener("pointerover", onPointerOver, true);
  document.addEventListener("click", onClick, true);
  document.addEventListener("keydown", onKeyDown, true);
  chrome.runtime.onMessage.addListener(messageListener);
  timer = window.setTimeout(() => void finish(null), 30_000);
})();
