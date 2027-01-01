import { useState } from "react";
import { useRevalidator } from "react-router";
import { rupees } from "../lib/money";
import { send, useAction } from "../lib/send";
import type { Order, Slot } from "../lib/types";
import { day, hours } from "../lib/words";
import { Button, Field, Select, Trouble } from "../ui";

export type Rider = { id: number; name: string };
export const WHY: Record<string, string> = { not_home: "Nobody was home", wrong_address: "The address was wrong", refused: "The customer refused it", plant_damaged: "A plant was damaged", other: "Something else", unpaid: "It was not paid in time" };
export const paise = (rupees: string) => Math.round(Number(rupees) * 100);

/** Does one thing to an order, then shows the order as it now is. */
export function useOrder(number: string) {
  const { run, ...rest } = useAction(), fresh = useRevalidator();
  return { ...rest, act: (what: string, body?: object) => run(async () => { try { return await send<Order>("POST", `/staff/orders/${number}/${what}`, body); } finally { await fresh.revalidate(); } }) };
}

/** The delivery times this order can have. The one it has now stays in the list even when that made it full. */
export function DayPicker({ o, slots, label }: { o: Order; slots: Slot[]; label: string }) {
  const promised = Date.parse(o.times.placed_at ?? o.times.created_at!) + 72 * 3_600_000, open = slots.filter((s) => !s.full || s.id === o.slot.id);
  return open.length === 0 ? <p>No delivery time is free. The owner can add more under Shops.</p>
    : <Select label={label} name="slot" defaultValue={open.find((s) => s.id === o.slot.id)?.id}>{open.map((s) => <option key={s.id} value={s.id}>{day(s.starts_at)}, {hours(s)}{Date.parse(s.ends_at) > promised ? " (after 72 hours)" : ""}</option>)}</Select>;
}

/** The one thing this order needs next. */
export function NextStep({ o, riders = [], slots = [] }: { o: Order; riders?: Rider[]; slots?: Slot[] }) {
  const { act, busy, problem } = useOrder(o.number), [rejecting, setRejecting] = useState(false);
  const values = (e: React.FormEvent<HTMLFormElement>) => { e.preventDefault(); return Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>; };
  if (rejecting && ["placed", "confirmed", "packed"].includes(o.status)) return (
    <form className="ask" onSubmit={(e) => { act("reject", { reason: values(e).reason }); }}>
      <Select label="Why? The customer sees this." name="reason" autoFocus><option>A plant is sold out</option><option>A plant was damaged before we could send it</option><option>We cannot deliver at that time</option></Select>
      {o.received_paise ? <p className="muted">Their {rupees(o.received_paise)} then waits for you under Refunds.</p> : null}
      <Trouble of={problem} />
      <div className="pair"><Button onClick={() => setRejecting(false)}>Go back</Button><Button kind="danger" type="submit" busy={busy}>Reject order</Button></div>
    </form>
  );
  const reject = <Button kind="danger" onClick={() => setRejecting(true)}>Reject</Button>;
  if (o.status === "placed") return (
    <form className="ask" onSubmit={(e) => { act("confirm", { slot_id: Number(values(e).slot) || null }); }}>
      <DayPicker o={o} slots={slots} label="Delivery day. The customer is told." />
      <Trouble of={problem} /><div className="pair">{reject}<Button kind="primary" type="submit" busy={busy} disabled={!slots.length}>Confirm</Button></div>
    </form>
  );
  if (o.status === "confirmed") return <><Trouble of={problem} /><div className="pair">{reject}<Button kind="primary" busy={busy} onClick={() => act("pack")}>Packed</Button></div></>;
  if (o.status === "packed") return riders.length === 0 ? <p>No delivery person works at this shop yet. The owner can add one under People.</p> : (
    <form className="ask" onSubmit={(e) => { act("assign", { rider_id: Number(values(e).rider) }); }}>
      <Select label="Who delivers it?" name="rider" key={o.rider?.id} defaultValue={o.rider?.id}>{riders.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}</Select>
      <Trouble of={problem} />
      <div className="pair">{reject}<Button kind={o.rider ? "quiet" : "primary"} type="submit" busy={busy}>{o.rider ? "Change" : "Give order"}</Button></div>
    </form>
  );
  if (o.status === "out_for_delivery") return o.code_locked ? (
    <form className="ask" onSubmit={(e) => { act("complete-override", { reason: values(e).reason, cash_paise: o.to_collect_paise }); }}>
      <Field label="How do you know it arrived?" name="reason" required minLength={5} maxLength={200} />
      {o.to_collect_paise ? <label className="tick"><input type="checkbox" required />{o.rider?.name} has collected {rupees(o.to_collect_paise)} in cash</label> : null}
      <Trouble of={problem} /><Button kind="primary" type="submit" busy={busy}>Mark as delivered</Button>
    </form>
  ) : <Trouble of={problem} />;
  if (o.status === "delivery_failed") return <Failed {...{ o, slots, act, busy, problem }} />;
  return null;
}

function Failed({ o, slots, act, busy, problem }: { o: Order; slots: Slot[] } & Pick<ReturnType<typeof useOrder>, "act" | "busy" | "problem">) {
  const [how, setHow] = useState<"again" | "cancel">("again");
  const again = how === "again", open = slots.filter((s) => !s.full);
  return (
    <form className="ask" onSubmit={(e) => {
      e.preventDefault(); const f = new FormData(e.currentTarget), dead = Object.fromEntries(o.items.map((i) => [i.id, Number(f.get(`dead-${i.id}`))]));
      if (again) act("reschedule", { slot_id: Number(f.get("slot")), write_off: dead });
      else act("cancel-failed", { restock: Object.fromEntries(o.items.map((i) => [i.id, i.qty - dead[i.id]])) });
    }}>
      <fieldset className="choice choice-2"><legend className="sr">What now?</legend>
        <label data-ui="choice"><input type="radio" name="how" checked={again} onChange={() => setHow("again")} /><span className="b">Deliver again</span><span>Choose a new time</span></label>
        <label data-ui="choice"><input type="radio" name="how" checked={!again} onChange={() => setHow("cancel")} /><span className="b">Cancel order</span><span>{o.received_paise ? "Their money goes back" : "Nothing was paid"}</span></label>
      </fieldset>
      {again && (open.length ? <Select label="New time" name="slot">{open.map((s) => <option key={s.id} value={s.id}>{day(s.starts_at)}, {hours(s)}</option>)}</Select> : <p>No delivery time is free. Try again tomorrow.</p>)}
      {o.items.map((i) => <Select key={i.id} label={`${i.name}: how many came back dead or broken?`} name={`dead-${i.id}`}>{Array.from({ length: i.qty + 1 }, (_, n) => <option key={n} value={n}>{n || "None"}</option>)}</Select>)}
      <Trouble of={problem} />
      <Button kind={again ? "primary" : "danger"} type="submit" busy={busy} disabled={again && !open.length}>{again ? "Deliver again" : "Cancel order"}</Button>
    </form>
  );
}
