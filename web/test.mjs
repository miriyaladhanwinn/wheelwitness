// Run the same Python/WebAssembly engine used by the worker on generated fixtures.
import assert from "node:assert/strict";
import { readFile, readdir } from "node:fs/promises";
import { resolve, join } from "node:path";
import { pathToFileURL } from "node:url";
import { spawnSync } from "node:child_process";
import { checkTrial } from "./trial-test.mjs";

const [site, matrix, python = "python"] = process.argv.slice(2);
const url = pathToFileURL(resolve(site) + "/");
const { loadPyodide } = await import(new URL("runtime/pyodide.mjs", url));
const { initEngine, compareFiles, argumentsFor } = await import(
  new URL("engine.mjs", url)
);
const { actionStep, projectPolicy } = await import(new URL("action.mjs", url));
const py = await loadPyodide();
const evaluate = await initEngine(py, (name) =>
  readFile(new URL("runtime/" + name + ".zip", url)),
);
const files = async (dir) =>
  Promise.all(
    (await readdir(dir))
      .sort()
      .map(async (name) => new File([await readFile(join(dir, name))], name)),
  );
const [before, after] = await files(join(site, "sample"));
await checkTrial(py, evaluate, url, before, after);
const config = {
  baseline: [before],
  candidate: [after],
  targets: ["3.10", "3.11"],
  required: [],
  tags: [],
  matrix: false,
  strict: false,
};
const check = async (options, args, code) => {
  const browser = await compareFiles(py, evaluate, { ...config, ...options });
  const cli = spawnSync(
    python,
    ["-m", "wheelwitness", "--format=json", ...args],
    { encoding: "utf8" },
  );
  assert.equal(cli.status, code, cli.stderr + cli.stdout);
  assert.deepEqual(browser, JSON.parse(cli.stdout));
  for (const side of ["baseline", "candidate"]) {
    assert.deepEqual(py.FS.readdir("/inputs/" + side), [".", ".."]);
  }
};
const pair = [
  join(site, "sample", before.name),
  join(site, "sample", after.name),
  "--python",
  "3.10",
  "--python",
  "3.11",
];
await check({}, pair, 1);
await check(
  { required: ["demo/one.txt"], strict: true },
  [...pair, "--require-path", "demo/one.txt", "--strict"],
  1,
);
await check({ targets: ["bad"] }, [pair[0], pair[1], "--python", "bad"], 2);
const baseline = await files(join(matrix, "previous"));
for (const [folder, code] of [
  ["candidate", 1],
  ["repaired", 0],
]) {
  const candidate = await files(join(matrix, folder));
  const tag = "cp312-cp312-manylinux_2_28_aarch64";
  await check(
    { matrix: true, baseline, candidate, tags: [tag], targets: [] },
    [
      "--matrix",
      join(matrix, "previous"),
      join(matrix, folder),
      "--require-tag",
      tag,
    ],
    code,
  );
}
await assert.rejects(
  compareFiles(py, evaluate, {
    ...config,
    baseline: [new File(["x"], "../file.whl")],
  }),
  /filenames/,
);
await assert.rejects(
  compareFiles(py, evaluate, {
    ...config,
    matrix: true,
    candidate: [after, after],
  }),
  /Duplicate/,
);
const bad = new File(["bad zip"], after.name);
assert.equal(
  (await compareFiles(py, evaluate, { ...config, candidate: [bad] })).gate,
  "error",
);
assert.throws(() => argumentsFor({ ...config, baseline: [] }), /both releases/);
assert.throws(
  () => argumentsFor({ ...config, tags: ["py3-none-any"] }),
  /matrix mode/,
);
assert.throws(
  () => argumentsFor({ ...config, candidate: Array(128).fill(after) }),
  /128 wheels/,
);
assert.throws(
  () => argumentsFor({ ...config, candidate: [{ size: 128 * 1024 * 1024 }] }),
  /128 MiB/,
);
for (const side of ["baseline", "candidate"]) {
  assert.deepEqual(py.FS.readdir("/inputs/" + side), [".", ".."]);
}
const snippet = actionStep(config);
assert.ok(snippet.includes('baseline: "previous/' + before.name + '"'));
assert.ok(snippet.includes('report-only: "true"'));
assert.ok(snippet.includes('python-targets: "3.10 3.11"'));
const multi = actionStep({
  ...config,
  matrix: true,
  tags: ["py3-none-any"],
  required: ["demo/py.typed", "demo/name with spaces"],
  strict: true,
});
assert.ok(multi.includes('matrix: "true"'));
assert.ok(multi.includes('strict: "true"'));
assert.ok(multi.includes("required-tags: |-\n      py3-none-any"));
assert.ok(
  multi.includes(
    "required-paths: |-\n      demo/py.typed\n      demo/name with spaces",
  ),
);
assert.ok(!multi.includes(before.name));
const plain = { ...config, matrix: true, targets: [] };
const explicit = {
  ...plain,
  targets: ["3.10", "3.11"],
  required: ["demo/py.typed", 'demo/"café" # copy.txt', "demo/py.typed"],
  tags: ["py3-none-any"],
  strict: true,
};
const fileStep = actionStep(explicit, true);
assert.match(fileStep, /config: "pyproject.toml"/);
assert.match(fileStep, /matrix: "true"/);
assert.match(fileStep, /report-only: "true"/);
assert.doesNotMatch(fileStep, /required-|strict|python-targets/);
const policy = projectPolicy(explicit);
assert.equal(projectPolicy(plain), "");
assert.equal(
  projectPolicy({ ...plain, strict: true }),
  "[tool.wheelwitness]\nstrict = true\n",
);
assert.equal(policy.match(/py\.typed/g).length, 1);
assert.ok(!policy.includes(before.name));
// Replay the exported table through the shipped CLI in the browser runtime.
const path = "/inputs/pyproject.toml";
py.FS.writeFile(path, policy);
try {
  const fromConfig = await compareFiles(
    py,
    (args) => evaluate(JSON.stringify(["--config", path, ...JSON.parse(args)])),
    plain,
  );
  assert.equal(fromConfig.gate, "fail");
  assert.ok(fromConfig.findings.some((f) => f.subject.includes('"café"')));
  // The CLI attaches policy provenance only for runs that read a TOML file.
  assert.deepEqual(fromConfig, {
    ...(await compareFiles(py, evaluate, explicit)),
    policy: { required_paths: [...new Set(explicit.required)], strict: true },
  });
} finally {
  py.FS.unlink(path);
}
assert.throws(
  () =>
    projectPolicy({
      ...config,
      required: Array.from({ length: 1025 }, (_, i) => "demo/" + i),
    }),
  /1,024/,
);
assert.throws(
  () => projectPolicy({ ...config, required: ["é".repeat(512 * 1024)] }),
  /1 MiB/,
);
for (const unsafe of [
  "demo/\nfile",
  "demo/\u2028file",
  "demo/\ud800file",
  "$" + "{{ github.ref }}",
]) {
  assert.throws(
    () => actionStep({ ...config, required: [unsafe] }),
    /exported/,
  );
  assert.throws(
    () => projectPolicy({ ...config, required: [unsafe] }),
    /exported/,
  );
}
console.log(
  "Passed CLI equivalence, report policies, matrix repair, invalid input and file cleanup.",
);
