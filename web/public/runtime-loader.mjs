import { loadPyodide } from "./runtime/pyodide.mjs";
import { initEngine } from "./engine.mjs";

async function loadArchive(name) {
  const response = await fetch("./runtime/" + name + ".zip");
  if (!response.ok) throw Error("Could not load the browser runtime.");
  return new Uint8Array(await response.arrayBuffer());
}

// Start the fixed, same-origin downloads together, only after an explicit
// comparison request. The local worker never needs the public registry helper.
export async function loadEngine({ publicTrial = false } = {}) {
  self.postMessage({ progress: "Starting Python in your browser…" });
  const [py, wheelwitness, packaging, trial] = await Promise.all([
    loadPyodide({ indexURL: new URL("./runtime/", import.meta.url).href }),
    loadArchive("wheelwitness"),
    loadArchive("packaging"),
    publicTrial ? loadArchive("trial") : undefined,
  ]);
  self.postMessage({ progress: "Preparing the wheel checker…" });
  const archives = { wheelwitness, packaging };
  const evaluate = await initEngine(py, (name) => archives[name]);
  return { py, evaluate, trial };
}
