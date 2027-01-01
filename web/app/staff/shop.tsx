import { useState } from "react";
import { data, useNavigate } from "react-router";
import { load } from "../lib/load.server";
import { Problem, send, useAction } from "../lib/send";
import type { Shop } from "../lib/types";
import { count } from "../lib/words";
import { Button, Field, Head, Select, Trouble } from "../ui";
import type { Route } from "./+types/shop";

type Template = { weekday: number; starts: string; ends: string; capacity: number };
type Window = { starts: string; ends: string; capacity: string; days: number[] };
const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"], ALL = [0, 1, 2, 3, 4, 5, 6];
export const meta = ({ loaderData }: Route.MetaArgs) => [{ title: `${loaderData?.shop?.name ?? "New shop"} | MetroBloom` }, { name: "robots", content: "noindex" }];
export async function loader({ request, params }: Route.LoaderArgs) {
  if (params.id === "new") return { shop: null, slots: [] as Template[] };
  const shop = (await load<Shop[]>(request, "/shops")).find((s) => String(s.id) === params.id);
  if (!shop) throw data("", { status: 404 });
  return { shop, slots: (await load<{ slots: Template[] }>(request, `/shops/${shop.id}/slot-templates`)).slots };
}

export default function Page({ loaderData: { shop, slots } }: Route.ComponentProps) {
  return (
    <div className="column-form" key={shop?.id ?? "new"}>
      <Head title={shop?.name ?? "New shop"} back={["Shops", "/staff/shops"]} note={shop ? "Its details, where it delivers, and when." : "Save it first. Then you add its pincodes and delivery times."} />
      <Details shop={shop} />
      {shop && <><Pincodes shop={shop} /><Times shop={shop} slots={slots} /></>}
    </div>
  );
}

function Details({ shop }: { shop: Shop | null }) {
  const [week, setWeek] = useState(() => ALL.map((d) => { const h = shop ? shop.hours[d] : ["09:00", "19:00"]; return { open: !!h, from: h?.[0] ?? "09:00", to: h?.[1] ?? "19:00" }; }));
  const { run, busy, problem, clear } = useAction(), [saved, setSaved] = useState(false), navigate = useNavigate();
  const set = (d: number, to: Partial<(typeof week)[0]>) => setWeek(week.map((w, i) => (i === d ? { ...w, ...to } : w)));
  return (
    <form className="panel ask" onChange={() => { setSaved(false); clear(); }} onSubmit={(e) => {
      e.preventDefault(); const f = Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>;
      const body = { name: f.name, address: f.address, city: f.city, phone: f.phone, active: f.active === "yes", hours: Object.fromEntries(week.flatMap((w, d) => (w.open ? [[d, [w.from, w.to]]] : []))) };
      run(async () => { const s = await send<Shop>(shop ? "PUT" : "POST", shop ? `/shops/${shop.id}` : "/shops", body); if (shop) setSaved(true); else navigate(`/staff/shops/${s.id}`, { replace: true }); });
    }}>
      <Field label="Name" name="name" defaultValue={shop?.name} required maxLength={60} error={problem?.code === "name_taken" ? problem.message : undefined} />
      <Field label="Address" name="address" defaultValue={shop?.address} required maxLength={200} />
      <div className="two"><Field label="City" name="city" defaultValue={shop?.city ?? "Bangalore"} required maxLength={40} /><Field label="Phone (optional)" name="phone" type="tel" defaultValue={shop?.phone} maxLength={20} /></div>
      <Select label="Customers" name="active" defaultValue={shop?.active === false ? "no" : "yes"}><option value="yes">Can order from this shop</option><option value="no">Cannot order, it is closed</option></Select>
      <fieldset className="week"><legend>Opening hours</legend>
        {week.map((w, d) => (
          <div key={d} className="week-day"><label className="tick"><input type="checkbox" checked={w.open} onChange={() => set(d, { open: !w.open })} />{DAYS[d]}</label>
            {w.open ? <><input type="time" aria-label={`${DAYS[d]}, opens`} value={w.from} onChange={(e) => set(d, { from: e.target.value })} required /><input type="time" aria-label={`${DAYS[d]}, closes`} value={w.to} onChange={(e) => set(d, { to: e.target.value })} required /></> : <span className="muted">Closed</span>}</div>
        ))}
      </fieldset>
      {problem?.code !== "name_taken" && <Trouble of={problem} />}
      <Button kind="primary" type="submit" busy={busy}>{shop ? "Save shop" : "Add shop"}</Button>
      {saved && <p className="muted note" role="status">Saved.</p>}
    </form>
  );
}

function Pincodes({ shop }: { shop: Shop }) {
  const [text, setText] = useState(shop.pincodes.join(", ")), { run, busy, problem, clear } = useAction(), [saved, setSaved] = useState(""), codes = [...new Set(text.split(/[\s,;]+/).filter(Boolean))];
  return (
    <form className="panel ask" onSubmit={(e) => { e.preventDefault(); run(async () => {
      const wrong = codes.filter((c) => !/^[1-9]\d{5}$/.test(c));
      if (wrong.length) throw new Problem(0, "bad_pincode", `${wrong.slice(0, 3).join(", ")} ${wrong.length === 1 ? "is" : "are"} not a pincode. A pincode has 6 digits.`);
      const r = await send<{ codes: string[] }>("PUT", `/shops/${shop.id}/pincodes`, { codes }); setText(r.codes.join(", ")); setSaved(`Saved. ${shop.name} now delivers to ${count(r.codes.length, "pincode")}.`);
    }); }}>
      <h2 className="t24">Where it delivers</h2>
      <div className="field" data-ui="field"><label htmlFor="codes">Pincodes, with a comma between them</label><textarea id="codes" rows={4} inputMode="numeric" value={text} onChange={(e) => { setText(e.target.value); setSaved(""); clear(); }} /><p className="muted">{count(codes.length, "pincode")}</p></div>
      <Trouble of={problem} /><Button type="submit" busy={busy}>Save pincodes</Button>{saved && <p className="muted note" role="status">{saved}</p>}
    </form>
  );
}

/** The week is stored as one row per day and time. People think of it as a time and the days it runs, so it is shown that way. */
function group(slots: Template[]) {
  const out = new Map<string, Window>();
  for (const s of slots) { const k = `${s.starts}${s.ends}${s.capacity}`, w = out.get(k) ?? { starts: s.starts.slice(0, 5), ends: s.ends.slice(0, 5), capacity: String(s.capacity), days: [] }; w.days.push(s.weekday); out.set(k, w); }
  return [...out.values()].sort((a, b) => a.starts.localeCompare(b.starts));
}
function Times({ shop, slots }: { shop: Shop; slots: Template[] }) {
  const [rows, setRows] = useState(() => group(slots)), { run, busy, problem, clear } = useAction(), [saved, setSaved] = useState(false);
  const change = (to: Window[]) => { setRows(to); setSaved(false); clear(); }, set = (i: number, to: Partial<Window>) => change(rows.map((r, n) => (n === i ? { ...r, ...to } : r)));
  return (
    <form className="panel ask" onSubmit={(e) => { e.preventDefault(); run(async () => {
      if (rows.some((r) => !r.days.length)) throw new Problem(0, "no_days", "Choose at least one day for every delivery time.");
      await send("PUT", `/shops/${shop.id}/slot-templates`, { slots: rows.flatMap((r) => r.days.map((weekday) => ({ weekday, starts: r.starts, ends: r.ends, capacity: Number(r.capacity) }))) }); setSaved(true);
    }); }}>
      <h2 className="t24">Delivery times</h2>
      <p className="muted note">Your staff pick one of these, 24 to 72 hours ahead, when they confirm an order. Orders already confirmed keep their time.</p>
      {rows.length === 0 && <p className="empty">Customers cannot order until you add a time.</p>}
      {rows.map((r, i) => (
        <fieldset className="slot" key={i}><legend className="sr">Delivery time {i + 1}</legend>
          <div className="size"><Field label="From" name="starts" id={`starts-${i}`} type="time" value={r.starts} onChange={(e) => set(i, { starts: e.target.value })} required /><Field label="To" name="ends" id={`ends-${i}`} type="time" value={r.ends} onChange={(e) => set(i, { ends: e.target.value })} required /><Field label="Most orders" name="capacity" id={`capacity-${i}`} type="number" min={1} max={500} value={r.capacity} onChange={(e) => set(i, { capacity: e.target.value })} required /><Button aria-label={`Remove delivery time ${i + 1}`} onClick={() => change(rows.filter((_, n) => n !== i))}>Remove</Button></div>
          <div className="days">{ALL.map((d) => <label key={d} data-ui="choice"><input type="checkbox" checked={r.days.includes(d)} aria-label={DAYS[d]} onChange={() => set(i, { days: r.days.includes(d) ? r.days.filter((x) => x !== d) : [...r.days, d] })} /><span>{DAYS[d].slice(0, 3)}</span></label>)}</div>
        </fieldset>
      ))}
      <Trouble of={problem} />
      <div className="pair"><Button onClick={() => change([...rows, { starts: rows.at(-1)?.ends ?? "09:00", ends: "", capacity: "10", days: ALL }])}>Add a time</Button><Button type="submit" busy={busy}>Save times</Button></div>
      {saved && <p className="muted note" role="status">Saved. New orders use these times now.</p>}
    </form>
  );
}
