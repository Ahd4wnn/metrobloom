import { useEffect, useRef } from "react";
import { useNavigation, useRevalidator } from "react-router";

/** Runs `tell` the moment an order this person may see changes. All tabs of a browser share one connection. */
export function onLive(tell: () => void) {
  const tabs = new BroadcastChannel("live"), stop = new AbortController(); let stream: EventSource, again: ReturnType<typeof setTimeout>, close = () => {};
  tabs.onmessage = tell;
  const open = () => {
    stream = new EventSource("/api/v1/live"); stream.onmessage = () => { tabs.postMessage(0); tell(); };
    stream.onerror = () => { if (stream.readyState === EventSource.CLOSED) again = setTimeout(open, 5_000); }; // otherwise the browser connects again by itself
  };
  // A browser may grant the lock just after we stopped waiting for it.
  navigator.locks.request("live", { signal: stop.signal }, () => stop.signal.aborted ? undefined : new Promise<void>((free) => { open(); close = () => { stream.close(); free(); }; })).catch(() => {});
  return () => { stop.abort(); close(); clearTimeout(again); tabs.close(); };
}

/** Keeps the page's data live. It also asks every 30 seconds, in case the connection is gone. */
export function useLive(on = true) {
  const fresh = useRevalidator(), idle = useNavigation().state === "idle" && fresh.state === "idle", now = useRef({ idle, missed: false, load: fresh.revalidate });
  now.current.idle = idle; now.current.load = fresh.revalidate;
  // Loading again would throw away a load that is still running, so news waits until it is done. Otherwise a busy shop's page would never finish.
  function ask() { const n = now.current; if (n.idle) { n.idle = n.missed = false; n.load(); } else n.missed = true; }
  useEffect(() => { if (idle && now.current.missed) ask(); }); // after every render: a quick load can start and end within one
  useEffect(() => {
    if (!on) return;
    const look = () => { if (document.visibilityState === "visible") ask(); }, stop = onLive(ask), t = setInterval(look, 30_000); document.addEventListener("visibilitychange", look);
    return () => { stop(); clearInterval(t); document.removeEventListener("visibilitychange", look); };
  }, [on]);
}
