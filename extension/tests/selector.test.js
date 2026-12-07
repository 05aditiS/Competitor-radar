import test from "node:test";
import assert from "node:assert/strict";
import { JSDOM } from "jsdom";
import { buildUniqueSelector, isStableClassName } from "../lib/selector.js";

test("prefers a unique id selector", () => {
  const dom = new JSDOM('<main><button id="pricing-cta" class="button">View pricing</button></main>');
  const button = dom.window.document.querySelector("button");
  const selector = buildUniqueSelector(button);
  assert.equal(selector, '[id="pricing-cta"]');
  assert.equal(dom.window.document.querySelectorAll(selector).length, 1);
});

test("ignores hashed classes and uses a stable class when available", () => {
  const dom = new JSDOM(
    '<main><button class="css-a8f012d stable-action">One</button><button class="css-a8f012d">Two</button></main>',
  );
  const button = dom.window.document.querySelector("button");
  const selector = buildUniqueSelector(button);
  assert.equal(isStableClassName("css-a8f012d"), false);
  assert.match(selector, /\.stable-action/);
  assert.equal(dom.window.document.querySelectorAll(selector).length, 1);
});

test("creates a unique nested nth-of-type path without random classes", () => {
  const dom = new JSDOM(
    '<main><section><button class="a91e8f20">First</button><button class="a91e8f20">Second</button></section></main>',
  );
  const buttons = dom.window.document.querySelectorAll("button");
  const selector = buildUniqueSelector(buttons[1]);
  assert.doesNotMatch(selector, /a91e8f20/);
  assert.equal(dom.window.document.querySelectorAll(selector).length, 1);
  assert.equal(dom.window.document.querySelector(selector), buttons[1]);
});
