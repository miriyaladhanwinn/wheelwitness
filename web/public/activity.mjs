const activity = document.getElementById("activity");
const elapsed = document.getElementById("elapsed");
let interval;

// Keep the clock outside the polite status region so assistive technology
// announces changes of stage without reading out every second.
export function startActivity() {
  clearInterval(interval);
  const start = performance.now();
  const update = () => {
    elapsed.textContent =
      Math.floor((performance.now() - start) / 1000) + "s elapsed";
  };
  update();
  interval = setInterval(update, 1000);
  activity.hidden = false;
  activity.scrollIntoView({ block: "nearest" });
}

export function stopActivity() {
  clearInterval(interval);
  activity.hidden = true;
  elapsed.textContent = "";
}
