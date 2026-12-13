import { loadPyodide } from "./runtime/pyodide.mjs";
import { initEngine, compareFiles } from "./engine.mjs";

self.onmessage = async ({ data }) => {
  try {
    const python = await loadPyodide({
      indexURL: new URL("./runtime/", import.meta.url).href,
    });
    const evaluate = await initEngine(python, async (name) => {
      const response = await fetch("./runtime/" + name + ".zip");
      if (!response.ok)
        throw Error("Could not load the local comparison runtime.");
      return new Uint8Array(await response.arrayBuffer());
    });
    self.postMessage({ ready: true });
    const report = await compareFiles(python, evaluate, data);
    self.postMessage({ report });
  } catch (error) {
    const message =
      error.name === "Error" && !error.message.includes("Traceback")
        ? error.message
        : "Comparison failed. Check the original wheel files or try the CLI.";
    self.postMessage({ error: message });
  }
};
