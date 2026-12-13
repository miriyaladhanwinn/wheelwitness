// Use the running Pyodide instance and the generated demo wheels, without any
// external requests. Live PyPI contents can change between CI runs.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";

export function entry(filename, bytes) {
  return {
    filename,
    url: "https://files.pythonhosted.org/packages/test/" + filename,
    size: bytes.length,
    digests: { sha256: createHash("sha256").update(bytes).digest("hex") },
    packagetype: "bdist_wheel",
    yanked: false,
  };
}

export const documentFor = (version, files) => ({
  info: { name: "demo", version },
  urls: [{ packagetype: "sdist" }, ...files],
});

export async function checkTrial(py, evaluate, url, before, after) {
  const { initTrial, lookup, inspect } = await import(
    new URL("trial.mjs", url)
  );
  const request = await initTrial(
    py,
    await readFile(new URL("runtime/trial.zip", url)),
  );
  const old = Buffer.from(await before.arrayBuffer()),
    newer = Buffer.from(await after.arrayBuffer());
  const a = entry(before.name, old),
    b = entry(after.name, newer);
  const platform = entry(
    "demo-1.0-cp314-cp314t-manylinux_2_24_aarch64.manylinux_2_28_aarch64.whl",
    old,
  );
  const previous = "https://pypi.org/pypi/demo/1.0/json",
    candidate = "https://pypi.org/pypi/demo/1.1/json";
  const sources = new Map([
    [previous, documentFor("1.0", [a, platform, { ...a, yanked: true }])],
    [candidate, documentFor("1.1", [b])],
    [a.url, old],
    [b.url, newer],
  ]);
  const inputs = { project: "Demo", before: "1.0", after: "1.1", tag: "" };
  const realFetch = globalThis.fetch,
    requests = [];
  globalThis.fetch = async (address, options) => {
    assert.deepEqual(options, {
      credentials: "omit",
      redirect: "error",
      referrerPolicy: "no-referrer",
    });
    requests.push(address.href);
    const data = sources.get(address.href);
    if (data === undefined) return new Response("not found", { status: 404 });
    return new Response(Buffer.isBuffer(data) ? data : JSON.stringify(data));
  };
  try {
    for (const invalid of [
      { project: "a/b" },
      { after: "1" },
      { before: "latest" },
      { tag: "py2.py3-none-any" },
    ])
      await assert.rejects(lookup(request, { ...inputs, ...invalid }));
    assert.deepEqual(requests, []);
    const preview = await lookup(request, inputs);
    assert.deepEqual(requests, [previous, candidate]);
    assert.equal(preview.count, 3);
    assert.equal(preview.shared, 1);
    assert.deepEqual(preview.removed, [
      "cp314-cp314t-manylinux_2_24_aarch64",
      "cp314-cp314t-manylinux_2_28_aarch64",
    ]);
    assert.deepEqual(preview.added, []);
    assert.deepEqual(preview.manifest.previous.skipped, {
      other_tags: 0,
      yanked: 1,
    });
    const filtered = await lookup(request, { ...inputs, tag: "PY3-none-any" });
    assert.equal(filtered.count, 2);
    assert.deepEqual(filtered.removed, []);
    assert.equal(filtered.manifest.previous.skipped.other_tags, 1);
    const progress = [];
    const result = await inspect(py, evaluate, filtered, (n, total) =>
      progress.push([n, total]),
    );
    assert.deepEqual(progress, [
      [1, 2],
      [2, 2],
    ]);
    assert.equal(result.gate, "fail");
    assert.ok(result.findings.some((f) => f.rule === "entry-point-removed"));
    assert.deepEqual(requests.slice(-2), [a.url, b.url]);

    for (const bytes of [
      Buffer.from([1]),
      Buffer.alloc(newer.length),
      Buffer.alloc(newer.length + 1),
    ]) {
      sources.set(b.url, bytes);
      await assert.rejects(
        inspect(
          py,
          () => assert.fail("Do not compare partial downloads"),
          filtered,
          () => {},
        ),
        /mismatch|size limit/,
      );
    }
    for (const files of [
      [{ ...a, size: 128 * 1024 * 1024 }],
      [a, entry("demo-1.0-1-py3-none-any.whl", old)],
    ]) {
      sources.set(previous, documentFor("1.0", files));
      const limited = await lookup(request, inputs);
      assert.ok(limited.limit);
      const count = requests.length;
      await assert.rejects(
        inspect(py, evaluate, limited, () => {}),
        /CLI|one build/,
      );
      assert.equal(requests.length, count);
    }
    sources.set(
      previous,
      documentFor("1.0", [{ ...a, url: "https://example.org/" + before.name }]),
    );
    await assert.rejects(lookup(request, inputs), /file URL/);
    sources.set(previous, Buffer.alloc(4 * 1024 * 1024 + 1));
    await assert.rejects(lookup(request, inputs), /size limit/);
    sources.delete(previous);
    await assert.rejects(lookup(request, inputs), /HTTP 404/);
    assert.ok(
      requests.every((item) =>
        [previous, candidate, a.url, b.url].includes(item),
      ),
    );
  } finally {
    globalThis.fetch = realFetch;
  }
  console.log(
    "Passed public tag preview, filtered comparison, source checks, download limits and hash mismatches.",
  );
}
