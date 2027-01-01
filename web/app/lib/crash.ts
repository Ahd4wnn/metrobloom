const sent = new Set<string>();

/** Tells the developers about a mistake in our own code. Never about a lost connection, and never twice from one page. */
export function report(e: unknown) {
  const err = e instanceof Error ? e : new Error(String(e)), title = `${err.name}: ${err.message}`, stack = err.stack ?? "";
  const expected = ("status" in err && "code" in err) || err.name === "AbortError" || !navigator.onLine || /Failed to fetch|Load failed|NetworkError|Unexpected Server Error/.test(err.message) || stack.includes("-extension://");
  if (expected || sent.has(title) || sent.size >= 5) return;
  sent.add(title);
  fetch("/api/v1/crashes", { method: "POST", keepalive: true, headers: { "Content-Type": "application/json" }, body: JSON.stringify({ source: "browser", title: title.slice(0, 2000), place: location.pathname, detail: stack.replace(title, "").slice(0, 8000) }) }).catch(() => {});
}
export function watch() {
  addEventListener("error", (e) => { if (e.error) report(e.error); });
  addEventListener("unhandledrejection", (e) => report(e.reason));
}
