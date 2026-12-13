// Only these two fixed, digest-checked distributions belong on the import path.
// User archives live in a separate virtual directory, outside Python's search path.
const bridge = String.raw`
import contextlib, io, json, sys
sys.path[:0] = ["/runtime/wheelwitness.zip", "/runtime/packaging.zip"]
from wheelwitness.cli import main

def evaluate_release(args_json):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            main(json.loads(args_json))
        except SystemExit:
            raise ValueError("Check Python targets, required paths and tag syntax.") from None
    if not out.getvalue():
        raise ValueError(err.getvalue() or "No comparison report was generated.")
    return out.getvalue()
`;

export async function initEngine(python, loadArchive) {
  python.FS.mkdirTree("/runtime");
  for (const name of ["wheelwitness", "packaging"]) {
    python.FS.writeFile("/runtime/" + name + ".zip", await loadArchive(name));
  }
  python.runPython(bridge);
  return python.globals.get("evaluate_release");
}

export function argumentsFor(config) {
  const { matrix, strict, baseline, candidate, targets, required, tags } =
    config;
  if (!baseline.length || !candidate.length)
    throw Error("Choose wheels for both releases.");
  const all = [...baseline, ...candidate];
  if (
    all.length > 128 ||
    all.reduce((size, file) => size + file.size, 0) > 128 * 1024 * 1024
  ) {
    throw Error(
      "This browser trial accepts up to 128 wheels and 128 MiB combined. Use the CLI for larger releases.",
    );
  }
  if (!matrix && (baseline.length !== 1 || candidate.length !== 1)) {
    throw Error("Select matrix mode to compare multiple wheels.");
  }
  if (!matrix && tags.length)
    throw Error("Enable matrix mode to require platform tags.");
  return [
    "--format=json",
    ...(matrix ? ["--matrix"] : []),
    ...(strict ? ["--strict"] : []),
    ...targets.map((v) => "--python=" + v),
    ...required.map((v) => "--require-path=" + v),
    ...tags.map((v) => "--require-tag=" + v),
    "--",
    ...["baseline", "candidate"].map(
      (side) => "/inputs/" + side + (matrix ? "" : "/" + config[side][0].name),
    ),
  ];
}

export async function compareFiles(python, evaluate, config) {
  const args = argumentsFor(config);
  const staged = [];
  try {
    for (const side of ["baseline", "candidate"]) {
      const root = "/inputs/" + side;
      python.FS.mkdirTree(root);
      const names = new Set();
      for (const file of config[side]) {
        if (
          !/^[A-Za-z0-9][A-Za-z0-9_+.!-]*\.whl$/.test(file.name) ||
          file.name.length > 255
        ) {
          throw Error(
            "Keep the original .whl filenames. Use the CLI for nonstandard names.",
          );
        }
        if (names.has(file.name))
          throw Error(
            "Duplicate filename in " + side + ". Stage one copy per wheel.",
          );
        names.add(file.name);
        const path = root + "/" + file.name;
        python.FS.writeFile(path, new Uint8Array(await file.arrayBuffer()));
        staged.push(path);
      }
    }
    return JSON.parse(evaluate(JSON.stringify(args)));
  } finally {
    for (const path of staged) python.FS.unlink(path);
  }
}
