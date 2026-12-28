// Map known runtime values to a closed palette. Keep the visible label on
// every status, including future values that have no colour assignment yet.
const tones = new Map();
for (const [tone, states] of [
  ["good", ["completed","succeeded","passed","approved","healthy","ok","resolved","recovered","enabled"]],
  ["blue", ["running","queued","leased","ready","started","accepted","dispatched","refreshing"]],
  ["amber", ["pending","waiting","awaiting_approval","paused","stale","expired","warning","degraded","disabled","missing"]],
  ["danger", ["failed","error","critical","unavailable","uncertain","needs_reconciliation","rejected","denied","revoked"]],
]) {
  for (const state of states) tones.set(state, tone);
}

export function tone(state) {
  return tones.get(state) || "neutral";
}

export function stateChip(state, label = state.replaceAll("_", " ")) {
  const chip = document.createElement("span");
  chip.className = "chip " + tone(state);
  chip.textContent = label;
  return chip;
}
