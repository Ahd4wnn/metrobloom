import { useState } from "react";
import { Link, useRevalidator } from "react-router";
import { useLive } from "../lib/live";
import { load } from "../lib/load.server";
import { rupees } from "../lib/money";
import { send, useAction } from "../lib/send";
import type { Order, Refund } from "../lib/types";
import { date, list, phone, stamp } from "../lib/words";
import { Button, Field, Head, Price, Tabs, Trouble } from "../ui";
import { paise } from "./act";
import type { Route } from "./+types/refunds";

export type OwnerRefund = Refund & { has_photo: boolean; reference: string | null; decided_by: string | null; left_paise: number; asked_by_customer: boolean; order: Order };
export const meta = () => [{ title: "Refunds | MetroBloom" }, { name: "robots", content: "noindex" }];
export async function loader({ request }: Route.LoaderArgs) {
  const done = new URL(request.url).searchParams.get("status") === "done";
  return { done, rows: await load<OwnerRefund[]>(request, `/refunds?status=${done ? "done" : "requested"}`) };
}

export default function Refunds({ loaderData: { done, rows } }: Route.ComponentProps) {
  useLive();
  const first = rows.find((r) => r.status === "requested")?.id;
  return (
    <>
      <Head title="Refunds" note={done ? "The last 100 refunds you decided." : "Read what went wrong, then give the money back or decline."} />
      <Tabs label="Refunds" at={done ? "Finished" : "To decide"} items={[["To decide", "/staff/refunds"], ["Finished", "/staff/refunds?status=done"]]} />
      {rows.length === 0 ? <p className="empty">{done ? "No refund has been decided yet." : "Nobody is waiting for a refund."}</p> : done ? (
        <div className="panel"><table className="stack stack-refunds"><thead><tr><th>Order</th><th>Asked on</th><th>Why</th><th>Result</th><th className="r">Amount</th></tr></thead>
          <tbody>{rows.map((r) => <tr key={r.id}><td className="b"><Link className="link num" to={`/staff/orders/${r.order.number}`}>{r.order.number}</Link></td><td>{date(r.created_at)}</td><td className="long">{r.reason}</td><td className="long">{`${r.status === "paid" ? (r.reference ? `Paid by hand, ${r.reference}` : "Paid by Razorpay") : `Declined: ${r.decision_reason}`}${r.decided_by ? ` (${r.decided_by})` : ""}`}</td><td className="r"><Price paise={r.amount_paise} /></td></tr>)}</tbody></table></div>
      ) : rows.map((r) => <Decide key={`${r.id}${r.status}`} r={r} first={r.id === first} />)}
    </>
  );
}

function Decide({ r, first }: { r: OwnerRefund; first: boolean }) {
  const cash = r.order.payment_method === "cod", failed = !!r.decision_reason, [declining, setDeclining] = useState(false), [amount, setAmount] = useState(String(r.amount_paise / 100)), { run, busy, problem, clear } = useAction(), fresh = useRevalidator(), id = `r${r.id}`;
  const act = (what: string, body: object) => run(async () => { try { await send("POST", `/refunds/${r.id}/${what}`, body); } finally { await fresh.revalidate(); } });
  const read = (e: React.FormEvent<HTMLFormElement>) => { e.preventDefault(); return Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>; };
  return (
    <section className="panel task" aria-labelledby={id}>
      <div><p className="muted"><Link className="link" to={`/staff/orders/${r.order.number}`}>{r.order.number}</Link>, {r.order.shop.name}, asked {stamp(r.created_at)}</p>
      <h2 id={id} className="t24">{list(r.order)}</h2>
      <p className="says">{r.asked_by_customer ? `${r.order.customer_name} says` : "The shop says"}: {r.reason}</p>
      {r.has_photo && <a href={`/api/v1/refunds/${r.id}/photo`} target="_blank" rel="noreferrer"><img className="proof" src={`/api/v1/refunds/${r.id}/photo`} alt={`What ${r.order.customer_name} received`} /></a>}</div>
      <div>{r.status === "processing" ? <p className="b">Razorpay is sending {rupees(r.amount_paise)} back.</p> : declining ? (
        <form className="ask" onSubmit={(e) => { act("decline", read(e)); }}>
          <Field label="Why not? The customer sees this." name="reason" id={`${id}-why`} required minLength={3} maxLength={200} autoFocus /><Trouble of={problem} />
          <div className="pair"><Button onClick={() => { clear(); setDeclining(false); }}>Go back</Button><Button kind="danger" type="submit" busy={busy}>Decline</Button></div>
        </form>
      ) : (
        <form className="ask" onSubmit={(e) => { act("approve", { amount_paise: paise(amount), reference: read(e).reference ?? "" }); }}>
          {failed && <p className="b">{r.decision_reason}. Try again, or send it yourself.</p>}
          <Field label="Amount to give back, ₹" name="amount" id={`${id}-amount`} type="number" min={1} max={r.left_paise / 100} step="0.01" required value={amount} onChange={(e) => setAmount(e.target.value)} />
          {(cash || failed) && <Field label={cash ? "UPI or bank reference" : "UPI or bank reference, if you sent it yourself"} name="reference" id={`${id}-reference`} required={cash} maxLength={60} />}
          <p className="muted">{cash ? `They paid in cash. Send the money first${r.order.phone ? `, their number is ${phone(r.order.phone)}` : ""}.` : "Razorpay sends it back to where they paid from."}</p>
          <Trouble of={problem} />
          <div className="pair"><Button kind="danger" onClick={() => { clear(); setDeclining(true); }}>Decline</Button><Button kind={first ? "primary" : "quiet"} type="submit" busy={busy}>{cash ? "I sent it" : "Refund"}</Button></div>
        </form>
      )}</div>
    </section>
  );
}
