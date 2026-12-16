// End-to-end test for the Linux CI runner's Chrome installation.
import assert from "node:assert/strict";
import { readdir, readFile } from "node:fs/promises";
import { resolve } from "node:path";
import { chromium } from "playwright-core";
import { entry, documentFor } from "./trial-test.mjs";

const [base, matrix, output] = process.argv.slice(2);
const browser = await chromium.launch({ channel: "chrome", headless: true });
const errors = [],
  requested = new Set();
try {
  const context = await browser.newContext({
    acceptDownloads: true,
    viewport: { width: 1280, height: 720 },
  });
  const page = await context.newPage();
  const publicFiles = new Map();
  const pypiRequests = [];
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
  const idle = async () => {
    assert.equal(await el("cancel").isVisible(), false);
    assert.equal(await el("elapsed").textContent(), "");
  };
  // Hold exactly one runtime file so even fast runners exercise cancellation.
  // Retry the same inputs after releasing it. No external services are used.
  const cancelStartup = async (button, archive, retry, message) => {
    const gate = Promise.withResolvers();
    await context.route(
      "**/runtime/" + archive + ".zip",
      async (route) => {
        await gate.promise;
        await route.continue().catch(() => {}); // The worker was terminated.
      },
      { times: 1 },
    );
    try {
      await click(button);
      await expectText("progress", "Starting Python in your browser…");
      await el("elapsed")
        .filter({ hasText: /[1-9]\d*s elapsed/ })
        .waitFor();
      assert.equal(await el(retry).isDisabled(), true);
      await noOverflow();
      await click("cancel");
      await expectText("progress", message);
      await idle();
      assert.equal(await el(retry).isEnabled(), true);
      assert.equal(await page.locator(":focus").getAttribute("id"), retry);
    } finally {
      gate.resolve();
    }
  };
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  context.on("request", (request) => {
    const url = new URL(request.url());
    if (url.protocol === "blob:") return;
    if (request.method() === "GET" && publicFiles.has(url.href)) {
      pypiRequests.push(url.href);
      return;
    }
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
  // Build a current, public-only preview before any comparison files are selected.
  if (output) {
    await page.screenshot({
      path: resolve(output, "preview.png"),
      clip: { x: 0, y: 0, width: 1280, height: 640 },
    });
  }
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
    ["autobahn-abi", 2, 0],
    ["hassette", 0, 12],
    ["threewtoolkit", 2, 0],
  ]) {
    await page.goto(base + "#" + slug);
    await expectText("fails", String(blockers));
    await expectText("warns", String(warnings));
    if (slug === "autobahn-abi") {
      await expectText(
        "coverageTitle",
        "Wheel coverage · 5 → 5 wheels · 4 matched pairs · 2 tags removed · 2 added",
      );
      await click("coverageTitle");
      assert.match(
        await el("tagsChanged").innerText(),
        /cp314-cp314t-manylinux_2_24_aarch64/,
      );
      assert.match(
        await el("tagsChanged").innerText(),
        /cp314-cp314-manylinux_2_28_aarch64/,
      );
    }
    await page.setViewportSize({ width: 360, height: 760 });
    await noOverflow();
  }
  assert.ok(
    ![...requested].some((path) => path.includes("/runtime/")),
    "Examples should not download Python",
  );
  await click("localTab");
  await el("localPanel").waitFor({ state: "visible" });
  assert.equal(await page.evaluate(() => window.scrollY), 0);
  await click("compare");
  await expectText("progress", "Choose wheels for both releases.");
  await idle();
  await cancelStartup(
    "demo",
    "wheelwitness",
    "compare",
    "Cancelled. Your file selections and checks are unchanged.",
  );
  await expectText("oldName", "demo-1.0-py3-none-any.whl");
  await expectText("newName", "demo-1.1-py3-none-any.whl");
  await click("compare");
  const completed = async () => {
    await page
      .locator('#report:not([hidden]), #progress[data-error="true"]')
      .first()
      .waitFor({ timeout: 60000 });
    assert.equal(await el("progress").innerText(), "", errors.join("\n"));
    await idle();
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
  await el("useConfig").check();
  assert.equal(
    await el("toml").textContent(),
    '[tool.wheelwitness]\npython-targets = ["3.10", "3.11"]\n',
  );
  assert.match(await el("snippet").innerText(), /config: "pyproject.toml"/);
  assert.doesNotMatch(await el("snippet").innerText(), /python-targets/);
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
  assert.equal(await el("toml").textContent(), "");
  assert.equal(await el("useConfig").isChecked(), false);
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
  await expectText(
    "coverageTitle",
    "Wheel coverage · 2 → 1 wheel · 1 matched pair · 1 tag removed · 0 added",
  );
  assert.match(await el("rows").innerText(), /wheel-tag-removed/);
  await choose("candidate", "repaired");
  assert.equal(await el("report").isVisible(), false);
  await click("compare");
  await completed();
  await expectText("decision", "Passed");
  await expectText("fails", "0");
  await noOverflow();
  await page.locator('a[href="./py-typed.html"]').click();
  await page
    .getByRole("heading", {
      name: "Did py.typed make it into your Python wheel?",
    })
    .waitFor();
  await noOverflow();
  if (output) {
    await page.setViewportSize({ width: 1280, height: 720 });
    await page.screenshot({
      path: resolve(output, "py-typed.png"),
      clip: { x: 0, y: 0, width: 1280, height: 640 },
    });
    await page.setViewportSize({ width: 360, height: 760 });
  }
  await page.getByRole("link", { name: "Try the real wheels" }).click();
  await el("path").waitFor({ state: "visible" });
  assert.equal(await el("project").inputValue(), "packaging");
  assert.equal(await el("path").inputValue(), "packaging/py.typed");
  assert.deepEqual(pypiRequests, []);
  await noOverflow();
  await page.goto(base + "wheel-tags.html");
  await noOverflow();
  if (output) {
    await page.setViewportSize({ width: 1280, height: 720 });
    await page.screenshot({
      path: resolve(output, "wheel-tags.png"),
      clip: { x: 0, y: 0, width: 1280, height: 640 },
    });
    await page.setViewportSize({ width: 360, height: 760 });
  }
  await page.locator('a[href="./#autobahn-abi"]').click();
  await expectText("title", "Autobahn 26.6.2 → 26.7.1");
  await expectText("fails", "2");
  await page.goto(base + "about.html");
  const licenses = await page
    .locator('a[href^="./runtime/"]')
    .evaluateAll((links) => links.map((link) => link.href));
  assert.equal(licenses.length, 6);
  for (const license of licenses)
    assert.ok((await context.request.get(license)).ok(), license);

  // Intercept all PyPI traffic with synthetic input on its own page. A shared
  // link only fills in the form. Only an explicit second click fetches wheels.
  const index = "https://pypi.org/pypi/demo/";
  for (const version of ["1.0", "1.1"]) {
    const name = "demo-" + version + "-py3-none-any.whl";
    const bytes = await (
      await context.request.get(base + "sample/" + name)
    ).body();
    const file = entry(name, bytes);
    publicFiles.set(
      index + version + "/json",
      JSON.stringify(documentFor(version, [file])),
    );
    publicFiles.set(file.url, bytes);
  }
  await context.route(/^https:\/\//, async (route) => {
    const body = publicFiles.get(route.request().url());
    if (!body) return route.abort();
    await route.fulfill({
      status: 200,
      body,
      headers: { "Access-Control-Allow-Origin": "*" },
      contentType:
        typeof body === "string"
          ? "application/json"
          : "application/octet-stream",
    });
  });
  await page.goto(base + "pypi.html");
  await noOverflow();
  if (output) {
    await page.setViewportSize({ width: 1280, height: 720 });
    await page.screenshot({
      path: resolve(output, "pypi.png"),
      clip: { x: 0, y: 0, width: 1280, height: 640 },
    });
    await page.setViewportSize({ width: 360, height: 760 });
  }
  await page.locator('[data-pick="mlx"]').click();
  assert.equal(await el("tag").inputValue(), "cp312-cp312-macosx_15_0_arm64");
  await noOverflow();
  await page.locator('[data-pick="template"]').click();
  assert.equal(await el("tag").inputValue(), "");
  assert.match(await el("path").inputValue(), /report_template\.html$/);
  await noOverflow();
  const comparison = base + "pypi.html#project=demo&before=1.0&after=1.1";
  await page.goto(comparison + "&path=" + "z".repeat(241));
  await expectText(
    "progress",
    "A trial link field is too long. Enter the public inputs again.",
  );
  assert.equal(await el("project").inputValue(), "");
  const shared =
    comparison +
    "&path=demo%2Fmissing.txt&path=demo%2Fsecond+file.txt&requireTag=cp312-cp312-win_amd64&requireTag=py3-none-any&python=3.11.0+3.12.1";
  const paths = "demo/missing.txt\ndemo/second file.txt";
  const tags = "cp312-cp312-win_amd64\npy3-none-any";
  const targets = "3.11.0 3.12.1";
  await page.goto(shared);
  await el("path").waitFor({ state: "visible" });
  assert.equal(await el("path").inputValue(), paths);
  assert.equal(await el("python").isVisible(), true);
  assert.equal(await el("python").inputValue(), targets);
  assert.equal(await el("requireTag").inputValue(), tags);
  assert.equal(await el("project").inputValue(), "demo");
  assert.deepEqual(pypiRequests, []);
  assert.ok(
    ![...requested].some((path) => path.endsWith("/runtime/trial.zip")),
  );
  await cancelStartup(
    "preview",
    "trial",
    "preview",
    "Cancelled. No comparison was saved.",
  );
  assert.deepEqual(pypiRequests, []);
  assert.equal(await el("path").inputValue(), paths);
  assert.equal(await el("requireTag").inputValue(), tags);
  await click("preview");
  await el("overview").waitFor({ timeout: 60000 });
  await idle();
  await expectText("count", "1 → 1");
  await expectText("shared", "1");
  assert.deepEqual([...pypiRequests].sort(), [
    index + "1.0/json",
    index + "1.1/json",
  ]);
  await noOverflow();
  const manifestEvent = page.waitForEvent("download");
  await click("manifest");
  const manifest = JSON.parse(
    await readFile(await (await manifestEvent).path(), "utf8"),
  );
  assert.equal(manifest.project, "demo");
  assert.ok(!JSON.stringify(manifest).includes("missing.txt"));
  assert.match(await el("scope").innerText(), /demo\/missing\.txt/);
  assert.match(await el("scope").innerText(), /demo\/second file\.txt/);
  assert.match(await el("scope").innerText(), /3\.11\.0, 3\.12\.1/);
  assert.match(await el("scope").innerText(), /py3-none-any/);
  assert.equal(
    manifest.previous.files[0].filename,
    "demo-1.0-py3-none-any.whl",
  );
  await click("inspect");
  await completed();
  assert.match(await el("verdict").innerText(), /Blocked/);
  assert.match(await el("findings").innerText(), /entry-point-removed/);
  assert.match(await el("findings").innerText(), /required-path-missing/);
  assert.match(await el("findings").innerText(), /demo\/second file\.txt/);
  assert.match(await el("findings").innerText(), /required-tag-missing/);
  assert.match(await el("findings").innerText(), /python-spec-changed/);
  assert.doesNotMatch(
    await el("findings").innerText(),
    /python-target-dropped/,
  );
  await page.locator("#repeatTrial summary").click();
  const fields = {
    project: "demo",
    previous: "1.0",
    candidate: "1.1",
    required_path: paths,
    required_tag: tags,
    python_targets: targets,
  };
  assert.deepEqual(JSON.parse(await el("trialFields").textContent()), fields);
  const savedEvent = page.waitForEvent("download");
  await click("saveTrial");
  const saved = await savedEvent;
  assert.equal(saved.suggestedFilename(), "wheelwitness-trial.json");
  assert.deepEqual(
    JSON.parse(await readFile(await saved.path(), "utf8")),
    fields,
  );
  assert.equal(pypiRequests.length, 4);
  await noOverflow();
  await page.locator("#ci summary").click();
  const action = await el("snippet").innerText();
  assert.match(action, /pypi-baseline: "demo==1\.1"/);
  assert.match(action, /demo\/missing\.txt/);
  assert.match(action, /demo\/second file\.txt/);
  assert.match(action, /python-targets: "3\.11\.0 3\.12\.1"/);
  assert.match(action, /py3-none-any/);
  assert.match(action, /cp312-cp312-win_amd64/);
  await noOverflow();
  await context.grantPermissions(["clipboard-read", "clipboard-write"], {
    origin: new URL(base).origin,
  });
  await click("share");
  await expectText(
    "shareStatus",
    "Copied a link to these inputs. Opening it does not contact PyPI.",
  );
  assert.equal(
    await page.evaluate(() => navigator.clipboard.readText()),
    shared,
  );
  await click("copyStep");
  await expectText("copied", "Action step copied.");
  assert.equal(
    (await page.evaluate(() => navigator.clipboard.readText())).trim(),
    action.trim(),
  );
  await el("useConfig").check();
  const toml = await el("toml").textContent();
  assert.equal(
    toml,
    '[tool.wheelwitness]\nrequired-paths = ["demo/missing.txt", "demo/second file.txt"]\nrequired-tags = ["cp312-cp312-win_amd64", "py3-none-any"]\npython-targets = ["3.11.0", "3.12.1"]\n',
  );
  assert.equal(await el("copied").textContent(), "");
  const fromFile = await el("snippet").innerText();
  assert.match(fromFile, /config: "pyproject.toml"/);
  assert.match(fromFile, /pypi-baseline: "demo==1\.1"/);
  assert.doesNotMatch(fromFile, /required-paths|required-tags/);
  await click("copyPolicy");
  await expectText("policyCopied", "Policy copied.");
  assert.equal(await page.evaluate(() => navigator.clipboard.readText()), toml);
  await noOverflow();
  await el("useConfig").uncheck();
  assert.equal(await el("snippet").innerText(), action);
  assert.equal(await el("policyCopied").textContent(), "");
  await el("useConfig").check();
  assert.equal(pypiRequests.length, 4);
  await noOverflow();
  await el("after").fill("1.0");
  assert.equal(await el("trialFields").textContent(), "");
  assert.equal(await el("repeatTrial").getAttribute("open"), null);
  assert.equal(await el("snippet").textContent(), "");
  assert.equal(await el("toml").textContent(), "");
  assert.equal(await el("useConfig").isChecked(), false);
  assert.equal(await el("overview").isVisible(), false);
  assert.equal(await el("report").isVisible(), false);
  await click("preview");
  await expectText("progress", "Choose two different versions");
  await idle();
  await page.locator('[data-pick="packaging"]').click();
  assert.equal(await el("path").inputValue(), "");
  assert.equal(await el("requireTag").inputValue(), "");
  assert.equal(await el("python").inputValue(), "");
  assert.equal(await el("python").isVisible(), false);
  assert.equal(pypiRequests.length, 4);
  // An explicit latest-pair request can start with just a package name.
  // It must not fetch wheels, use index file URLs, or leave floating references.
  const simple = "https://pypi.org/simple/demo/";
  const releases = [
    { filename: "demo-1.1-py3-none-any.whl" },
    { filename: "demo-1.0-py3-none-any.whl" },
    { filename: "demo-1.2rc1-py3-none-any.whl" },
    { filename: "demo-1.3-py3-none-any.whl", yanked: true },
  ];
  publicFiles.set(simple, JSON.stringify({ name: "Demo", files: releases }));
  await el("project").fill("Demo");
  await el("before").fill("");
  await el("after").fill("");
  assert.equal(pypiRequests.length, 4);
  await click("recent");
  await el("overview").waitFor({ timeout: 60000 });
  await idle();
  await expectText("release", "demo 1.0 → 1.1");
  assert.equal(await el("before").inputValue(), "1.0");
  assert.equal(await el("after").inputValue(), "1.1");
  assert.equal(pypiRequests[4], simple);
  assert.deepEqual(pypiRequests.slice(5).sort(), [
    index + "1.0/json",
    index + "1.1/json",
  ]);
  await click("share");
  await expectText(
    "shareStatus",
    "Copied a link to these inputs. Opening it does not contact PyPI.",
  );
  assert.equal(
    await page.evaluate(() => navigator.clipboard.readText()),
    comparison,
  );
  await noOverflow();
  publicFiles.set(
    simple,
    JSON.stringify({ name: "demo", files: releases.slice(0, 1) }),
  );
  await click("recent");
  await expectText(
    "progress",
    "Found fewer than two stable releases with wheels. Enter exact versions instead.",
  );
  await idle();
  assert.equal(await el("overview").isVisible(), false);
  assert.equal(await el("before").inputValue(), "1.0");
  assert.equal(await el("after").inputValue(), "1.1");
  assert.deepEqual(pypiRequests.slice(7), [simple]);
  assert.deepEqual(errors, []);
  console.log(
    "Passed examples, filters, local worker, report export, matrix repair, viewport, privacy and licenses.",
  );
} finally {
  await browser.close();
}
