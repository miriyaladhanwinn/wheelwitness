import { argumentsFor } from "./engine.mjs";
import { actionStep } from "./action.mjs";

const byId = (id) => document.getElementById(id);
const element = (tag, text, style) => {
  const node = document.createElement(tag);
  if (style) node.className = style;
  node.textContent = text;
  return node;
};
const examples = {
  mlx: {
    name: "MLX",
    platform: "CPython 3.12 · macOS ARM64",
    doc: "public-releases",
    notes: [
      "The wheel kept its py.typed marker but lost eight type stubs. Type checkers could no longer see those interfaces.",
      "All eight stubs returned in 0.32.1. The same check now passes, with dependency changes still available for review.",
    ],
  },
  autobahn: {
    name: "Autobahn",
    platform: "Release matrix · Linux ARM64",
    doc: "autobahn-replay",
    notes: [
      "The standard CPython 3.12 wheel is present. The required 3.14 tag is missing because the free-threaded wheel uses a different ABI.",
      "Both required standard CPython tags are present. This comparison covers the manylinux ARM64 wheels against the same 25.12.2 baseline.",
      "Each release has five wheels. The 3.14 build changed from free-threaded to standard CPython. One wheel change removed two advertised tags.",
    ],
  },
  threewtoolkit: {
    name: "ThreeWToolkit",
    platform: "Required paths · Python 3",
    doc: "threewtoolkit-replay",
    notes: [
      "Both releases lack two report templates. A simple diff would pass. Requiring the HTML template and LaTeX theme catches the omission.",
    ],
  },
  hassette: {
    name: "Hassette",
    platform: "Generated assets · Python 3",
    doc: "hassette-replay",
    notes: [
      "Grouping 77 hashed asset replacements cuts 88 warnings to 12. The six cache module removals stay visible for review.",
    ],
  },
};

let data, current, job, timer, fetchController;
let route = "mlx";
let filter = "all",
  shown = 50;
let selected = { baseline: [], candidate: [] };
const caseButtons = document.querySelectorAll("[data-case]");
const filterButtons = document.querySelectorAll("[data-filter]");
const pressed = (button, active) =>
  button.setAttribute("aria-pressed", String(active));

function status(message = "", error = false) {
  byId("progress").dataset.error = error;
  byId("progress").textContent = message;
}

function stopWork() {
  fetchController?.abort();
  fetchController = undefined;
  clearTimeout(timer);
  job?.terminate();
  job = undefined;
  byId("compare").disabled = false;
  byId("demo").disabled = false;
}

function invalidate() {
  stopWork();
  current = undefined;
  byId("report").hidden = true;
  byId("rows").replaceChildren();
  byId("searchBox").value = "";
  byId("title").textContent = "";
  byId("ci").hidden = true;
  byId("ci").open = false;
  byId("snippet").textContent = "";
  byId("copied").textContent = "";
  byId("spoken").textContent = "";
  byId("coverage").hidden = true;
  byId("coverage").open = false;
  byId("coverageTitle").textContent = "";
  byId("tagsChanged").replaceChildren();
  status();
}

function renderRows() {
  const query = byId("searchBox").value.trim().toLowerCase();
  const matches = current.findings.filter(
    (item) =>
      (filter === "all" || item.severity === filter) &&
      (!query ||
        [item.rule, item.subject, item.detail].some((v) =>
          v.toLowerCase().includes(query),
        )),
  );
  const rows = byId("rows");
  rows.replaceChildren();
  for (const item of matches.slice(0, shown)) {
    const details = element("details", "", "finding");
    const summary = document.createElement("summary");
    const warning = item.severity === "warn";
    summary.append(
      element(
        "span",
        warning ? "Warning" : "Blocking",
        warning ? "pill warn" : "pill",
      ),
      element("code", item.rule),
      element("code", item.subject, "subject"),
    );
    details.append(summary, element("p", item.detail));
    rows.append(details);
  }
  if (!matches.length) {
    rows.append(
      element(
        "p",
        current.findings.length
          ? "No findings match these filters."
          : "No findings for this comparison.",
        "empty",
      ),
    );
  }
  byId("more").hidden = matches.length <= shown;
  byId("more").textContent =
    "Show " + Math.min(50, Math.max(0, matches.length - shown)) + " more";
  byId("caption").textContent =
    (!byId("localPanel").hidden
      ? "Compared in this browser."
      : "Saved CLI report from public wheels. No upstream endorsement implied.") +
    " Showing " +
    Math.min(matches.length, shown) +
    " of " +
    matches.length +
    " matching findings. Expand a row for details.";
  byId("spoken").textContent = matches.length + " matching findings.";
}

function showCoverage(matrix) {
  if (!matrix) return;
  byId("coverage").hidden = false;
  const count = (items, label) =>
    items.length + " " + label + (items.length === 1 ? "" : "s");
  byId("coverageTitle").textContent =
    "Wheel coverage · " +
    matrix.baseline_wheels.length +
    " → " +
    count(matrix.candidate_wheels, "wheel") +
    " · " +
    count(matrix.pairs, "matched pair") +
    " · " +
    count(matrix.removed_tags, "tag") +
    " removed · " +
    matrix.added_tags.length +
    " added";
  const container = byId("tagsChanged");
  if (!matrix.pairs.length) {
    container.append(
      element(
        "p",
        "No wheels share a tag. Only platform coverage and candidate requirements were checked.",
        "fine",
      ),
    );
  }
  for (const [name, tags, style] of [
    ["Removed", matrix.removed_tags, "missing"],
    ["Added", matrix.added_tags, "added"],
    ["Required", matrix.required_tags, ""],
  ]) {
    if (!tags.length) continue;
    const group = document.createElement("div");
    group.append(element("strong", name, style));
    for (const tag of tags.slice(0, 20)) group.append(element("code", tag));
    if (tags.length > 20)
      group.append(
        element("p", tags.length - 20 + " more in the JSON report.", "fine"),
      );
    container.append(group);
  }
}

function show(report, info = null, version = 0) {
  if (report.gate === "error") {
    status(report.error, true);
    return;
  }
  status();
  current = report;
  const local = info === null;
  const pass = report.gate === "pass";
  const strict = local && byId("strict").checked;
  const all = report.findings.length;
  const fail = report.findings.filter((f) => f.severity === "fail").length;
  const counts = { all, fail, warn: all - fail };
  byId("title").textContent =
    (info?.name ?? report.distribution) +
    " " +
    report.baseline +
    " → " +
    report.candidate;
  byId("platform").textContent = info
    ? "Saved report · " + info.platform
    : byId("matrix").checked
      ? "Local release matrix"
      : "Local wheel pair";
  byId("decision").textContent = pass ? "Passed" : "Blocked";
  byId("decision").dataset.pass = pass;
  byId("explanation").textContent =
    info?.notes[version] ??
    (strict
      ? "Strict mode counts every warning as blocking. Review the findings before publishing."
      : pass
        ? "The selected checks passed. Review any warnings and test installation and runtime behavior before release."
        : "Review the blocking findings below. Rebuild and compare again to check the fix.");
  byId("fails").textContent = strict ? all : fail;
  byId("warns").textContent = counts.warn;
  byId("warningLabel").textContent = strict ? "Incl. warnings" : "Warnings";
  byId("other").hidden = !info || info.notes.length < 2;
  byId("abi").hidden = local || route !== "autobahn" || version !== 1;
  showCoverage(report.matrix);
  byId("story").hidden = local;
  if (info) {
    const other = version === 1 ? 0 : 1;
    if (info.notes.length > 1) {
      byId("other").textContent =
        version === 2
          ? "Use 25.12.2 baseline"
          : (version ? "See earlier wheel" : "Check next release") +
            " · " +
            data[route][other].candidate;
      byId("other").onclick = () => {
        location.hash = route + (other ? "-next" : "");
      };
    }
    byId("story").href =
      route === "autobahn"
        ? "./wheel-tags.html"
        : "https://github.com/miriyaladhanwinn/wheelwitness/blob/v0.1.4/demo/" +
          info.doc +
          ".md";
  }
  for (const button of filterButtons) {
    const type = button.dataset.filter;
    const name =
      type === "all"
        ? "All"
        : type === "warn"
          ? "Warnings"
          : strict
            ? "Failures"
            : "Blocking";
    button.replaceChildren(name, element("span", counts[type]));
    pressed(button, type === "all");
  }
  shown = 50;
  filter = "all";
  byId("searchBox").value = "";
  renderRows();
  byId("report").hidden = false;
  byId("spoken").textContent =
    byId("title").textContent +
    ". " +
    byId("decision").textContent +
    ". " +
    byId("fails").textContent +
    " blocking. " +
    counts.warn +
    " warnings.";
  if (local) document.querySelector(".summary").focus();
}

function offerStep(config) {
  byId("ci").hidden = false;
  try {
    byId("snippet").textContent = actionStep(config);
    byId("copyStep").hidden = false;
  } catch (error) {
    byId("snippet").textContent = error.message;
    byId("copyStep").hidden = true;
  }
}

byId("copyStep").onclick = async () => {
  try {
    await navigator.clipboard.writeText(byId("snippet").textContent);
    byId("copied").textContent = "Step copied.";
  } catch {
    byId("copied").textContent = "Select the snippet and copy it manually.";
  }
};

function navigate() {
  invalidate();
  const slug = location.hash.slice(1);
  const key = slug === "autobahn-abi" ? "autobahn" : slug.replace(/-next$/, "");
  const local = slug === "local";
  const switchingPanels = byId("localPanel").hidden === local;
  if (!local) route = Object.hasOwn(examples, key) ? key : "mlx";
  pressed(byId("examplesTab"), !local);
  pressed(byId("localTab"), local);
  byId("localPanel").hidden = !local;
  byId("examples").hidden = local;
  // A previous long report can leave the file picker scrolled past its heading.
  if (switchingPanels) window.scrollTo(0, 0);
  if (local) return;
  for (const button of caseButtons)
    pressed(button, button.dataset.case === route);
  if (!data) return status("Loading saved examples…");
  if (data.error)
    return status(
      "Examples could not load. Refresh this page or try your own files.",
      true,
    );
  const index =
    slug === "autobahn-abi" && data[route].length === 3
      ? 2
      : slug === route + "-next" && data[route].length > 1
        ? 1
        : 0;
  show(data[route][index], examples[route], index);
}

byId("examplesTab").onclick = () => {
  location.hash = route;
};
byId("localTab").onclick = () => {
  location.hash = "local";
};
for (const button of caseButtons)
  button.onclick = () => {
    location.hash = button.dataset.case;
  };
window.addEventListener("hashchange", navigate);
for (const button of filterButtons) {
  button.onclick = () => {
    filter = button.dataset.filter;
    for (const other of filterButtons) pressed(other, other === button);
    shown = 50;
    renderRows();
  };
}
byId("searchBox").oninput = () => {
  shown = 50;
  renderRows();
};
byId("more").onclick = () => {
  shown += 50;
  renderRows();
};
byId("save").onclick = () => {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(current, null, 2) + "\n"], {
      type: "application/json",
    }),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download =
    "wheelwitness-" + (byId("localPanel").hidden ? route : "report") + ".json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};

function setFiles(side, files) {
  invalidate();
  selected[side] = Array.from(files);
  if (files.length > 1) byId("matrix").checked = true;
  const label = byId(side === "baseline" ? "oldName" : "newName");
  label.textContent =
    files.length > 1
      ? files.length + " wheels selected"
      : (files[0]?.name ??
        "Choose or drop the " +
          (side === "baseline" ? "previous" : "proposed") +
          " .whl");
  label.title = selected[side].map((f) => f.name).join("\n");
}

for (const [side, target] of [
  ["baseline", "oldDrop"],
  ["candidate", "newDrop"],
]) {
  const input = byId(side),
    drop = byId(target);
  input.onchange = () => setFiles(side, input.files);
  drop.ondragover = (e) => {
    e.preventDefault();
    drop.classList.add("over");
  };
  drop.ondragleave = () => drop.classList.remove("over");
  drop.ondrop = (e) => {
    e.preventDefault();
    drop.classList.remove("over");
    input.value = "";
    setFiles(side, e.dataTransfer.files);
  };
}
for (const id of ["matrix", "strict", "required", "targets", "tags"])
  byId(id).oninput = invalidate;

function clearFiles() {
  for (const side of ["baseline", "candidate"]) {
    byId(side).value = "";
    setFiles(side, []);
  }
  byId("matrix").checked = false;
}
byId("clear").onclick = clearFiles;
const terms = (id, separator) =>
  byId(id)
    .value.split(separator)
    .map((s) => s.trim())
    .filter(Boolean);

function compare() {
  invalidate();
  const config = {
    ...selected,
    matrix: byId("matrix").checked,
    strict: byId("strict").checked,
    required: terms("required", "\n"),
    tags: terms("tags", "\n"),
    targets: terms("targets", /\s+/),
  };
  try {
    argumentsFor(config);
    job = new Worker(new URL("./worker.mjs", import.meta.url), {
      type: "module",
    });
    byId("compare").disabled = true;
    byId("demo").disabled = true;
    status(
      "Loading the browser runtime… The first run downloads about 13 MiB.",
    );
    timer = setTimeout(() => {
      stopWork();
      status(
        "Comparison timed out. Try a smaller release or use the CLI.",
        true,
      );
    }, 120000);
    job.onmessage = ({ data }) => {
      if (data.ready) return status("Comparing wheels in your browser…");
      stopWork();
      if (data.error) status(data.error, true);
      else {
        show(data.report);
        if (data.report.gate !== "error") offerStep(config);
      }
    };
    job.onerror = () => {
      stopWork();
      status(
        "Could not start the browser engine. Check your connection and WebAssembly support or use the CLI.",
        true,
      );
    };
    job.postMessage(config);
  } catch (e) {
    stopWork();
    status(e.message, true);
  }
}
byId("compare").onclick = compare;
byId("demo").onclick = async () => {
  invalidate();
  const controller = new AbortController();
  fetchController = controller;
  byId("demo").disabled = true;
  status("Opening two small, synthetic wheels…");
  try {
    const files = await Promise.all(
      ["1.0", "1.1"].map(async (version) => {
        const filename = "demo-" + version + "-py3-none-any.whl";
        const response = await fetch("./sample/" + filename, {
          signal: controller.signal,
        });
        if (!response.ok) throw Error("Sample file unavailable.");
        return new File([await response.blob()], filename);
      }),
    );
    if (controller.signal.aborted) return;
    fetchController = undefined;
    clearFiles();
    byId("strict").checked = false;
    byId("required").value = byId("tags").value = "";
    byId("targets").value = "3.10 3.11";
    setFiles("baseline", [files[0]]);
    setFiles("candidate", [files[1]]);
    compare();
  } catch (error) {
    if (controller.signal.aborted) return;
    stopWork();
    status(
      "Could not load sample wheels. Check your connection and retry.",
      true,
    );
  }
};

navigate();
fetch("./examples.json")
  .then((response) => {
    if (!response.ok) throw Error("Examples unavailable");
    return response.json();
  })
  .then((reports) => {
    data = reports;
  })
  .catch(() => {
    data = { error: true };
  })
  .finally(() => {
    if (location.hash !== "#local") navigate();
  });
