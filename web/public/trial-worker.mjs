import { loadEngine } from "./runtime-loader.mjs";
import { initTrial, lookup, inspect } from "./trial.mjs";

let py, evaluate, preview;
self.onmessage = async ({ data }) => {
  try {
    if (data.inputs) {
      const runtime = await loadEngine({ publicTrial: true });
      ({ py, evaluate } = runtime);
      const request = await initTrial(py, runtime.trial);
      self.postMessage({ progress: "Checking the two public PyPI releases…" });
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
