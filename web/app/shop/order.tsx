import { useEffect, useState } from "react";
import { Link, useNavigate, useRevalidator } from "react-router";
import { addToCart } from "../lib/cart";
import { useLive } from "../lib/live";
import { load } from "../lib/load.server";
import { rupees } from "../lib/money";
import { payOnline } from "../lib/razorpay";
import { send, useAction } from "../lib/send";
import type { MyOrder, Refund } from "../lib/types";
import { day, hours, phone, stamp, time } from "../lib/words";
import { Button, Line, Price, ShopFrame, Trouble } from "../ui";
import type { Route } from "./+types/order";

export const meta = ({ params }: Route.MetaArgs) => [{ title: `Order ${params.number} | MetroBloom` }, { name: "robots", content: "noindex" }];
export const loader = async ({ request, params }: Route.LoaderArgs) => ({ order: await load<MyOrder>(request, `/orders/${encodeURIComponent(params.number)}`) });

const STAGES = ["placed", "confirmed", "packed", "out_for_delivery", "delivered"] as const;
const refundSay = (r: Refund) => ({ requested: `We are checking your refund of ${rupees(r.amount_paise)}.`, processing: `Your refund of ${rupees(r.amount_paise)} is on its way.`, paid: `We refunded ${rupees(r.amount_paise)}.`, declined: `We could not refund this: ${r.decision_reason}` })[r.status];

function headline(o: MyOrder): [string, string] {
  const when = o.slot && `Arriving ${day(o.slot.starts_at)}, ${hours(o.slot)}`;
  switch (o.status) {
    case "awaiting_payment": return ["Finish paying", o.pay ? `We are holding your plants until ${time(o.pay.until)}.` : "We are holding your plants for a few minutes."];
    case "placed": return ["Your order is placed", "It comes in 24 to 72 hours. We tell you the day on WhatsApp when the shop confirms it."];
    case "confirmed": return ["The shop has your order", when!];
    case "packed": return ["Your plants are packed", when!];
    case "out_for_delivery": return ["Your plants are on the way", `Arriving by ${time(o.slot!.ends_at)}`];
    case "delivered": return ["Your plants are home", `Delivered ${day(o.times.delivered_at!)}, ${time(o.times.delivered_at!)}`];
    case "delivery_failed": return ["We could not deliver", "The shop will call you with a new time."];
    case "rejected": return ["The shop could not send this", o.reason ?? ""];
    case "cancelled": return ["This order is cancelled", o.reason === "unpaid" ? "It was not paid in time. Nothing was charged." : o.received_paise ? "We are sending your money back." : "Nothing was charged."];
  }
}

export default function Page({ loaderData: { order: o } }: Route.ComponentProps) {
  const fresh = useRevalidator(), navigate = useNavigate(), { run, busy, problem } = useAction(), [sure, setSure] = useState(false);
  const [title, line] = headline(o), stage = STAGES.indexOf(o.status as (typeof STAGES)[number]), moving = stage >= 0 && stage < 4 || o.status === "awaiting_payment";
  useLive();
  const act = (work: () => Promise<unknown>) => run(async () => { try { await work(); } finally { setSure(false); await fresh.revalidate(); } });
  const at = [o.times.placed_at, o.times.confirmed_at, o.times.packed_at, o.times.out_at, o.times.delivered_at];
  return (
    <ShopFrame>
      <div className="wrap track">
        <h1 className="t56">{title}</h1>
        <p className="muted" role="status">{line}</p>
        {stage >= 0 && <Line label="Order progress" current={stage === 4 ? 5 : stage} stops={["Placed", "Confirmed", "Packed", "On the way", "Delivered"].map((label, i) => ({ label, note: i <= stage && at[i] ? stamp(at[i]!) : undefined }))} />}
        {o.code && (
          <section className="code" aria-label="Delivery code">
            <p>Give this code to {o.rider?.name ?? "our delivery person"} at your door</p>
            <p className="t56 num code-digits">{o.code}</p>
            {o.rider_phone && <a className="btn btn-quiet" data-ui="button" href={`tel:${o.rider_phone}`}><span>Call {o.rider?.name}</span></a>}
          </section>
        )}
        {o.refunds?.map((r) => <p key={r.id} className="b notice">{refundSay(r)}</p>)}
        <Trouble of={problem} />
        {o.status === "awaiting_payment" && o.pay && <div className="act act-stack"><Button kind="primary" busy={busy} onClick={() => act(() => payOnline(o))}>Pay {rupees(o.total_paise)}</Button></div>}
        <dl className="bill bill-narrow">
          <div><dt>Order</dt><dd>{o.number}</dd></div>
          {o.items.map((i) => <div key={i.id}><dt>{i.name}, {i.label.toLowerCase()}{i.qty > 1 && ` × ${i.qty}`}</dt><dd><Price paise={i.price_paise * i.qty} /></dd></div>)}
          <div><dt>Delivery</dt><dd>{o.delivery_paise ? <Price paise={o.delivery_paise} /> : "Free"}</dd></div>
          <div className="bill-total"><dt>{o.payment_method === "cod" ? (o.status === "delivered" ? "Paid in cash" : "Cash at your door") : o.paid ? "Paid online" : "Total"}</dt><dd><Price paise={o.total_paise} /></dd></div>
          {o.gstin && <div className="muted"><dt>Includes GST of <Price paise={o.items.reduce((t, i) => t + (i.tax_paise ?? 0), 0)} /></dt><dd>GSTIN {o.gstin}</dd></div>}
        </dl>
        {o.address && <p className="muted help">To {o.customer_name}, {o.address.line1}, {o.address.line2} {o.address.pincode}</p>}
        {o.can_cancel && (sure
          ? <div className="act-pair act"><Button onClick={() => setSure(false)}>Keep it</Button><Button kind="danger" busy={busy} onClick={() => act(() => send("POST", `/orders/${o.number}/cancel`))}>Yes, cancel</Button></div>
          : <div className="act act-stack"><Button onClick={() => setSure(true)}>Cancel order</Button></div>)}
        {["delivered", "cancelled", "rejected"].includes(o.status) && <div className="act act-stack"><Button onClick={() => { o.items.forEach((i) => addToCart(i.size_id, i.qty)); navigate("/cart"); }}>Order again</Button></div>}
        {o.refund_until ? <p className="help muted">Something wrong? <Link className="link" to={`/orders/${o.number}/refund`}>Ask for a refund</Link> until {time(o.refund_until)}, {day(o.refund_until)}.</p>
          : o.shop_phone && moving && <p className="help muted">Need help? Call the shop on <a className="link" href={`tel:${o.shop_phone}`}>{phone(o.shop_phone)}</a>.</p>}
      </div>
    </ShopFrame>
  );
}
