import { useLive } from "../lib/live";
import { load } from "../lib/load.server";
import { rupees } from "../lib/money";
import type { Order } from "../lib/types";
import { count, list, slotShort } from "../lib/words";
import { Head, LinkButton } from "../ui";
import type { Route } from "./+types/deliver";

export const meta = () => [{ title: "Deliveries | MetroBloom" }, { name: "robots", content: "noindex" }];
export const loader = ({ request }: Route.LoaderArgs) => load<{ orders: Order[]; cash_paise: number; cash_orders: number; delivered_today: number }>(request, "/delivery/orders");

export default function Deliver({ loaderData: d }: Route.ComponentProps) {
  useLive();
  const left = d.orders.length;
  return (
    <>
      <Head title="Deliveries" note={left ? `${left} to deliver${d.delivered_today ? `, ${d.delivered_today} done today` : ""}. The top one is next.` : "Nothing to deliver. A new one shows up here by itself."} />
      {left > 0 && <ul className="jobs">{d.orders.map((o, i) => (
        <li key={o.number} className="job panel job-ride">
          <div className="job-what"><p className="t20">{o.address?.line1}, {o.address?.line2}</p><p className="muted">{list(o)}</p></div>
          <dl className="facts"><div><dt>When</dt><dd>{slotShort(o.slot)}</dd></div><div><dt>{o.to_collect_paise ? "Collect in cash" : "Money"}</dt><dd className="num">{o.to_collect_paise ? rupees(o.to_collect_paise) : "Already paid"}</dd></div></dl>
          <LinkButton to={`/deliver/${o.number}`} kind={i ? "quiet" : "primary"} aria-label={`${o.status === "out_for_delivery" ? "Finish" : "Start"} ${o.number}`}>{o.status === "out_for_delivery" ? "Finish" : "Start"}</LinkButton>
        </li>
      ))}</ul>}
      <section className="panel panel-top"><div><h2 className="t20">Cash you carry</h2><p className="muted">{d.cash_paise ? `From ${count(d.cash_orders, "order")}. Hand it to the shop.` : "Nothing to hand over."}</p></div><p className="t32 num">{rupees(d.cash_paise)}</p></section>
    </>
  );
}
