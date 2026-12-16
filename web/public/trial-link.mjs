// A shared link never contains wheel URLs, metadata, results or local filenames.
export const names = [
  "project",
  "before",
  "after",
  "tag",
  "path",
  "requireTag",
];

export function fieldsFromLink(hash) {
  if (!hash || hash === "#") return null;
  const params = new URLSearchParams(hash.slice(1));
  // Validate before filling in the form. A text field silently drops newlines.
  if (
    !params.has("project") ||
    [...params.keys()].some((key) => !names.includes(key))
  )
    throw Error("Unrecognized trial link. Enter the public inputs again.");
  return names.map((name) => {
    const fields = params.getAll(name);
    const value = fields[0] ?? "";
    if (
      fields.length > 1 ||
      value !== value.trim() ||
      /[\p{Cc}\p{Cf}\u2028\u2029\ufffd]/u.test(value)
    )
      throw Error(
        "Invalid or repeated trial field. Enter the public inputs again.",
      );
    return value;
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
    ...(policy.required.length && { required_path: policy.required[0] }),
    ...(policy.tags.length && { required_tag: policy.tags[0] }),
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
  if (inputs.required_path) params.set("path", inputs.required_path);
  if (inputs.required_tag) params.set("requireTag", inputs.required_tag);
  const link = new URL("./pypi.html", location);
  link.hash = params.toString();
  return link;
}
