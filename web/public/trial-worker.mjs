import { loadPyodide } from "./runtime/pyodide.mjs";
import { initEngine } from "./engine.mjs";
import { initTrial, lookup, inspect } from "./trial.mjs";

async function loadArchive(name) {
  const response = await fetch("./runtime/" + name + ".zip");
  if (!response.ok) throw Error("Could not load the browser runtime.");
  return new Uint8Array(await response.arrayBuffer());
}

let py, evaluate, preview;
self.onmessage = async ({ data }) => {
  try {
    if (data.inputs) {
      py = await loadPyodide({
        indexURL: new URL("./runtime/", import.meta.url).href,
      });
      evaluate = await initEngine(py, loadArchive);
      const request = await initTrial(py, await loadArchive("trial"));
      preview = await lookup(request, data.inputs);
      self.postMessage({ preview });
    } else if (data.inspect && preview) {
      const report = await inspect(py, evaluate, preview, (count, total) =>
        self.postMessage({
          progress: "Verified " + count + " of " + total + " wheels…",
        }),
      );
      self.postMessage({ report });
    }
  } catch (error) {
    const message =
      error.name === "Error" && !error.message.includes("Traceback")
        ? error.message
        : "Could not finish the public trial. Check your connection, browser support and package versions, or use the local helper.";
    self.postMessage({ error: message });
  }
};
