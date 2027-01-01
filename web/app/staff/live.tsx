import { useEffect } from "react";
import { useRevalidator } from "react-router";
import { load } from "../lib/load.server";
import { count, stamp, time } from "../lib/words";
import { Head, Icon } from "../ui";
import { Bars, Sum } from "./period";
import type { Route } from "./+types/live";

export type Numbers = {
  from: string; to: string; count: number; errors: number; average_ms: number; slowest_ms: number; routes: { route: string; count: number; average_ms: number; slowest_ms: number; errors: number }[]; new_crashes: number;
  unpaid_orders: number; failed_messages: number; waiting_messages: number; last_backup_at: string | null; backup_ok: boolean;
};
type Live = Numbers & { open_crashes: number; minutes: { at: string; count: number }[]; system: { minute: string; cpu: number; memory: number; disk: number; db_bytes: number } | null };
export const ms = (n: number) => (n < 1000 ? `${n} ms` : `${(n / 1000).toFixed(1)} s`);
export const meta = ({ loaderData: d }: Route.MetaArgs) => [{ title: `${d?.trouble.length ? `(${d.trouble.length}) ` : ""}Live | MetroBloom` }, { name: "robots", content: "noindex" }];
export async function loader({ request }: Route.LoaderArgs) {
  const n = await load<Live>(request, "/admin/live"), s = n.system, quiet = s ? Math.round((Date.now() - Date.parse(s.minute)) / 60_000) : null;
  const trouble: [string, string][] = [];
  if (n.open_crashes) trouble.push([`${count(n.open_crashes, "crash is", "crashes are")} not fixed yet`, "Open Crashes in the menu to see where."]);
  if (n.errors) trouble.push([`${count(n.errors, "request")} failed in the last hour`, "See which under Slowest parts of the website."]);
  if (!n.backup_ok) trouble.push([n.last_backup_at ? "The last backup is too old" : "There is no backup yet", n.last_backup_at ? `It ran ${stamp(n.last_backup_at)}. One should run every hour.` : "One should run every hour."]);
  if (quiet === null || quiet > 5) trouble.push(["The background worker is not running", "It sends messages, makes delivery times and checks payments."]);
  if (n.failed_messages) trouble.push([`${count(n.failed_messages, "message")} could not be sent`, "In the last hour. Check the SMS and WhatsApp accounts."]);
  if (n.waiting_messages > 20) trouble.push([`${count(n.waiting_messages, "message")} are waiting`, "They should leave within a minute."]);
  if (s && s.disk >= 85) trouble.push([`The disk is ${s.disk}% full`, "Make room before it stops the shop."]);
  if (s && s.memory >= 90) trouble.push([`Memory is ${s.memory}% used`, "The server may slow down."]);
  return { n, trouble };
}

export default function LivePage({ loaderData: { n, trouble } }: Route.ComponentProps) {
  const fresh = useRevalidator(), s = n.system;
  useEffect(() => { const t = setInterval(() => document.visibilityState === "visible" && fresh.revalidate(), 10_000); return () => clearInterval(t); }, []);
  return (
    <>
      <Head title="Live" note="How the website and the server are doing right now." />
      <section className={`panel status ${trouble.length ? "status-bad" : ""}`}><span className="job-icon"><Icon of={trouble.length ? "crashes" : "done"} /></span><div><h2 className="t24">{trouble.length ? `${count(trouble.length, "thing needs", "things need")} attention` : "Everything works"}</h2>
        {trouble.length > 0 && <ul className="alerts">{trouble.map(([what, then]) => <li key={what}><p className="b">{what}</p><p className="muted">{then}</p></li>)}</ul>}</div></section>
      <section className="panel">
        <h2 className="t24">{n.count.toLocaleString("en-IN")} {n.count === 1 ? "request" : "requests"} in the last hour</h2>
        <Bars every={15} bars={n.minutes.map((m, i) => ({ key: m.at, label: time(m.at), tip: `${m.count} at ${time(m.at)}`, value: m.count, on: i === n.minutes.length - 1 }))} />
      </section>
      <section className="panel"><h2 className="t24">Server</h2>{s ? <Sum items={[["Processor", `${s.cpu}%`], ["Memory", `${s.memory}%`], ["Disk", `${s.disk}%`], ["Database", `${Math.round(s.db_bytes / 1_000_000)} MB`]]} /> : <p className="muted">No numbers yet.</p>}</section>
      <section className="panel"><h2 className="t24">Speed and errors in the last hour</h2><Speed n={n} /></section>
      <Routes n={n} />
    </>
  );
}
export const Speed = ({ n }: { n: Numbers }) => <Sum items={[["Average answer", ms(n.average_ms)], ["Slowest answer", ms(n.slowest_ms)], ["Failed requests", n.errors], ["New crashes", n.new_crashes], ["Unpaid online orders", n.unpaid_orders], ["Failed messages", n.failed_messages]]} />;
export function Routes({ n }: { n: Numbers }) {
  return (
    <section className="panel"><details className="fold"><summary><h2 className="t24">Slowest parts of the website</h2></summary>
      {n.routes.length === 0 ? <p className="muted">Nobody used it in this time.</p> : (
        <table className="stack stack-routes"><thead><tr><th>Address</th><th className="r">Average</th><th className="r">Requests</th><th className="r">Slowest</th><th className="r">Failed</th></tr></thead>
          <tbody>{n.routes.map((r) => <tr key={r.route}><td className="b long">{r.route}</td><td className="r">{ms(r.average_ms)}<span className="unit"> on average</span></td><td className="r">{r.count}<span className="unit"> {r.count === 1 ? "request" : "requests"}</span></td><td className="r">{ms(r.slowest_ms)}<span className="unit"> at most</span></td><td className={`r ${r.errors ? "b" : ""}`}>{r.errors}<span className="unit"> failed</span></td></tr>)}</tbody></table>
      )}
    </details></section>
  );
}
