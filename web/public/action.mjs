// Only filenames, explicit policy values and the selected PyPI release belong
// in a step. No field comes from inside an inspected archive.
const action =
  "miriyaladhanwinn/wheelwitness@8a187024c95e86e4c6d6ec60f5278d72b8ed2583";

function safe(value) {
  // YAML quoting alone cannot turn an Actions expression into plain text.
  if (/\$\{\{|[\p{Cc}\p{Cf}\u2028\u2029]/u.test(value)) {
    throw Error(
      "This policy contains characters that can’t be exported to a workflow. See the Action guide for manual setup.",
    );
  }
  return value;
}

function buildStep(inputs, { required, tags, strict, targets = [] }) {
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

export function actionStep(config) {
  const { baseline, candidate, matrix } = config;
  const source = (dir, files) => (matrix ? dir : dir + "/" + files[0].name);
  return buildStep(
    {
      baseline: source("previous", baseline),
      candidate: source("candidate", candidate),
      ...(matrix ? { matrix: "true" } : {}),
    },
    config,
  );
}

// For the next build, today's candidate becomes the previous release.
export function publicActionStep({ manifest, policy }) {
  return buildStep(
    {
      "pypi-baseline": manifest.project + "==" + manifest.candidate.version,
      ...(manifest.tag ? { "pypi-tag": manifest.tag } : {}),
      candidate: "dist",
    },
    policy,
  );
}
