import { compareFiles } from "./engine.mjs";
import { loadEngine } from "./runtime-loader.mjs";

self.onmessage = async ({ data }) => {
  try {
    const { py, evaluate } = await loadEngine();
    self.postMessage({ progress: "Comparing wheels in your browser…" });
    const report = await compareFiles(py, evaluate, data);
    self.postMessage({ report });
  } catch (error) {
    const message =
      error.name === "Error" && !error.message.includes("Traceback")
        ? error.message
        : "Comparison failed. Check the original wheel files or try the CLI.";
    self.postMessage({ error: message });
  }
};
