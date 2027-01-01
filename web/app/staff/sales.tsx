import { useNavigate } from "react-router";
import { load } from "../lib/load.server";
import { rupees } from "../lib/money";
import type { Shop } from "../lib/types";
import { count, day, isoDay } from "../lib/words";
import { Head, Price, Select } from "../ui";
import { gap } from "./cash";
import { Bars, periodOf, PeriodPicker, periodQuery } from "./period";
import type { Route } from "./+types/sales";

export type Report = {
  from: string; to: string; orders: number; delivered: number; sales_paise: number; average_paise: number; razorpay_paise: number; cash_paise: number; refunds_paise: number; fees_paise: number; net_paise: number;
  cash_waiting_paise: number; cash_difference_paise: number; rejected: number; cancelled: number; failed: number;
  best_sellers: { name: string; qty: number; paise: number }[]; shops: { id: number; name: string; delivered: number; sales_paise: number; on_time: number }[];
  riders: { id: number; name: string; delivered: number; on_time: number; failed: number }[]; days: { day: string; sales_paise: number }[];
};
export const meta = () => [{ title: "Reports | MetroBloom" }, { name: "robots", content: "noindex" }];
export async function loader({ request }: Route.LoaderArgs) {
  const p = periodOf(request), shop = Number(new URL(request.url).searchParams.get("shop")) || null, q = periodQuery(p, shop);
  const [r, shops] = await Promise.all([load<Report>(request, `/reports/sales?${q}`), load<Shop[]>(request, "/shops")]);
  return { p, shop, q, r, shops };
}

export default function Sales({ loaderData: { p, shop, q, r, shops } }: Route.ComponentProps) {
  const navigate = useNavigate(), from = isoDay(r.from), to = isoDay(new Date(r.to).getTime() - 1), name = (d: string) => day(`${d}T12:00:00+05:30`);
  // more than two months of days cannot be read on a phone, so those are added up by month
  const byMonth = r.days.length > 62, sums = new Map<string, number>();
  for (const d of r.days) if (!byMonth || d.day >= from) sums.set(byMonth ? d.day.slice(0, 7) : d.day, (sums.get(byMonth ? d.day.slice(0, 7) : d.day) ?? 0) + d.sales_paise);
  const spans = [...sums].map(([key, paise]) => { const month = byMonth ? new Date(`${key}-01`).toLocaleDateString("en-IN", { month: "long", timeZone: "UTC" }) : ""; return { key, paise, name: byMonth ? `${month} ${key.slice(0, 4)}` : name(key), label: byMonth ? month.slice(0, 3) : String(Number(key.slice(8))), on: byMonth || (key >= from && key <= to) }; });
  return (
    <>
      <Head title="Reports" note="Choose a day, week, month or your own dates.">{shops.length > 1 && <Select label="Shop" name="shop" value={shop ?? ""} onChange={(e) => navigate(`?${periodQuery(p, Number(e.target.value))}`)}><option value="">All shops</option>{shops.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</Select>}</Head>
      <section className="panel"><PeriodPicker dates p={p} shop={shop} />
        <div className="figure-box"><p className="muted">Sales</p><p className="t56 figure num"><Price paise={r.sales_paise} /></p>
        <p className="muted">{r.delivered ? `${count(r.delivered, "order")} delivered, ${rupees(r.average_paise)} on average` : "Nothing delivered yet"}</p></div></section>
      <section className="panel">
        <h2 className="t24">Sales by {byMonth ? "month" : "day"}</h2>
        <Bars only={p.kind === "day"} every={spans.length > 31 ? 10 : spans.length > 14 ? 5 : 1} bars={spans.map((s) => ({ ...s, tip: rupees(s.paise), value: s.paise }))} />
        <details><summary>Show as a table</summary><table><thead><tr><th>{byMonth ? "Month" : "Day"}</th><th className="r">Sales</th></tr></thead><tbody>{spans.map((s) => <tr key={s.key}><td>{s.name}</td><td className="r"><Price paise={s.paise} /></td></tr>)}</tbody></table></details>
      </section>
      <div className="halves">
        <section className="panel"><h2 className="t24">Money</h2>
          <dl className="bill">{[["Paid online", rupees(r.razorpay_paise)], ["Paid in cash", `+ ${rupees(r.cash_paise)}`], ["Refunds", `− ${rupees(r.refunds_paise)}`], ["Razorpay fees", `− ${rupees(r.fees_paise)}`]].map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}<div className="bill-total"><dt>What is left</dt><dd>{rupees(r.net_paise)}</dd></div></dl>
          {r.cash_difference_paise !== 0 && <p className="muted">Cash handed over was {gap(r.cash_difference_paise)}.</p>}</section>
        <section className="panel"><h2 className="t24">Orders</h2><dl className="bill">{([["Placed", r.orders], ["Delivered", r.delivered], ["Not delivered", r.failed], ["Rejected by the shop", r.rejected], ["Cancelled", r.cancelled]] as const).map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl></section>
      </div>
      <div className={r.riders.length ? "halves" : undefined}><section className="panel">
        <h2 className="t24">Shops</h2>
        <table><thead><tr><th>Shop</th><th className="r">On time</th><th className="r">Sales</th></tr></thead><tbody>{r.shops.map((s) => <tr key={s.id}><td className="b">{s.name}</td><td className="r">{s.delivered ? `${s.on_time} of ${s.delivered}` : "None"}</td><td className="r"><Price paise={s.sales_paise} /></td></tr>)}</tbody></table>
      </section>
      {r.riders.length > 0 && <section className="panel">
        <h2 className="t24">Delivery people</h2>
        <table><thead><tr><th>Name</th><th className="r">On time</th><th className="r">Not delivered</th></tr></thead><tbody>{r.riders.map((s) => <tr key={s.id}><td className="b">{s.name}</td><td className="r">{s.delivered ? `${s.on_time} of ${s.delivered}` : "None"}</td><td className="r">{s.failed}</td></tr>)}</tbody></table>
      </section>}</div>
      {r.best_sellers.length > 0 && <section className="panel">
        <h2 className="t24">Best sellers</h2>
        <table><thead><tr><th>Plant</th><th className="r">Sold</th><th className="r">Sales</th></tr></thead><tbody>{r.best_sellers.map((b) => <tr key={b.name}><td className="b">{b.name}</td><td className="r">{b.qty}</td><td className="r"><Price paise={b.paise} /></td></tr>)}</tbody></table>
      </section>}
      <section className="panel panel-top"><div><h2 className="t24">Take it with you</h2><p className="muted">An Excel file with a sheet for each thing: sales, money, orders, plants, shops, refunds and cash.</p></div><a className="btn btn-quiet" data-ui="button" href={`/api/v1/reports/sales.xlsx?${q}`} download><span>Download for Excel</span></a></section>
    </>
  );
}
