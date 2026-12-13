// End-to-end test for the Linux CI runner's Chrome installation.
import assert from "node:assert/strict";
import { readdir, readFile } from "node:fs/promises";
import { resolve } from "node:path";
import { chromium } from "playwright-core";

const [base, matrix] = process.argv.slice(2);
const browser = await chromium.launch({ channel: "chrome", headless: true });
const errors = [],
  requested = new Set();
try {
  const context = await browser.newContext({ acceptDownloads: true });
  const page = await context.newPage();
  const el = (id) => page.locator("#" + id);
  const click = (id) => el(id).click();
  const expectText = async (id, text) => {
    await el(id).filter({ hasText: text }).waitFor({ state: "visible" });
    assert.equal(await el(id).innerText(), text);
  };
  const noOverflow = async () => {
    assert.ok(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
      "Page overflows viewport",
    );
  };
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  context.on("request", (request) => {
    const url = new URL(request.url());
    if (url.protocol === "blob:") return;
    if (
      request.method() !== "GET" ||
      url.origin !== new URL(base).origin ||
      url.search
    ) {
      errors.push("Unexpected request to " + url.origin);
    }
    requested.add(url.pathname);
  });
  await page.goto(base);
  await expectText("title", "MLX 0.31.2 → 0.32.0");
  await expectText("fails", "8");
  await noOverflow();
  await page.locator('[data-filter="fail"]').click();
  await el("searchBox").fill("cuda.pyi");
  assert.equal(await page.locator(".finding").count(), 1);
  await page.locator(".finding summary").click();
  assert.match(await page.locator(".finding p").innerText(), /type checkers/);
  await click("other");
  await expectText("title", "MLX 0.31.2 → 0.32.1");
  await expectText("decision", "Passed");
  for (const [slug, blockers, warnings] of [
    ["autobahn", 1, 30],
    ["autobahn-next", 0, 30],
    ["hassette", 0, 12],
    ["threewtoolkit", 2, 0],
  ]) {
    await page.goto(base + "#" + slug);
    await expectText("fails", String(blockers));
    await expectText("warns", String(warnings));
    await page.setViewportSize({ width: 360, height: 760 });
    await noOverflow();
  }
  assert.ok(
    ![...requested].some((path) => path.includes("/runtime/")),
    "Examples should not download Python",
  );
  await click("localTab");
  await click("compare");
  await expectText("progress", "Choose wheels for both releases.");
  await click("demo");
  const completed = async () => {
    await page
      .locator('#report:not([hidden]), #progress[data-error="true"]')
      .first()
      .waitFor({ timeout: 60000 });
    assert.equal(await el("progress").innerText(), "", errors.join("\n"));
  };
  await completed();
  await expectText("title", "demo 1.0 → 1.1");
  await expectText("fails", "4");
  await noOverflow();
  await page.locator("#ci summary").click();
  assert.match(
    await el("snippet").innerText(),
    /previous\/demo-1.0-py3-none-any.whl/,
  );
  await noOverflow();
  const download = page.waitForEvent("download");
  await click("save");
  const result = JSON.parse(
    await readFile(await (await download).path(), "utf8"),
  );
  assert.equal(result.gate, "fail");
  assert.ok(
    result.findings.some((item) => item.rule === "entry-point-removed"),
  );
  await click("clear");
  assert.equal(await el("report").isVisible(), false);
  assert.equal(await el("snippet").textContent(), "");
  const choose = async (id, dir) => {
    const root = resolve(matrix, dir);
    await el(id).setInputFiles(
      (await readdir(root)).map((name) => resolve(root, name)),
    );
  };
  await choose("baseline", "previous");
  await choose("candidate", "candidate");
  assert.equal(await el("matrix").isChecked(), true);
  await click("compare");
  await completed();
  await expectText("decision", "Blocked");
  assert.match(await el("rows").innerText(), /wheel-tag-removed/);
  await choose("candidate", "repaired");
  assert.equal(await el("report").isVisible(), false);
  await click("compare");
  await completed();
  await expectText("decision", "Passed");
  await expectText("fails", "0");
  await noOverflow();
  await page.goto(base + "about.html");
  const licenses = await page
    .locator('a[href^="./runtime/"]')
    .evaluateAll((links) => links.map((link) => link.href));
  assert.equal(licenses.length, 6);
  for (const license of licenses)
    assert.ok((await context.request.get(license)).ok(), license);
  assert.deepEqual(errors, []);
  console.log(
    "Passed examples, filters, local worker, report export, matrix repair, viewport, privacy and licenses.",
  );
} finally {
  await browser.close();
}
