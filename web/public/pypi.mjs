import { publicActionStep } from "./action.mjs";
import { clearStep, offerStep } from "./step-panel.mjs";
import { startActivity, stopActivity } from "./activity.mjs";
import {
  fieldsFromLink,
  names,
  trialInputs,
  trialLink,
} from "./trial-link.mjs";

const byId = (id) => document.getElementById(id);
const put = (id, text) => {
  byId(id).textContent = text;
};
const values = () =>
  Object.fromEntries(
    names.map((name) => {
      const field = byId(name);
      return [
        name,
        field instanceof HTMLTextAreaElement ? field.value : field.value.trim(),
      ];
    }),
  );
const arm = "cp312-cp312-macosx_15_0_arm64";
const examples = {
  packaging: ["packaging", "25.0", "26.0", ""],
  autobahn: ["autobahn", "26.6.2", "26.7.1", ""],
  mlx: ["mlx", "0.31.2", "0.32.0", arm],
  restored: ["mlx", "0.31.2", "0.32.1", arm],
  template: [
    "threewtoolkit",
    "3.3.0",
    "3.4.0",
    "",
    "ThreeWToolkit/reports/html/report_template.html",
  ],
};
const presets = document.querySelectorAll("[data-pick]");
let job, timeout, metadata, report;
let previewButton = byId("preview");

function status(message = "", failed = false) {
  put("progress", message);
  byId("progress").dataset.error = failed;
}

function finish() {
  clearTimeout(timeout);
  stopActivity();
  byId("preview").disabled = false;
  byId("recent").disabled = false;
  byId("inspect").disabled = false;
}

function terminate() {
  finish();
  job?.terminate();
  job = undefined;
  byId("inspect").hidden = true;
}

function invalidate() {
  terminate();
  metadata = report = undefined;
  status();
  put("shareStatus", "");
  clearStep();
  byId("repeatTrial").open = false;
  put("trialFields", "");
  byId("overview").hidden = byId("report").hidden = true;
  highlightSelection();
}

function highlightSelection() {
  const fields = values();
  put("tagNote", fields.tag ? " · Active" : "");
  put("pythonNote", fields.python ? " · Active" : "");
  put("policyNote", fields.path || fields.requireTag ? " · Active" : "");
  for (const button of presets) {
    const active = names.every(
      (name, i) => (examples[button.dataset.pick][i] ?? "") === fields[name],
    );
    button.setAttribute("aria-pressed", String(active));
  }
}

function populate(fields) {
  for (const [i, name] of names.entries()) byId(name).value = fields[i] ?? "";
  byId("filter").open = Boolean(byId("tag").value);
  byId("pythonFields").open = Boolean(byId("python").value);
  byId("policyFields").open = Boolean(
    byId("path").value || byId("requireTag").value,
  );
  invalidate();
}

function fromLink() {
  try {
    const fields = fieldsFromLink(location.hash);
    if (
      fields?.some((value, i) => {
        const limit = byId(names[i]).maxLength;
        return limit >= 0 && value.length > limit;
      })
    )
      throw Error(
        "A trial link field is too long. Enter the public inputs again.",
      );
    populate(fields ?? examples.packaging);
  } catch (error) {
    populate([]);
    status(error.message, true);
  }
}

function fail(message) {
  terminate();
  status(message + (metadata ? " Preview tags again to retry." : ""), true);
  byId("progress").scrollIntoView({ block: "nearest" });
}

function busy(message) {
  status(message);
  startActivity();
  for (const id of ["preview", "recent", "inspect"]) byId(id).disabled = true;
  timeout = setTimeout(
    () =>
      fail(
        "The trial timed out. Try a smaller release or use the local helper.",
      ),
    120000,
  );
}

function summary(data) {
  const { project, previous, candidate, tag } = data.manifest;
  const { required, tags, targets } = data.policy;
  const size =
    data.bytes < 1048576
      ? Math.ceil(data.bytes / 1024) + " KiB"
      : (data.bytes / 1048576).toFixed(1) + " MiB";
  put("release", project + " " + previous.version + " → " + candidate.version);
  put("count", previous.files.length + " → " + candidate.files.length);
  put("shared", data.shared);
  const skipped = previous.skipped.yanked + candidate.skipped.yanked;
  const filtered = previous.skipped.other_tags + candidate.skipped.other_tags;
  put(
    "scope",
    (tag
      ? "Filtered to " + tag + ". Excluded " + filtered + " other wheels."
      : "All available wheel tags.") +
      " Skipped " +
      skipped +
      " yanked wheels." +
      (targets.length ? "\nPython samples · " + targets.join(", ") : "") +
      (required.length
        ? "\nRequired in each candidate wheel\n" + required.join("\n")
        : "") +
      (tags.length
        ? "\nRequired in the candidate release\n" + tags.join("\n")
        : ""),
  );
  const changes = byId("changes");
  changes.replaceChildren();
  for (const name of ["removed", "added"]) {
    const tags = data[name];
    put(name, tags.length);
    byId(name).classList.toggle("active", Boolean(tags.length));
    for (const item of tags.slice(0, 12)) {
      const code = document.createElement("code"),
        label = document.createElement("span");
      label.textContent = name === "removed" ? "Removed" : "Added";
      if (name === "removed") label.className = "lost";
      code.append(label, item);
      changes.append(code);
    }
    if (tags.length > 12) {
      const button = document.createElement("button");
      button.className = "clear";
      button.textContent =
        "Show " + (tags.length - 12) + " more " + name + " tags";
      button.onclick = () => {
        const rest = document.createElement("code");
        rest.textContent = tags.slice(12).join(" · ");
        button.replaceWith(rest);
      };
      changes.append(button);
    }
  }
  put(
    "size",
    "Selected " +
      data.count +
      " wheels · " +
      size +
      ". " +
      (data.limit ||
        "This will download and verify each selected file from files.pythonhosted.org."),
  );
  byId("inspect").hidden = Boolean(data.limit);
  byId("overview").hidden = false;
  byId("release").focus();
}

function findings(result) {
  const { findings, gate } = result;
  const failed = findings.filter((f) => f.severity === "fail").length;
  const warnings = findings.length - failed;
  put(
    "verdict",
    (gate === "pass" ? "Passed" : "Blocked") +
      " · " +
      failed +
      " blocking · " +
      warnings +
      " warnings",
  );
  byId("verdict").classList.toggle("failed", gate === "fail");
  const scope = metadata.manifest.tag
    ? "Only wheels matching the selected tag were compared."
    : "All selected wheels were compared.";
  const coverage = result.matrix.pairs.length
    ? "Review the findings and keep your installation tests."
    : "No wheels shared a tag. Only coverage, required files and release versions were checked.";
  const python = result.matrix.pairs.length
    ? " Python samples · " + result.python_targets.join(", ") + "."
    : "";
  put("note", scope + python + " " + coverage);
  const list = byId("findings");
  list.replaceChildren();
  // Keep explicit requirements in view even for a release with many changes.
  const priority = (f) =>
    f.rule.startsWith("required-") ? 0 : f.severity === "fail" ? 1 : 2;
  const visible = [...findings].sort((a, b) => priority(a) - priority(b));
  for (const finding of visible.slice(0, 30)) {
    const details = document.createElement("details"),
      label = document.createElement("summary"),
      text = document.createElement("p");
    label.textContent =
      (finding.severity === "fail" ? "Blocking" : "Warning") +
      " · " +
      finding.rule +
      " · " +
      finding.subject;
    text.textContent = finding.detail;
    details.append(label, text);
    list.append(details);
  }
  if (findings.length > 30)
    list.append(
      "Showing 30 findings. Download the report for all " +
        findings.length +
        ".",
    );
  const { project, candidate, tag } = metadata.manifest;
  put(
    "ciScope",
    "Compare your next build against " +
      project +
      " " +
      candidate.version +
      " on PyPI." +
      (tag
        ? " Only the public baseline is filtered to " +
          tag +
          ". All local builds are checked."
        : ""),
  );
  offerStep((file) => publicActionStep(metadata, file), metadata.policy);
  put("trialFields", JSON.stringify(trialInputs(metadata), null, 2));
  byId("report").hidden = false;
  byId("verdict").focus();
}

byId("query").onsubmit = (event) => {
  event.preventDefault();
  const recent = event.submitter === byId("recent");
  if (recent && !byId("project").reportValidity()) return;
  previewButton = recent ? byId("recent") : byId("preview");
  invalidate();
  busy("Loading the wheel checker… The first run may take a moment.");
  try {
    const worker = new Worker(new URL("./trial-worker.mjs", import.meta.url), {
      type: "module",
    });
    job = worker;
    worker.onerror = () => {
      if (job === worker)
        fail("Could not run the browser worker. Try the local helper.");
    };
    worker.onmessage = ({ data }) => {
      if (job !== worker) return;
      if (data.progress) return status(data.progress);
      finish();
      status();
      if (data.error) return fail(data.error);
      if (data.preview) {
        metadata = data.preview;
        if (recent) {
          byId("before").value = metadata.manifest.previous.version;
          byId("after").value = metadata.manifest.candidate.version;
          highlightSelection();
        }
        summary(metadata);
        if (metadata.limit) terminate();
        return;
      }
      terminate();
      if (data.report.gate === "error") return fail(data.report.error);
      report = data.report;
      put(
        "size",
        "Checked " +
          metadata.count +
          " wheels against the PyPI file sizes and SHA-256 hashes.",
      );
      findings(report);
    };
    worker.postMessage({ inputs: values(), recent });
  } catch {
    fail("This browser could not start the trial. Try the local helper.");
  }
};

byId("inspect").onclick = () => {
  busy("Downloading the selected public wheels…");
  job.postMessage({ inspect: true });
};
byId("cancel").onclick = () => {
  invalidate();
  status("Cancelled. No comparison was saved.");
  previewButton.focus();
};
byId("query").oninput = invalidate;
for (const button of presets)
  button.onclick = () => populate(examples[button.dataset.pick]);
byId("share").onclick = async () => {
  const link = trialLink(metadata, location.href);
  const source = metadata;
  try {
    await navigator.clipboard.writeText(link.href);
    if (source === metadata)
      put(
        "shareStatus",
        "Copied a link to these inputs. Opening it does not contact PyPI.",
      );
  } catch {
    if (source === metadata)
      put("shareStatus", "Copy this link to the public inputs. " + link.href);
  }
};

function download(name, value) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([JSON.stringify(value, null, 2) + "\n"], {
      type: "application/json",
    }),
  );
  a.download = "wheelwitness-" + name + ".json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
byId("manifest").onclick = () => download("manifest", metadata.manifest);
byId("saveTrial").onclick = () => download("trial", trialInputs(metadata));
byId("download").onclick = () => download("report", report);
window.addEventListener("hashchange", fromLink);
window.addEventListener("pagehide", invalidate);
fromLink();
