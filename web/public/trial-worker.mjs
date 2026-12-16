import { loadEngine } from "./runtime-loader.mjs";
import { initTrial, lookup, inspect, recentInputs } from "./trial.mjs";

let py, evaluate, preview;
self.onmessage = async ({ data }) => {
  try {
    if (data.inputs) {
      const runtime = await loadEngine({ publicTrial: true });
      ({ py, evaluate } = runtime);
      const bridge = await initTrial(py, runtime.trial);
      let inputs = data.inputs;
      if (data.recent) {
        self.postMessage({
          progress: "Finding the two highest stable wheel versions on PyPI…",
        });
        inputs = await recentInputs(bridge, inputs);
      }
      self.postMessage({ progress: "Checking the two public PyPI releases…" });
      preview = await lookup(bridge, inputs);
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
