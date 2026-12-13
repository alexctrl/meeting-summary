// FR-12 / ADR-005: each open page holds one SSE connection; when the page closes the
// connection closes and the backend shuts down after a short grace period (reloads survive).

let started = false;

export function startSession() {
  if (started) return;
  started = true;
  const clientId = crypto.randomUUID();
  // EventSource reconnects automatically if the connection drops.
  const es = new EventSource(`/api/session/stream?client_id=${clientId}`);
  window.addEventListener("pagehide", () => es.close());
}

/** FR-12 AC3: confirm before closing while something is processing. */
let busy = false;
export function setBusy(value: boolean) {
  busy = value;
}
window.addEventListener("beforeunload", (e) => {
  if (busy) {
    e.preventDefault();
    e.returnValue = "";
  }
});
