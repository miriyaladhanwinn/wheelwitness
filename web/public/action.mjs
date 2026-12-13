// Emit a step, not a workflow. Only the selected filenames and explicit policy
// values belong in the snippet. No field comes from inspected wheel contents.
export function actionStep(config) {
  const { baseline, candidate, strict, matrix, required, targets, tags } =
    config;
  const safe = (value) => {
    // YAML quoting alone cannot turn a GitHub Actions expression into plain text.
    if (/\$\{\{|[\p{Cc}\p{Cf}\u2028\u2029]/u.test(value)) {
      throw Error(
        "This policy contains characters that can’t be exported to a workflow. See the Action guide for manual setup.",
      );
    }
    return value;
  };
  const source = (dir, files) =>
    JSON.stringify(matrix ? dir : dir + "/" + safe(files[0].name));
  const lines = [
    "- name: Compare wheel releases",
    "  id: wheelwitness",
    "  uses: miriyaladhanwinn/wheelwitness@f9cfb3724afe13d0629f255e92d3539c745ee7f4",
    "  with:",
    "    baseline: " + source("previous", baseline),
    "    candidate: " + source("candidate", candidate),
    '    report-only: "true"',
  ];
  if (matrix) lines.push('    matrix: "true"');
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
