// Public release metadata and optional wheel downloads. This module has no
// access to a user's local file selections or the local comparison worker.
import { compareFiles } from "./engine.mjs";

const MiB = 1024 * 1024;

export async function initTrial(py, contents) {
  py.FS.writeFile("/runtime/trial.zip", contents);
  py.runPython(
    'import sys\nsys.path.append("/runtime/trial.zip")\nfrom pypi_bridge import trial_request, trial_versions',
  );
  return {
    request: py.globals.get("trial_request"),
    versions: py.globals.get("trial_versions"),
  };
}

async function read(url, origin, limit, index = false) {
  const address = new URL(url);
  if (
    address.origin !== origin ||
    address.username ||
    address.password ||
    address.search ||
    address.hash
  )
    throw Error("Unexpected PyPI URL.");
  const response = await fetch(address, {
    credentials: "omit",
    redirect: "error",
    referrerPolicy: "no-referrer",
    ...(index && {
      headers: { Accept: "application/vnd.pypi.simple.v1+json" },
    }),
  });
  if (!response.ok || !response.body)
    throw Error(
      "PyPI returned HTTP " +
        response.status +
        ". Check the public project and exact versions.",
    );
  const reader = response.body.getReader();
  const chunks = [];
  let size = 0;
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    size += value.byteLength;
    if (size > limit) {
      await reader.cancel();
      throw Error(
        index
          ? "The PyPI project index exceeds 4 MiB. Enter two exact versions instead."
          : "Download exceeded its size limit. No comparison was made.",
      );
    }
    chunks.push(value);
  }
  return new Blob(chunks);
}

export async function recentInputs({ versions }, inputs) {
  const raw = JSON.stringify(inputs);
  const plan = JSON.parse(versions(raw));
  if (plan.error) throw Error(plan.error);
  const index = await read(plan.url, "https://pypi.org", 4 * MiB, true);
  const pair = JSON.parse(versions(raw, await index.text()));
  if (pair.error) throw Error(pair.error);
  return { ...inputs, before: pair.before, after: pair.after };
}

export async function lookup({ request }, inputs) {
  const raw = JSON.stringify(inputs);
  const plan = JSON.parse(request(raw));
  if (plan.error) throw Error(plan.error);
  const documents = await Promise.all(
    plan.urls.map(async (url) => {
      const response = await read(url, "https://pypi.org", 4 * MiB);
      return response.text();
    }),
  );
  const result = JSON.parse(request(raw, ...documents));
  if (result.error) throw Error(result.error);
  const { previous, candidate } = result.manifest;
  const files = [...previous.files, ...candidate.files];
  result.bytes = files.reduce((sum, f) => sum + f.size, 0);
  result.count = files.length;
  if (result.ambiguous) {
    result.limit =
      "A release has multiple builds for one tag. To inspect contents, choose one build per tag in the local tool.";
  } else if (result.bytes > 128 * MiB || files.length > 128) {
    result.limit =
      "For file inspection, select a shared tag or use the CLI. This browser accepts 128 wheels and 128 MiB combined.";
  }
  return result;
}

async function verifiedFile(file) {
  const blob = await read(
    file.url,
    "https://files.pythonhosted.org",
    file.size,
  );
  const bytes = await crypto.subtle.digest("SHA-256", await blob.arrayBuffer());
  const hash = Array.from(new Uint8Array(bytes), (x) =>
    x.toString(16).padStart(2, "0"),
  ).join("");
  if (blob.size !== file.size || hash !== file.sha256)
    throw Error(
      "Size or SHA-256 mismatch for " +
        file.filename +
        ". No comparison was made.",
    );
  return new File([blob], file.filename);
}

export async function inspect(py, evaluate, preview, progress) {
  if (preview.limit) throw Error(preview.limit);
  const config = {
    matrix: true,
    targets: preview.policy.targets,
    required: preview.policy.required,
    tags: preview.policy.tags,
    strict: false,
    baseline: [],
    candidate: [],
  };
  let completed = 0;
  for (const [from, to] of [
    ["previous", "baseline"],
    ["candidate", "candidate"],
  ]) {
    for (const file of preview.manifest[from].files) {
      config[to].push(await verifiedFile(file));
      progress(++completed, preview.count);
    }
  }
  return compareFiles(py, evaluate, config);
}
