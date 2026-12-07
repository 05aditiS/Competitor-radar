import test from "node:test";
import assert from "node:assert/strict";
import { cleanPageTitle, extractCompetitorName } from "../lib/naming.js";

test("uses og:site_name before the document title", () => {
  assert.equal(
    extractCompetitorName({
      ogSiteName: "  Example Labs ",
      title: "Pricing | Example",
      hostname: "example.com",
    }),
    "Example Labs",
  );
});

test("cleans common title suffixes before falling back to hostname", () => {
  assert.equal(cleanPageTitle("Example pricing | Example Inc."), "Example pricing");
  assert.equal(cleanPageTitle("Example careers - Example Inc."), "Example careers");
  assert.equal(
    extractCompetitorName({ title: "Example pricing | Example Inc.", hostname: "example.com" }),
    "Example pricing",
  );
  assert.equal(extractCompetitorName({ hostname: "www.example.com" }), "example.com");
});
