import { useEffect, useRef, useState } from "react";
import { Link, useLocation } from "react-router";
import { onLive } from "../lib/live";
import { send } from "../lib/send";
import { count } from "../lib/words";
import { Button } from "../ui";

type Waiting = { orders: { number: string; shop: string; plants: string }[]; refunds?: number; key: string | null };
const RING = 60_000, CHECK = 15_000, QUIET = 10 * 60_000;
const saved = () => { try { return JSON.parse(localStorage.quiet ?? "{}") as Record<string, number>; } catch { return {}; } };

/** Three rising bell notes, twice. */
function chime(sound: AudioContext) {
  for (const round of [0, 1]) for (const [i, hz] of [880, 1109, 1319].entries()) for (const [times, loud, long] of [[1, 0.3, 1.1], [2, 0.1, 0.6], [3, 0.04, 0.3]]) {
    const at = sound.currentTime + 0.02 + round * 1.1 + i * 0.17, note = sound.createOscillator(), volume = sound.createGain();
    note.frequency.value = hz * times; volume.gain.setValueAtTime(0, at); volume.gain.linearRampToValueAtTime(loud, at + 0.005); volume.gain.exponentialRampToValueAtTime(0.0001, at + long);
    note.connect(volume).connect(sound.destination); note.start(at); note.stop(at + long);
  }
}

/** Lets this browser get notifications while MetroBloom is closed. Returns what to tell the person, if anything. */
async function subscribe(key: string | null, ask: boolean): Promise<{ pushed: boolean; say?: string }> {
  if (!("serviceWorker" in navigator) || !("Notification" in window)) return { pushed: false, say: /iPhone|iPad|Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints ? "Sound is on while this page is open. For notifications too, press Share, then Add to Home Screen, and open MetroBloom from there." : "Sound is on while this page is open. This browser has no notifications." };
  if (ask && Notification.permission === "default") await Notification.requestPermission();
  if (Notification.permission !== "granted") return { pushed: false, say: "Sound is on while this page is open. For notifications too, allow them for this website in your browser's settings." };
  try {
    const worker = await navigator.serviceWorker.register("/sw.js").then(() => navigator.serviceWorker.ready), device = (await worker.pushManager.getSubscription()) ?? (await worker.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: key! }));
    await send("POST", "/alerts/devices", { endpoint: device.endpoint });
    return { pushed: true };
  } catch { return { pushed: false, say: "Sound and notifications are on while MetroBloom is open in this browser." }; }
}
/** Before logging out, so the next person on this device never gets this person's notifications. */
async function forget() {
  const device = await navigator.serviceWorker?.getRegistration().then((w) => w?.pushManager.getSubscription()).catch(() => null);
  if (device) await Promise.allSettled([send("DELETE", "/alerts/devices", { endpoint: device.endpoint }), device.unsubscribe()]);
}

/** Rings until every order this person may confirm has an answer. `on` is false for people who confirm nothing. */
export function useAlarm(on: boolean) {
  const [mode, setMode] = useState<"on" | "off" | "ask">(), [loud, setLoud] = useState<Waiting["orders"]>([]), [say, setSay] = useState<string>(), [blocked, setBlocked] = useState(false), [lost, setLost] = useState(0), [n, setN] = useState({ orders: 0, refunds: 0 });
  const { key: page } = useLocation(), sound = useRef<AudioContext>(null), clock = useRef<Worker>(null);
  const now = useRef({ known: null as string[] | null, key: null as string | null, pushed: false, leads: false });

  /** Live news calls this at once. The clock calls it when the next ring is due, and every 15 seconds in case the live connection is gone. */
  async function look() {
    try { answer(await send<Waiting>("GET", "/alerts")); setLost(0); } catch { setLost((n) => n + 1); }
    const left = Number(localStorage.rang ?? 0) + RING - Date.now(); clock.current?.postMessage(left > 0 ? Math.min(left, CHECK) : CHECK);
  }
  async function answer(found: Waiting) {
    const at = now.current, numbers = found.orders.map((o) => o.number), arrived = at.known ? found.orders.filter((o) => !at.known!.includes(o.number)) : [], quiet = saved();
    at.known = numbers; at.key = found.key; setN({ orders: numbers.length, refunds: found.refunds ?? 0 });
    const noisy = found.orders.filter((o) => !(quiet[o.number] > Date.now())); setLoud(noisy);
    if (localStorage.alarm !== "on") return;
    // A new order rings at once, unless a ring is still sounding. After that, once a minute.
    const since = Date.now() - Number(localStorage.rang ?? 0);
    if (noisy.length && since >= (arrived.length ? 3_000 : RING) && at.leads && sound.current?.state === "running") { localStorage.rang = Date.now(); chime(sound.current); }
    const worker = await navigator.serviceWorker?.getRegistration();
    if (!numbers.length) (await worker?.getNotifications({ tag: "orders" }))?.forEach((n) => n.close());
    else if (arrived.length && !at.pushed && document.hidden && Notification.permission === "granted") worker?.showNotification("New order to confirm", { body: `${arrived[0].number}, ${arrived[0].plants}`, tag: "orders", icon: "/icon-192.png" });
  }
  function wake() {
    const s = (sound.current ??= new AudioContext()), listen = () => setBlocked(s.state !== "running");
    s.onstatechange = () => { listen(); if (s.state === "running") look(); }; s.resume(); setTimeout(listen, 300);
    return s;
  }
  useEffect(() => { if (on) { setMode(localStorage.alarm ?? "ask"); look(); } }, [on, page]);
  useEffect(() => (on ? onLive(look) : undefined), [on]);
  useEffect(() => {
    if (!on || mode === undefined) return;
    // Browsers slow down the clock of a hidden tab, but not the clock of a worker.
    const ticks = (clock.current = new Worker(URL.createObjectURL(new Blob(["let t; onmessage = (e) => { clearTimeout(t); t = setTimeout(() => postMessage(0), e.data); }"])))); ticks.onmessage = () => look(); ticks.postMessage(CHECK);
    if (mode !== "on") return () => ticks.terminate();
    // One tab rings, however many are open.
    const stop = new AbortController(); let done = () => {};
    navigator.locks.request("alarm", { signal: stop.signal }, () => stop.signal.aborted ? undefined : new Promise<void>((free) => { now.current.leads = true; look(); done = () => { now.current.leads = false; free(); }; })).catch(() => {});
    wake(); const touch = () => { if (sound.current?.state !== "running") wake(); };
    addEventListener("pointerdown", touch); addEventListener("keydown", touch);
    look().then(() => subscribe(now.current.key, false)).then((r) => { now.current.pushed = r.pushed; });
    return () => { ticks.terminate(); stop.abort(); done(); removeEventListener("pointerdown", touch); removeEventListener("keydown", touch); };
  }, [on, mode]);

  const choose = (m: "on" | "off") => { localStorage.alarm = m; setMode(m); };
  async function turnOn() { localStorage.rang = Date.now(); chime(wake()); choose("on"); const r = await subscribe(now.current.key, true); now.current.pushed = r.pushed; setSay(r.say); } // the sound never waits for the notifications
  const turnOff = () => { choose("off"); setSay(undefined); forget(); };
  const hush = () => { localStorage.quiet = JSON.stringify({ ...Object.fromEntries(Object.entries(saved()).filter(([, t]) => t > Date.now())), ...Object.fromEntries(loud.map((o) => [o.number, Date.now() + QUIET])) }); setLoud([]); };

  const strip = !on ? null : mode === "ask" ? <Strip text="Hear a sound and get a notification when an order comes in."><Button onClick={() => choose("off")}>Not now</Button><Button onClick={turnOn}>Turn on</Button></Strip>
    : mode !== "on" ? null
    : lost > 2 ? <Strip text="No connection. New orders cannot ring until it is back." />
    : say ? <Strip text={say}><Button onClick={() => setSay(undefined)}>OK</Button></Strip>
    : blocked ? <Strip text="Press anywhere on this page to turn the sound back on." />
    : loud.length ? <Strip text={`${count(loud.length, "order is", "orders are")} waiting to be confirmed`} note={`${loud[0].number}, ${loud[0].plants}, ${loud[0].shop}`}><Button onClick={hush}>Quiet for 10 min</Button><Link className="btn" data-ui="button" to={`/staff/orders/${loud[0].number}`}><span>Open</span></Link></Strip> : null;
  const toggle = on && mode && mode !== "ask" && <button type="button" className="plain link" onClick={mode === "on" ? turnOff : turnOn}>{mode === "on" ? "Turn off order alerts" : "Turn on order alerts"}</button>;
  return { strip, toggle, forget, ...n };
}
const Strip = ({ text, note, children }: { text: string; note?: string; children?: React.ReactNode }) => <section className="ring" role="status" aria-label="Order alerts"><p className="b">{text}{note && <small>{note}</small>}</p>{children && <div className="ring-acts">{children}</div>}</section>;
