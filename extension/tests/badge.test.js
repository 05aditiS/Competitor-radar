import test from "node:test";
import assert from "node:assert/strict";
import { formatBadgeText } from "../lib/badge.js";

test("formats empty, ordinary, and capped toolbar badge counts", () => {
  assert.equal(formatBadgeText(0), "");
  assert.equal(formatBadgeText(-1), "");
  assert.equal(formatBadgeText(Number.NaN), "");
  assert.equal(formatBadgeText(7), "7");
  assert.equal(formatBadgeText(99), "99");
  assert.equal(formatBadgeText(100), "99+");
});
