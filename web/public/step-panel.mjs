import { projectPolicy } from "./action.mjs";

const byId = (id) => document.getElementById(id);
const toggle = byId("useConfig");
let revision = 0;

function resetMessages() {
  ++revision;
  byId("copied").textContent = "";
  byId("policyCopied").textContent = "";
}

// An unfinished clipboard write must not announce success on a new result.
function copy(button, source, status, title) {
  byId(button).onclick = async () => {
    const current = revision;
    const value = byId(source).textContent;
    if (!value) return;
    let message;
    try {
      await navigator.clipboard.writeText(value);
      message = title + " copied.";
    } catch {
      message = "Select the text and copy it manually.";
    }
    if (current === revision) byId(status).textContent = message;
  };
}

copy("copyStep", "snippet", "copied", "Action step");
copy("copyPolicy", "toml", "policyCopied", "Policy");

export function clearStep() {
  resetMessages();
  byId("ci").hidden = true;
  byId("ci").open = false;
  toggle.onchange = null;
  toggle.checked = false;
  byId("configChoice").hidden = true;
  byId("sharedPolicy").hidden = true;
  byId("toml").textContent = "";
  byId("snippet").textContent = "";
  byId("copyStep").hidden = true;
}

export function offerStep(makeStep, policy) {
  clearStep();
  byId("ci").hidden = false;
  try {
    const inline = makeStep(false);
    const toml = projectPolicy(policy);
    const file = toml ? makeStep(true) : "";
    byId("configChoice").hidden = !toml;
    byId("copyStep").hidden = false;
    byId("snippet").textContent = inline;
    if (!toml) return;
    toggle.onchange = () => {
      resetMessages();
      byId("sharedPolicy").hidden = !toggle.checked;
      byId("toml").textContent = toggle.checked ? toml : "";
      byId("snippet").textContent = toggle.checked ? file : inline;
    };
  } catch (error) {
    byId("snippet").textContent = error.message;
  }
}
