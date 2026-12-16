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
  const { initTrial, lookup, inspect, recentInputs } = await import(
    new URL("trial.mjs", url)
  );
  const { fieldsFromLink, trialInputs, trialLink } = await import(
    new URL("trial-link.mjs", url)
  );
  const { publicActionStep } = await import(new URL("action.mjs", url));
  const bridge = await initTrial(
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
  const projectIndex = "https://pypi.org/simple/demo/";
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
      ...(address.href === projectIndex && {
        headers: { Accept: "application/vnd.pypi.simple.v1+json" },
      }),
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
      { path: "demo/../py.typed" },
      { path: "demo/" },
      { path: "demo/\nfile" },
      { path: "$" + "{{ github.ref }}" },
      { path: "x".repeat(241) },
      { path: "valid.py\ndemo/../outside" },
      { path: "valid.py\ndemo/" },
      { path: "valid.py\n" + "x".repeat(241) },
      { path: "valid.py\nbad\u2028next" },
      { path: "valid.py\n$" + "{{ github.ref }}" },
      { path: "a\n".repeat(17) },
      { requireTag: "py3-none-any\ninvalid" },
      { requireTag: "py3-none-any\n".repeat(17) },
      {
        tag: "py3-none-any",
        requireTag: "py3-none-any\ncp312-cp312-win_amd64",
      },
      { requireTag: "invalid" },
      { python: "3.10 3.11rc1" },
      { python: "latest" },
      { python: Array.from({ length: 17 }, (_, i) => "3." + i).join(" ") },
      { tag: "py3-none-any", requireTag: "cp312-cp312-win_amd64" },
    ])
      await assert.rejects(lookup(bridge, { ...inputs, ...invalid }));
    assert.deepEqual(requests, []);
    assert.equal(fieldsFromLink(""), null);
    for (const invalid of [
      "&path=a%0Ab",
      "&path=a&path=b%0Ac",
      "&path=a&path=",
      "&path=a&path=" + "x".repeat(241),
      "&requireTag=py3-none-any&requireTag=other%0Athird",
      "&path=test".repeat(17),
      "&requireTag=py3-none-any".repeat(17),
      "&project=another",
      "&python=3.10&python=3.11",
      "&python=3.10%0A3.11",
      "&tag=one&tag=two",
      "&requireTags=misspelled",
      "&path=%20file",
    ])
      assert.throws(() => fieldsFromLink("#project=demo" + invalid), /trial/);
    for (const invalid of [
      { project: "../other" },
      { tag: "bad" },
      { path: "demo/a\n../sensitive" },
      { requireTag: "missing" },
      { python: "3.10 unstable" },
    ])
      await assert.rejects(recentInputs(bridge, { ...inputs, ...invalid }));
    assert.deepEqual(requests, []);
    const preview = await lookup(bridge, inputs);
    assert.deepEqual(requests, [previous, candidate]);
    assert.equal(preview.count, 3);
    assert.equal(preview.shared, 1);
    assert.deepEqual(preview.removed, [
      "cp314-cp314t-manylinux_2_24_aarch64",
      "cp314-cp314t-manylinux_2_28_aarch64",
    ]);
    assert.deepEqual(preview.added, []);
    assert.deepEqual(preview.policy, { required: [], tags: [], targets: [] });
    assert.deepEqual(trialInputs(preview), {
      project: "demo",
      previous: "1.0",
      candidate: "1.1",
    });
    const base = "https://example.org/tools/pypi.html?irrelevant=1#previous";
    assert.equal(
      trialLink(preview, base).href,
      "https://example.org/tools/pypi.html#project=demo&before=1.0&after=1.1",
    );
    assert.doesNotMatch(
      publicActionStep(preview),
      /required-|pypi-tag|matrix:/,
    );
    assert.deepEqual(preview.manifest.previous.skipped, {
      other_tags: 0,
      yanked: 1,
    });
    const filtered = await lookup(bridge, { ...inputs, tag: "PY3-none-any" });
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
    const path = "demo/a & b+#.json";
    const checked = await lookup(bridge, {
      ...inputs,
      tag: "PY3-none-any",
      path,
      requireTag: "PY3-none-any",
    });
    assert.deepEqual(checked.manifest, filtered.manifest);
    const dispatch = trialInputs(checked);
    assert.deepEqual(dispatch, {
      project: "demo",
      previous: "1.0",
      candidate: "1.1",
      tag: "py3-none-any",
      required_path: path,
      required_tag: "py3-none-any",
    });
    assert.deepEqual(JSON.parse(JSON.stringify(dispatch)), dispatch);
    const link = trialLink(checked, base);
    assert.deepEqual(fieldsFromLink(link.hash), [
      "demo",
      "1.0",
      "1.1",
      "py3-none-any",
      path,
      "py3-none-any",
      "",
    ]);
    const step = publicActionStep(checked);
    assert.match(step, /wheelwitness@[0-9a-f]{40}\n/);
    assert.match(step, /pypi-baseline: "demo==1\.1"/);
    assert.ok(step.includes('pypi-tag: "py3-none-any"'));
    assert.ok(step.includes('candidate: "dist"'));
    assert.ok(step.includes('report-only: "true"'));
    assert.ok(step.includes("required-paths: |-\n      " + path));
    assert.ok(step.includes("required-tags: |-\n      py3-none-any"));
    const shared = publicActionStep(checked, true);
    assert.ok(shared.includes('pypi-baseline: "demo==1.1"'));
    assert.ok(shared.includes('pypi-tag: "py3-none-any"'));
    assert.ok(shared.includes('config: "pyproject.toml"'));
    assert.ok(shared.includes('report-only: "true"'));
    assert.doesNotMatch(shared, /required-paths|required-tags/);
    assert.ok(!step.includes(before.name));
    const missing = await inspect(py, evaluate, checked, () => {});
    assert.ok(
      missing.findings.some(
        (f) =>
          f.rule === "required-path-missing" && f.subject.endsWith("::" + path),
      ),
    );
    assert.ok(!missing.findings.some((f) => f.rule === "required-tag-missing"));
    // Only the universal wheels have actual demo archives. Drop the
    // filename-only platform example for this unfiltered content check.
    sources.set(previous, documentFor("1.0", [a]));
    const plain = await lookup(bridge, inputs);
    const files = [path, "demo/second file.txt", "demo/λ.pyi"];
    const tags = ["py3-none-any", "cp312-cp312-win_amd64"];
    const targets = ["3.11.0", "3.12.1"];
    const multi = await lookup(bridge, {
      ...inputs,
      path: [...files, "", path].join("\n"),
      requireTag: [...tags, "PY3-none-any"].join("\n"),
      python: "3.11 3.12.1 3.11.0",
    });
    assert.deepEqual(multi.manifest, plain.manifest);
    assert.deepEqual(multi.policy, { required: files, tags, targets });
    const multiLink = trialLink(multi, base);
    assert.ok(!multiLink.hash.includes("%0A"));
    assert.deepEqual(fieldsFromLink(multiLink.hash), [
      "demo",
      "1.0",
      "1.1",
      "",
      files.join("\n"),
      tags.join("\n"),
      targets.join(" "),
    ]);
    assert.deepEqual(trialInputs(multi), {
      project: "demo",
      previous: "1.0",
      candidate: "1.1",
      required_path: files.join("\n"),
      required_tag: tags.join("\n"),
      python_targets: targets.join(" "),
    });
    const multiReport = await inspect(py, evaluate, multi, () => {});
    assert.deepEqual(multiReport.python_targets, targets);
    assert.ok(missing.findings.some((f) => f.rule === "python-target-dropped"));
    assert.ok(
      !multiReport.findings.some((f) => f.rule === "python-target-dropped"),
    );
    assert.ok(
      multiReport.findings.some((f) => f.rule === "python-spec-changed"),
    );
    for (const file of files) {
      assert.ok(
        multiReport.findings.some(
          (f) =>
            f.rule === "required-path-missing" &&
            f.subject.endsWith("::" + file),
        ),
      );
    }
    assert.deepEqual(
      multiReport.findings
        .filter((f) => f.rule === "required-tag-missing")
        .map((f) => f.subject),
      [tags[1]],
    );
    const required = await lookup(bridge, {
      ...inputs,
      requireTag: "cp312-cp312-win_amd64",
    });
    assert.ok(!required.added.length && required.policy.tags.length === 1);
    assert.throws(
      () =>
        publicActionStep({
          ...checked,
          policy: { required: ["$" + "{{ github.ref }}"], tags: [] },
        }),
      /exported/,
    );

    // Discovery only requests an index. Duplicate files, yanked releases,
    // prereleases, legacy names and source-only versions cannot displace a pair.
    const wheel = (version) => ({
      filename: "demo-" + version + "-py3-none-any.whl",
    });
    const stable = [
      wheel("1.10"),
      wheel("1.10.0"),
      wheel("1.9"),
      wheel("1.9.post1"),
      wheel("1.11rc2"),
      wheel("1.12.dev1"),
      wheel("1.12+test"),
      { ...wheel("2.0"), yanked: true },
      { ...wheel("3.0"), yanked: "withdrawn" },
      { filename: "demo-4.tar.gz" },
      { filename: "old.whl" },
    ];
    const discovery = {
      ...inputs,
      before: "",
      after: "",
      path,
      tag: "cp312-cp312-win_amd64",
    };
    sources.set(projectIndex, { name: "demo", files: stable });
    const start = requests.length;
    assert.deepEqual(await recentInputs(bridge, discovery), {
      ...discovery,
      before: "1.9.post1",
      after: "1.10",
    });
    assert.deepEqual(requests.slice(start), [projectIndex]);
    for (const [data, pattern] of [
      [
        { name: "demo", files: [wheel("1.10"), wheel("1.10.0")] },
        /fewer than two/,
      ],
      [{ name: "other", files: stable }, /different project/],
      [
        {
          name: "demo",
          files: [...stable, { filename: "other-2-py3-none-any.whl" }],
        },
        /Unexpected project/,
      ],
      [{ name: "demo", files: "bad" }, /could not read/i],
      [Buffer.from("not JSON"), /could not read/i],
      [Buffer.alloc(4 * 1024 * 1024 + 1), /exceeds 4 MiB/],
    ]) {
      sources.set(projectIndex, data);
      await assert.rejects(recentInputs(bridge, inputs), pattern);
    }
    sources.set(projectIndex, { name: "demo", files: [b, a] });
    const exact = await recentInputs(bridge, {
      ...inputs,
      before: "",
      after: "",
    });
    assert.deepEqual(exact, inputs);
    const resolved = await lookup(bridge, exact);
    assert.deepEqual(resolved.manifest, plain.manifest);
    assert.equal(trialLink(resolved, base).href, trialLink(plain, base).href);
    assert.ok(
      publicActionStep(resolved).includes('pypi-baseline: "demo==1.1"'),
    );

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
      const limited = await lookup(bridge, inputs);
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
    await assert.rejects(lookup(bridge, inputs), /file URL/);
    sources.set(previous, Buffer.alloc(4 * 1024 * 1024 + 1));
    await assert.rejects(lookup(bridge, inputs), /size limit/);
    sources.delete(previous);
    await assert.rejects(lookup(bridge, inputs), /HTTP 404/);
    assert.ok(
      requests.every((item) =>
        [previous, candidate, a.url, b.url, projectIndex].includes(item),
      ),
    );
  } finally {
    globalThis.fetch = realFetch;
  }
  console.log(
    "Passed public tag preview, filtered comparison, source checks, download limits and hash mismatches.",
  );
}
