function selectorMatchesExactly(element, selector, doc) {
  try {
    const matches = doc.querySelectorAll(selector);
    return matches.length === 1 && matches[0] === element;
  } catch {
    return false;
  }
}

function attributeValue(value) {
  return String(value)
    .replace(/\\/g, "\\\\")
    .replace(/"/g, '\\"')
    .replace(/\n/g, "\\a ")
    .replace(/\r/g, "\\d ")
    .replace(/\f/g, "\\c ");
}

export function isStableClassName(className) {
  if (!/^[A-Za-z_-][A-Za-z0-9_-]{0,40}$/.test(className)) return false;
  if (/(?:^|[-_])(?:[a-f0-9]{6,}|[A-Z0-9]{8,})$/i.test(className)) return false;
  if (/(?:css|jsx|sc|emotion|module)[-_]?[A-Za-z0-9]{5,}/i.test(className)) return false;
  if (/\d{4,}/.test(className)) return false;
  return true;
}

function stableClasses(element) {
  return Array.from(element.classList ?? [])
    .filter(isStableClassName)
    .sort();
}

function nthOfType(element) {
  const siblings = Array.from(element.parentElement?.children ?? [])
    .filter((child) => child.tagName === element.tagName);
  return siblings.indexOf(element) + 1;
}

function pathSegment(element, doc) {
  const tag = element.tagName.toLowerCase();
  if (element.id) {
    const idSelector = `[id="${attributeValue(element.id)}"]`;
    if (selectorMatchesExactly(element, idSelector, doc)) return idSelector;
  }
  const classes = stableClasses(element);
  if (classes.length) return `${tag}${classes.map((name) => `.${name}`).join("")}`;
  return `${tag}:nth-of-type(${nthOfType(element)})`;
}

export function buildUniqueSelector(element, doc = element?.ownerDocument) {
  if (!element || !doc || element.nodeType !== 1) return "";
  if (element.id) {
    const idSelector = `[id="${attributeValue(element.id)}"]`;
    if (selectorMatchesExactly(element, idSelector, doc)) return idSelector;
  }

  const classes = stableClasses(element);
  for (let count = 1; count <= classes.length; count += 1) {
    const selector = `${element.tagName.toLowerCase()}${classes
      .slice(0, count)
      .map((name) => `.${name}`)
      .join("")}`;
    if (selectorMatchesExactly(element, selector, doc)) return selector;
  }

  const parts = [];
  for (let current = element; current && current.nodeType === 1; current = current.parentElement) {
    parts.unshift(pathSegment(current, doc));
    const selector = parts.join(" > ");
    if (selectorMatchesExactly(element, selector, doc)) return selector;
    if (current === doc.body) break;
  }
  return parts.join(" > ");
}
