import { useLive } from "../lib/live";
import { load } from "../lib/load.server";
import type { MyOrder, Status } from "../lib/types";
import { date, day, hours, photo } from "../lib/words";
import { LinkButton, Price, ShopFrame } from "../ui";
import type { Route } from "./+types/orders";

export const meta = () => [{ title: "Your orders | MetroBloom" }, { name: "robots", content: "noindex" }];
export const loader = async ({ request }: Route.LoaderArgs) => ({ orders: await load<MyOrder[]>(request, "/orders") });
const SAY: Record<Status, string> = { awaiting_payment: "Waiting for payment", placed: "Placed", confirmed: "Confirmed", packed: "Packed", out_for_delivery: "On the way", delivered: "Delivered", delivery_failed: "Not delivered", rejected: "Cancelled by the shop", cancelled: "Cancelled" };

export default function Orders({ loaderData: { orders } }: Route.ComponentProps) {
  useLive();
  if (!orders.length) return <ShopFrame><div className="column empty-page"><h1 className="t56">No orders yet</h1><p>Your first plant will show up here.</p><LinkButton to="/#plants" kind="primary">See the plants</LinkButton></div></ShopFrame>;
  return (
    <ShopFrame>
      <div className="column">
        <h1 className="t56">Your orders</h1>
        <ul className="lines">
          {orders.map((o) => (
            <li key={o.number}>
              <span className="pic">{o.items[0]?.photo && <img src={photo(o.items[0].photo)} alt="" />}</span>
              <div><p className="t20">{SAY[o.status]}</p><p className="muted">{o.status === "placed" ? "In 24 to 72 hours" : o.slot && ["confirmed", "packed", "out_for_delivery"].includes(o.status) ? `${day(o.slot.starts_at)}, ${hours(o.slot)}` : date(o.times.delivered_at ?? o.times.closed_at ?? o.times.created_at!)}</p><p>{o.number}, <Price paise={o.total_paise} /></p></div>
              <LinkButton to={`/orders/${o.number}`} aria-label={`Open order ${o.number}`}>Open</LinkButton>
            </li>
          ))}
        </ul>
      </div>
    </ShopFrame>
  );
}
