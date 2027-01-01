import { report } from "./crash";
import { useEffect, useRef, useState } from "react";

export class Problem extends Error {
  constructor(public status: number, public code: string, message: string, public extra: Record<string, any> = {}) { super(message); }
}

/** Asks the API to do something from the browser. A `body` of FormData sends a file. */
export async function send<T = any>(method: string, path: string, body?: unknown, headers: Record<string, string> = {}): Promise<T> {
  const file = body instanceof FormData;
  let r: Response;
  try {
    r = await fetch(`/api/v1${path}`, { method, headers: file || body === undefined ? headers : { "Content-Type": "application/json", ...headers }, body: file ? body : body === undefined ? undefined : JSON.stringify(body) });
  } catch { throw new Problem(0, "offline", "No connection. Please check your internet and try again."); }
  if (r.ok) return r.json();
  const { code = "server_error", message = "Something went wrong. Please try again.", ...extra } = (await r.json().catch(() => null))?.detail ?? {};
  if (r.status === 401 && location.pathname !== "/login") location.assign(`/login?next=${encodeURIComponent(location.pathname + location.search)}`);
  throw new Problem(r.status, code, message, extra);
}

/** Runs one action at a time, and keeps what went wrong for the page to show. */
export function useAction() {
  const [busy, setBusy] = useState(false), [problem, setProblem] = useState<Problem | null>(null), running = useRef(false);
  async function run<T>(work: () => Promise<T>): Promise<T | undefined> {
    if (running.current) return;
    running.current = true; setBusy(true); setProblem(null);
    try { return await work(); }
    catch (e) { setProblem(e instanceof Problem ? e : new Problem(0, "bug", "Something went wrong. Please try again.")); if (!(e instanceof Problem)) { console.error(e); report(e); } }
    finally { running.current = false; setBusy(false); }
  }
  return { run, busy, problem, clear: () => setProblem(null) };
}

/** Asks again whenever `key` changes. Only the newest answer counts, and the last good one stays until then. */
export function useAnswer<T>(key: string, ask: (() => Promise<T>) | null) {
  const [got, setGot] = useState<{ key: string; value?: T; problem?: Problem }>({ key: "" });
  useEffect(() => {
    if (!ask) return;
    let newest = true;
    ask().then((value) => newest && setGot({ key, value }), (e) => newest && setGot({ key, problem: e instanceof Problem ? e : new Problem(0, "bug", "Something went wrong. Please try again.") }));
    return () => { newest = false; };
  }, [key]);
  return { ...got, fresh: got.key === key };
}
