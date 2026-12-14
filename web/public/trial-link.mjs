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

export function trialLink({ manifest, policy }, location) {
  const { project, previous, candidate, tag } = manifest;
  const params = new URLSearchParams({
    project,
    before: previous.version,
    after: candidate.version,
  });
  if (tag) params.set("tag", tag);
  if (policy.required.length) params.set("path", policy.required[0]);
  if (policy.tags.length) params.set("requireTag", policy.tags[0]);
  const link = new URL("./pypi.html", location);
  link.hash = params.toString();
  return link;
}
