import { Form, Link } from "react-router";
import { date as dayMonth, day, isoDay } from "../lib/words";
import { Button, Field, Tabs } from "../ui";

export type Kind = "day" | "week" | "month" | "custom";
export type Period = { kind: Kind; date: string; end?: string; before: string; after: string | null; title: string };
const KINDS: [Kind, string][] = [["day", "Day"], ["week", "Week"], ["month", "Month"], ["custom", "Dates"]];
const move = (date: string, days: number) => new Date(Date.parse(date) + days * 86400_000).toISOString().slice(0, 10);
const noon = (date: string) => `${date}T12:00:00+05:30`;

/** The day, week, month or own dates in the address, or today. Weeks start on Monday, like the reports. */
export function periodOf(request: Request): Period {
  const at = new URL(request.url).searchParams, today = isoDay(Date.now()), real = (d: string | null) => (d && /^20\d\d-\d\d-\d\d$/.test(d) && Date.parse(d) && d <= today ? d : null);
  const kind = KINDS.find(([k]) => k === at.get("kind"))?.[0] ?? "day", date = real(at.get("date")) ?? today;
  if (kind === "day") return { kind, date, before: move(date, -1), after: date < today ? move(date, 1) : null, title: day(noon(date)) };
  if (kind === "custom") { // the dates in either order, and at most a year
    const [a, end] = [date, real(at.get("end")) ?? today].sort(), start = a < move(end, -366) ? move(end, -366) : a, year = (d: string) => (start.slice(0, 4) === end.slice(0, 4) ? "" : ` ${d.slice(0, 4)}`);
    return { kind, date: start, end, before: "", after: null, title: `${dayMonth(noon(start))}${year(start)} to ${dayMonth(noon(end))}${year(end)}` };
  }
  if (kind === "week") {
    const first = move(date, -((new Date(date).getUTCDay() + 6) % 7)), next = move(first, 7);
    return { kind, date, before: move(first, -7), after: next <= today ? next : null, title: `${dayMonth(noon(first))} to ${dayMonth(noon(move(first, 6)))}` };
  }
  const first = `${date.slice(0, 7)}-01`, next = `${move(first, 31).slice(0, 7)}-01`;
  return { kind, date, before: `${move(first, -1).slice(0, 7)}-01`, after: next <= today ? next : null, title: `${dayMonth(noon(first)).slice(2)} ${date.slice(0, 4)}` };
}
export const periodQuery = (p: Period, shop?: number | null) => new URLSearchParams({ kind: p.kind, date: p.date, ...(p.kind === "custom" && p.end && { end: p.end }), ...(shop && { shop: String(shop) }) }).toString();

export function PeriodPicker({ p, shop, dates }: { p: Period; shop?: number | null; dates?: boolean }) {
  const to = (kind: Kind, date: string) => `?${periodQuery({ ...p, kind, date }, shop)}`, today = isoDay(Date.now()), own = p.kind === "custom";
  return (
    <>
      <Tabs label="Period" at={KINDS.find(([k]) => k === p.kind)![1]} items={KINDS.filter(([k]) => dates || k !== "custom").map(([k, name]) => [name, k === "custom" ? `?${periodQuery({ ...p, kind: k, date: move(today, -29), end: today }, shop)}` : to(k, p.end ?? p.date)])} />
      <div className="when">{own ? <span /> : <Link className="link" to={to(p.kind, p.before)}>Earlier</Link>}<h2 className="b">{p.title}</h2>{p.after ? <Link className="link" to={to(p.kind, p.after)}>Later</Link> : <span />}</div>
      {own && <Form className="dates" key={`${p.date}${p.end}`}><input type="hidden" name="kind" value="custom" />{shop && <input type="hidden" name="shop" value={shop} />}<Field label="From" name="date" type="date" max={today} defaultValue={p.date} required /><Field label="To" name="end" type="date" max={today} defaultValue={p.end} required /><Button type="submit">Show</Button></Form>}
    </>
  );
}

export type Bar = { key: string; label: string; tip: string; value: number; on?: boolean };
/** One bar for each moment. Orange marks what the page is about. `only` keeps that bar's number in view, and `values` keeps them all. */
export function Bars({ bars, every = 1, only = false, values = false }: { bars: Bar[]; every?: number; only?: boolean; values?: boolean }) {
  const most = Math.max(1, ...bars.map((b) => b.value)), edge = bars.length / 6, n = { "--n": bars.length } as React.CSSProperties;
  return (
    <>
      <div className={`bars${values ? " bars-values" : ""}`} aria-hidden="true" data-ui="chart" style={n}>{bars.map((b, i) => <div key={b.key} className={`bar${b.on ? (only ? " bar-now bar-on" : " bar-on") : ""}${i < edge ? " bar-first" : i >= bars.length - edge ? " bar-last" : ""}`} style={{ "--v": (b.value / most) * 100 } as React.CSSProperties}><i /><span className="tip num">{b.tip}</span></div>)}</div>
      <div className={`axis${every > 1 ? " axis-few" : ""}`} aria-hidden="true" style={n}>{bars.map((b, i) => <span key={b.key}>{(bars.length - 1 - i) % every === 0 && b.label}</span>)}</div>
    </>
  );
}
/** Numbers side by side, each under its name. */
export function Sum({ items, big }: { items: [string, React.ReactNode][]; big?: boolean }) {
  return <dl className={`sum${big ? " sum-big" : ""}`} style={{ "--n": items.length } as React.CSSProperties}>{items.map(([name, value]) => <div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}</dl>;
}
