import test from "node:test";
import assert from "node:assert/strict";
import { access, readFile } from "node:fs/promises";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { JSDOM } from "jsdom";

const extensionRoot = dirname(dirname(fileURLToPath(import.meta.url)));

test("manifest permissions and every referenced extension file are present", async () => {
  const manifest = JSON.parse(await readFile(join(extensionRoot, "manifest.json"), "utf8"));
  assert.equal(manifest.manifest_version, 3);
  assert.equal(manifest.name, "Competitor Radar");
  assert.equal(manifest.background.type, "module");
  const references = [
    manifest.action.default_popup,
    manifest.options_page,
    manifest.background.service_worker,
    ...Object.values(manifest.icons),
    ...Object.values(manifest.action.default_icon),
    ...manifest.web_accessible_resources.flatMap((entry) => entry.resources),
  ];
  assert.deepEqual(manifest.permissions, ["activeTab", "scripting", "storage", "alarms"]);
  assert.deepEqual(manifest.host_permissions, ["http://localhost/*", "http://127.0.0.1/*"]);
  assert.ok(manifest.optional_host_permissions.includes("https://*/*"));

  for (const reference of references) {
    await access(join(extensionRoot, reference));
  }
  for (const [size, iconPath] of Object.entries(manifest.icons)) {
    const png = await readFile(join(extensionRoot, iconPath));
    assert.deepEqual(png.subarray(0, 8), Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]));
    assert.equal(png.readUInt32BE(16), Number(size));
    assert.equal(png.readUInt32BE(20), Number(size));
  }

  for (const htmlFile of [manifest.action.default_popup, manifest.options_page]) {
    const html = await readFile(join(extensionRoot, htmlFile), "utf8");
    const document = new JSDOM(html).window.document;
    const localRefs = [
      ...Array.from(document.querySelectorAll("script[src]"), (node) => node.getAttribute("src")),
      ...Array.from(document.querySelectorAll('link[rel="stylesheet"]'), (node) => node.getAttribute("href")),
    ];
    for (const reference of localRefs) {
      await access(join(extensionRoot, reference));
    }
  }
  assert.match(await readFile(join(extensionRoot, "popup.js"), "utf8"), /files: \["picker\.js"\]/);
});
