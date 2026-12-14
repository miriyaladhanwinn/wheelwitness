// Only filenames, explicit policy values and the selected PyPI release belong
// in a step. No field comes from inside an inspected archive.
const action =
  "miriyaladhanwinn/wheelwitness@68ca2ff9211f536dc1891ea559a1c7f4e6e9b1c9";

function safe(value) {
  // YAML quoting alone cannot turn an Actions expression into plain text.
  if (/\$\{\{|[\p{Cc}\p{Cf}\p{Cs}\u2028\u2029]/u.test(value)) {
    throw Error(
      "This policy contains characters that can’t be exported to a workflow. See the Action guide for manual setup.",
    );
  }
  return value;
}

// The CLI validates the requirements during comparison. Export only those
// explicit values. The user's build paths and the PyPI version stay in YAML.
export function projectPolicy({ required, tags, targets = [], strict }) {
  const lines = ["[tool.wheelwitness]"];
  for (const [key, values] of [
    ["required-paths", required],
    ["required-tags", tags],
    ["python-targets", targets],
  ]) {
    if (!values.length) continue;
    const unique = [...new Set(values)];
    if (unique.length > 1024) {
      throw Error("Use at most 1,024 values per setting in pyproject.toml.");
    }
    // With controls and unpaired surrogates excluded, JSON's double-quoted
    // string escapes are also valid TOML basic string escapes.
    const strings = unique.map((value) => JSON.stringify(safe(value)));
    lines.push(key + " = [" + strings.join(", ") + "]");
  }
  if (strict) lines.push("strict = true");
  if (lines.length === 1) return "";
  const file = lines.join("\n") + "\n";
  if (new TextEncoder().encode(file).length > 1024 * 1024) {
    throw Error("The exported policy exceeds the 1 MiB config file limit.");
  }
  return file;
}

function buildStep(
  inputs,
  { required, tags, strict, targets = [] },
  useConfig,
) {
  const lines = [
    "- name: Compare wheel releases",
    "  id: wheelwitness",
    "  uses: " + action,
    "  with:",
    ...Object.entries(inputs).map(
      ([key, value]) => "    " + key + ": " + JSON.stringify(safe(value)),
    ),
    '    report-only: "true"',
  ];
  if (useConfig) {
    lines.push('    config: "pyproject.toml"');
    return lines.join("\n") + "\n";
  }
  if (strict) lines.push('    strict: "true"');
  if (targets.length)
    lines.push(
      "    python-targets: " + JSON.stringify(safe(targets.join(" "))),
    );
  for (const [key, values] of [
    ["required-tags", tags],
    ["required-paths", required],
  ]) {
    if (values.length)
      lines.push(
        "    " + key + ": |-",
        ...values.map((value) => "      " + safe(value)),
      );
  }
  return lines.join("\n") + "\n";
}

export function actionStep(config, useConfig = false) {
  const { baseline, candidate, matrix } = config;
  const source = (dir, files) => (matrix ? dir : dir + "/" + files[0].name);
  return buildStep(
    {
      baseline: source("previous", baseline),
      candidate: source("candidate", candidate),
      ...(matrix ? { matrix: "true" } : {}),
    },
    config,
    useConfig,
  );
}

// For the next build, today's candidate becomes the previous release.
export function publicActionStep({ manifest, policy }, useConfig = false) {
  return buildStep(
    {
      "pypi-baseline": manifest.project + "==" + manifest.candidate.version,
      ...(manifest.tag ? { "pypi-tag": manifest.tag } : {}),
      candidate: "dist",
    },
    policy,
    useConfig,
  );
}
