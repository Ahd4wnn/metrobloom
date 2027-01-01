import { useState } from "react";
import { useNavigate, useRevalidator } from "react-router";
import { useLive } from "../lib/live";
import { load } from "../lib/load.server";
import { rupees } from "../lib/money";
import { send, useAnswer } from "../lib/send";
import type { Me, Order, Refund, Shop, Slot, Status } from "../lib/types";
import { day, hours, list, phone, photo, stamp, STATE } from "../lib/words";
import { Button, Field, Head, Line, Price, Select, Trouble } from "../ui";
import { DayPicker, NextStep, paise, useOrder, WHY, type Rider } from "./act";
import { mayAct, useMe } from "./frame";
import type { Route } from "./+types/order";

export const meta = ({ params }: Route.MetaArgs) => [{ title: `${params.number} | MetroBloom` }, { name: "robots", content: "noindex" }];
export async function loader({ request, params }: Route.LoaderArgs) {
  const [me, order] = await Promise.all([load<Me>(request, "/me"), load<Order>(request, `/staff/orders/${encodeURIComponent(params.number)}`)]);
  const mine = mayAct(me, order.shop.id), get = <T,>(want: boolean, path: string) => (want ? load<T[]>(request, path) : ([] as T[]));
  const [riders, slots, shops] = await Promise.all([
    get<Rider>(mine && order.status === "packed", `/shops/${order.shop.id}/riders`), get<Slot>(mine && ["placed", "confirmed", "packed", "delivery_failed"].includes(order.status), `/shops/${order.shop.id}/slots`),
    get<Shop>(me.role === "owner" && ["placed", "confirmed"].includes(order.status), "/shops"),
  ]);
  return { order, riders, slots, shops: shops.filter((s) => s.active && s.id !== order.shop.id) };
}
const STAGES: Status[] = ["placed", "confirmed", "packed", "out_for_delivery", "delivered"];
/** What to do with this order now, in one sentence. */
function now(o: Order, mine: boolean): [string, string] {
  const who = o.rider?.name ?? "The delivery person", why = o.reason ? (WHY[o.reason] ?? o.reason) : "";
  if (o.status === "delivered") return ["Delivered", "This order is finished."];
  if (o.status === "cancelled") return ["Cancelled", why || "The customer cancelled it."];
  if (o.status === "rejected") return ["Rejected", why];
  if (!mine) return [STATE[o.status], `Only ${o.shop.name} and the owner can change this order.`];
  if (o.status === "placed") return ["Confirm this order", "Check that you have every plant. Then pick the day you will deliver, and press Confirm."];
  if (o.status === "confirmed") return ["Pack the plants", "Press Packed when they are ready to leave."];
  if (o.status === "packed") return o.rider ? [`${who} has this order`, `${who} starts the delivery on their own phone. You can still give it to someone else.`] : ["Choose who delivers it", "They see it on their phone at once."];
  if (o.status === "delivery_failed") return ["Decide what happens now", `It came back. ${why}.`];
  return o.code_locked ? ["Finish this order yourself", "The code was wrong 5 times. Call the customer. If they have the plants, finish the order here."] : [`${who} is on the way`, "Nothing to do. The customer gives them a code when the plants arrive."];
}
const REFUND: Record<Refund["status"], string> = { requested: "waiting for a decision", processing: "being sent", paid: "paid", declined: "declined" };

export default function Page({ loaderData: { order: o, riders, slots, shops } }: Route.ComponentProps) {
  const me = useMe(), mine = mayAct(me, o.shop.id), stage = STAGES.indexOf(o.status), fresh = useRevalidator();
  const at = [o.times.placed_at, o.times.confirmed_at, o.times.packed_at, o.times.out_at, o.times.delivered_at];
  useLive();
  const [title, help] = now(o, mine), acts = mine && (["placed", "confirmed", "packed", "delivery_failed"].includes(o.status) || o.code_locked), many = o.items.reduce((n, i) => n + i.qty, 0);
  return (
    <>
      <Head title={list(o)} back={["Orders", "/staff/orders"]} note={`${o.number}, ${o.shop.name}. ${o.times.confirmed_at ? `${day(o.slot.starts_at)}, ${hours(o.slot)}` : "No delivery day yet"}`} />
      <section className="panel task" aria-labelledby="now" key={o.status}><div><p className="muted">{acts ? "What to do now" : "Where it is"}</p><h2 id="now" className="t24">{title}</h2><p>{help}</p></div>{acts && <div><NextStep o={o} riders={riders} slots={slots} /></div>}</section>
      {stage >= 0 && <section className="panel" aria-label="Steps so far"><Line label="Order progress" current={stage === 4 ? 5 : stage} stops={["Placed", "Confirmed", "Packed", "On the way", "Delivered"].map((label, i) => ({ label, note: i <= stage && at[i] ? stamp(at[i]!) : undefined }))} /></section>}
      <div className="halves">
        <section className="panel">
          <h2 className="t24">{many === 1 ? "The plant" : `${many} plants`}</h2>
          <ul className="lines">{o.items.map((i) => <li key={i.id}><span className="pic">{i.photo && <img src={photo(i.photo)} alt="" />}</span><div><p className="b">{i.name}</p><p className="muted">{i.label}{i.qty > 1 && `, ${i.qty} of them`}</p></div><p className="num"><Price paise={i.price_paise * i.qty} /></p></li>)}</ul>
          <dl className="bill">
            <div><dt>Delivery</dt><dd>{o.delivery_paise ? <Price paise={o.delivery_paise} /> : "Free"}</dd></div>
            <div className="bill-total"><dt>{o.payment_method === "cod" ? (o.status === "delivered" ? "Paid in cash" : "Cash to collect") : "Paid online"}</dt><dd><Price paise={o.total_paise} /></dd></div>
            {o.refunds?.map((r) => <div key={r.id}><dt>Refund, {REFUND[r.status]}</dt><dd><Price paise={r.amount_paise} /></dd></div>)}
          </dl>
        </section>
        <section className="panel">
          <h2 className="t24">The customer</h2>
          <dl className="bill">
            <div><dt>Name</dt><dd>{o.customer_name}</dd></div>
            {o.phone && <div><dt>Phone</dt><dd className="num">{phone(o.phone)}</dd></div>}
            {o.address ? <div><dt>Address</dt><dd>{o.address.line1}, {o.address.line2} {o.address.pincode}{o.address.landmark && `, near ${o.address.landmark}`}</dd></div> : <div><dt>Address</dt><dd>Only {o.shop.name} can see this</dd></div>}
            {o.rider && <div><dt>Delivery person</dt><dd>{o.rider.name}</dd></div>}
          </dl>
          {o.phone && <a className="btn btn-quiet btn-wide" data-ui="button" href={`tel:${o.phone}`}><span>Call {o.customer_name.split(" ")[0]}</span></a>}
        </section>
      </div>
      {mine && <More o={o} shops={shops} slots={slots} />}
    </>
  );
}

/** Things that are needed now and then. */
function More({ o, shops, slots: here }: { o: Order; shops: Shop[]; slots: Slot[] }) {
  const navigate = useNavigate(), { act, busy, problem } = useOrder(o.number), left = (o.received_paise ?? 0) - (o.refunds ?? []).filter((r) => r.status !== "declined").reduce((n, r) => n + r.amount_paise, 0);
  const [shop, setShop] = useState(shops[0]?.id), slots = useAnswer(`${shop}`, shop ? () => send<Slot[]>("GET", `/shops/${shop}/slots`) : null);
  const read = (e: React.FormEvent<HTMLFormElement>) => { e.preventDefault(); return Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>; };
  const open = slots.value?.filter((s) => !s.full) ?? [], same = open.find((s) => s.starts_at === o.slot.starts_at);
  const refund = o.status === "delivered" && left > 0, failed = o.status === "out_for_delivery", later = ["confirmed", "packed"].includes(o.status);
  if (!refund && !failed && !later && !shops.length) return null;
  return (
    <section className="panel more-acts">
      <h2 className="t24">Other things you can do</h2>
      <Trouble of={problem} />
      {failed && <details><summary>It could not be delivered</summary>
        <form className="ask" onSubmit={(e) => { act("fail", { reason: read(e).reason }); }}><p className="muted">Use this only when {o.rider?.name ?? "the delivery person"} cannot do it on their phone.</p><Why /><Button kind="danger" type="submit" busy={busy}>Mark as not delivered</Button></form></details>}
      {later && <details><summary>Change the delivery day</summary>
        <form className="ask" onSubmit={(e) => { act("day", { slot_id: Number(read(e).slot) }); }}><DayPicker key={o.slot.id} o={o} slots={here} label="New day. The customer is told." /><Button type="submit" busy={busy} disabled={!here.length}>Change day</Button></form></details>}
      {refund && <details><summary>Give a refund</summary>
        <form className="ask" onSubmit={(e) => { const f = read(e); act("refund-request", { amount_paise: paise(f.amount), reason: f.reason }).then((ok) => ok && navigate("/staff/refunds")); }}>
          <Field label="Amount, ₹" name="amount" type="number" min={1} max={left / 100} step="0.01" defaultValue={left / 100} required /><Field label="Why? The customer sees this." name="reason" required maxLength={200} /><Button type="submit" busy={busy}>Go to refund</Button>
        </form></details>}
      {shops.length > 0 && <details><summary>Move to another shop</summary>
        <form className="ask" onSubmit={(e) => { const f = read(e); act("move", { shop_id: shop, slot_id: Number(f.slot) }); }}>
          <Select label="Shop" name="shop" value={shop} onChange={(e) => setShop(Number(e.target.value))}>{shops.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</Select>
          <Select label="Delivery time" name="slot" key={`${shop}${same?.id}`} defaultValue={same?.id} hint="That shop can still pick another day when it confirms.">{open.map((s) => <option key={s.id} value={s.id}>{day(s.starts_at)}, {hours(s)}</option>)}</Select>
          <Button type="submit" busy={busy} disabled={!open.length}>Move order</Button>
        </form></details>}
    </section>
  );
}
export const Why = () => <Select label="What happened?" name="reason">{["not_home", "wrong_address", "refused", "plant_damaged", "other"].map((k) => <option key={k} value={k}>{WHY[k]}</option>)}</Select>;
