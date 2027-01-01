import { Form, Link, useNavigate } from "react-router";
import { useLive } from "../lib/live";
import { load } from "../lib/load.server";
import { query } from "../lib/query";
import { rupees } from "../lib/money";
import type { Me, Order, Shop, Status } from "../lib/types";
import { count, date, list, photo, slotShort, stamp, STATE } from "../lib/words";
import { Button, Head, LinkButton, Select } from "../ui";
import { WHY } from "./act";
import { mayAct, useMe } from "./frame";
import type { Route } from "./+types/orders";

type Stage = Status | "done";
/** Every step an order goes through: what it is called, what to do, the button, and what to say when there is none. */
const STAGES: [Stage, string, string, string, string][] = [
  ["placed", STATE.placed, "Check that you have the plants, then confirm the order.", "Confirm", "No new orders. A new one shows up here by itself."],
  ["confirmed", STATE.confirmed, "Pack these plants so they are ready to leave.", "Pack", "Nothing to pack."],
  ["packed", STATE.packed, "Give each order to a delivery person.", "Send out", "Nothing is waiting to leave."],
  ["out_for_delivery", STATE.out_for_delivery, "Nothing to do. A delivery person has these.", "View", "Nothing is on the way."],
  ["delivery_failed", STATE.delivery_failed, "These came back. Deliver again, or cancel.", "Decide", "Nothing came back."],
  ["done", "Finished", "Delivered, cancelled and rejected orders, the newest first.", "View", "Nothing is finished yet."],
];
type Found = { orders: Order[]; counts: Partial<Record<Status, number>>; next: number | null };

export const meta = ({ loaderData: d }: Route.MetaArgs) => [{ title: `${d?.counts.placed ? `(${d.counts.placed}) ` : ""}Orders | MetroBloom` }, { name: "robots", content: "noindex" }];
export async function loader({ request }: Route.LoaderArgs) {
  const at = new URL(request.url).searchParams, typed = at.get("q"), q = typed?.replace(/\D/g, "").slice(0, 9), status = (at.get("status") ?? "placed") as Stage, me = await load<Me>(request, "/me");
  // Shop staff start with their own shop, everyone else with all shops.
  const shop = at.get("shop") === "all" ? null : Number(at.get("shop")) || (me.role === "manager" ? me.shop_id : null);
  const [found, shops] = await Promise.all([load<Found>(request, `/staff/orders?${query(typed !== null ? { q: q || "0" } : { status, shop, before: at.get("before") })}`), me.role === "admin" ? [] : load<Shop[]>(request, "/shops")]);
  return { ...found, status, typed, shop, shops };
}

export default function Orders({ loaderData: { orders, counts, next, status, typed, shop, shops } }: Route.ComponentProps) {
  const me = useMe(), navigate = useNavigate(), [, name, what, , none] = STAGES.find(([s]) => s === status) ?? STAGES[0], own = me.role === "manager" ? me.shop_id : null;
  const link = (s: Stage, to = shop, before?: number) => `/staff/orders?${query({ status: s, shop: to === own ? null : (to ?? "all"), before })}`;
  const n = (s: Stage) => (s === "done" ? (counts.delivered ?? 0) + (counts.cancelled ?? 0) + (counts.rejected ?? 0) : (counts[s] ?? 0));
  useLive();
  const find = <Form className="search" role="search" action="/staff/orders"><input name="q" aria-label="Order number" placeholder="Order number" defaultValue={typed ?? ""} key={typed} required /><Button type="submit">Find</Button></Form>;
  if (typed !== null) return <><Head title="Search result" back={["All orders", "/staff/orders"]}>{find}</Head>{orders.length ? <Jobs orders={orders} me={me} shop={null} /> : <p className="empty">No order has the number {typed}.</p>}</>;
  return (
    <>
      <Head title="Orders" note="Press a box to see its orders. They move from left to right.">{find}</Head>
      <nav className="stages" aria-label="Orders by step">{STAGES.map(([s, label]) => <Link key={s} to={link(s)} preventScrollReset aria-current={s === status ? "page" : undefined} data-ui="stage"><span className="t24 num">{n(s).toLocaleString("en-IN")}</span><span>{label}</span></Link>)}</nav>
      <section>
        <div className="list-top">
          <div><h2 className="t24">{name}</h2><p className="muted">{what}</p></div>
          {shops.length > 1 && <Select label="Shop" name="shop" value={shop ?? ""} onChange={(e) => navigate(link(status, Number(e.target.value) || null), { preventScrollReset: true })}><option value="">All shops</option>{shops.map((s) => <option key={s.id} value={s.id}>{s.name}{s.id === own ? " (yours)" : ""}</option>)}</Select>}
        </div>
        {orders.length ? <Jobs orders={orders} me={me} shop={shop} /> : <p className="empty">{none}</p>}
        {next && <p className="plain-link"><Link className="link" to={link(status, shop, next)}>Older orders</Link></p>}
      </section>
    </>
  );
}

/** One order on each card: what it is, who it is for, how it is paid, and the one thing to do. */
function Jobs({ orders, me, shop }: { orders: Order[]; me: Me; shop: number | null }) {
  const first = orders.find((o) => mayAct(me, o.shop.id) && !["out_for_delivery", "delivered", "cancelled", "rejected"].includes(o.status))?.number;
  return (
    <ul className="jobs">{orders.map((o) => {
      const act = mayAct(me, o.shop.id) ? (STAGES.find(([s]) => s === o.status)?.[3] ?? "View") : "View", pic = o.items[0]?.photo, over = o.times.delivered_at ?? o.times.closed_at;
      const [when, at] = o.status === "placed" ? ["Waiting since", stamp(o.times.placed_at!)] : o.status === "delivery_failed" ? ["Why", WHY[o.reason ?? "other"]] : over ? [STATE[o.status], date(over)] : ["Deliver", slotShort(o.slot)];
      return (
        <li key={o.number} className="job panel">
          <span className="pic">{pic && <img src={photo(pic)} alt="" />}</span>
          <div className="job-what"><p className="t20">{list(o)}</p><p className="muted">{o.number}{!shop && `, ${o.shop.name}`}{o.rider && !over && `, ${o.rider.name} has it`}</p></div>
          <dl className="facts">
            <div><dt>{when}</dt><dd>{at}</dd></div>
            <div><dt>For</dt><dd>{o.customer_name}, {count(o.items.reduce((n, i) => n + i.qty, 0), "plant")}</dd></div>
            <div><dt>{o.payment_method === "cod" ? "Pays in cash" : "Paid online"}</dt><dd className="num">{rupees(o.total_paise)}</dd></div>
          </dl>
          <LinkButton to={`/staff/orders/${o.number}`} kind={o.number === first ? "primary" : "quiet"} aria-label={`${act} ${o.number}`}>{act}</LinkButton>
        </li>
      );
    })}</ul>
  );
}
