// A shared link never contains wheel URLs, metadata, results or local filenames.
export const names = [
  "project",
  "before",
  "after",
  "tag",
  "path",
  "requireTag",
  "python",
];

export function fieldsFromLink(hash) {
  if (!hash || hash === "#") return null;
  const params = new URLSearchParams(hash.slice(1));
  // Multiple requirements use repeated keys. Never allow an encoded newline
  // to turn one URL value into several rules.
  if (
    !params.has("project") ||
    [...params.keys()].some((key) => !names.includes(key))
  )
    throw Error("Unrecognized trial link. Enter the public inputs again.");
  return names.map((name) => {
    const fields = params.getAll(name);
    const many = name === "path" || name === "requireTag";
    if (
      fields.length > (many ? 16 : 1) ||
      fields.some(
        (value) =>
          (fields.length > 1 && !value) ||
          value !== value.trim() ||
          /[\p{Cc}\p{Cf}\u2028\u2029\ufffd]/u.test(value),
      )
    )
      throw Error(
        "Invalid or repeated trial field. Enter the public inputs again.",
      );
    if (
      many &&
      fields.some(
        (value) => Array.from(value).length > (name === "path" ? 240 : 250),
      )
    )
      throw Error(
        "A trial link field is too long. Enter the public inputs again.",
      );
    return fields.join("\n");
  });
}

// An allowlist shared by the URL and the workflow_dispatch input file.
// Keep values in JSON data. Never interpolate them into a shell command.
export function trialInputs({ manifest, policy }) {
  const { project, previous, candidate, tag } = manifest;
  return {
    project,
    previous: previous.version,
    candidate: candidate.version,
    ...(tag && { tag }),
    ...(policy.required.length && {
      required_path: policy.required.join("\n"),
    }),
    ...(policy.tags.length && { required_tag: policy.tags.join("\n") }),
    ...(policy.targets.length && { python_targets: policy.targets.join(" ") }),
  };
}

export function trialLink(metadata, location) {
  const inputs = trialInputs(metadata);
  const params = new URLSearchParams({
    project: inputs.project,
    before: inputs.previous,
    after: inputs.candidate,
  });
  if (inputs.tag) params.set("tag", inputs.tag);
  for (const path of metadata.policy.required) params.append("path", path);
  for (const tag of metadata.policy.tags) params.append("requireTag", tag);
  if (inputs.python_targets) params.set("python", inputs.python_targets);
  const link = new URL("./pypi.html", location);
  link.hash = params.toString();
  return link;
}
