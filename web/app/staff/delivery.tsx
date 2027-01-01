import { useRevalidator } from "react-router";
import { useLive } from "../lib/live";
import { load } from "../lib/load.server";
import { rupees } from "../lib/money";
import { send, useAction } from "../lib/send";
import type { Order } from "../lib/types";
import { hours, day, photo } from "../lib/words";
import { Button, Field, Head, LinkButton, Trouble } from "../ui";
import { WHY } from "./act";
import { Why } from "./order";
import type { Route } from "./+types/delivery";

export const meta = ({ params }: Route.MetaArgs) => [{ title: `${params.number} | MetroBloom` }, { name: "robots", content: "noindex" }];
export const loader = async ({ request, params }: Route.LoaderArgs) => ({ order: await load<Order>(request, `/delivery/orders/${encodeURIComponent(params.number)}`) });

export default function Delivery({ loaderData: { order: o } }: Route.ComponentProps) {
  const { run, busy, problem } = useAction(), fresh = useRevalidator(), a = o.address, cash = o.to_collect_paise ?? 0, out = o.status === "out_for_delivery";
  const act = (what: string, body?: object) => run(async () => { try { await send("POST", `/delivery/orders/${o.number}/${what}`, body); } finally { await fresh.revalidate(); } });
  const locked = out && o.code_locked;
  useLive();
  if (!a) return (
    <section className="panel finished"><h1 className="t32">{o.status === "delivered" ? "Delivered" : o.status === "delivery_failed" ? "Not delivered" : "This order is no longer with you"}</h1>
      <p>{o.status === "delivered" ? (o.payment_method === "cod" ? `Hand ${rupees(o.total_paise)} to the shop.` : "It was already paid.") : o.status === "delivery_failed" ? `${WHY[o.reason ?? "other"]}. Bring the plants back to the shop.` : "The shop changed it."}</p>
      <LinkButton to="/deliver" kind="primary">Next delivery</LinkButton></section>
  );
  return (
    <div className="column-form">
      <Head title={`${a.line1}, ${a.line2}`} back={["Deliveries", "/deliver"]} note={`${day(o.slot.starts_at)}, ${hours(o.slot)}`} />
      <section className="panel" aria-label="Where to go"><p className="t20">{o.customer_name}</p><p>{a.pincode}{a.landmark && `, near ${a.landmark}`}</p><p className="muted">{o.number}</p>
        <div className="pair"><a className="btn btn-quiet" data-ui="button" href={`tel:${o.phone}`}><span>Call</span></a><a className="btn btn-quiet" data-ui="button" target="_blank" rel="noreferrer" href={`https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(`${a.line1}, ${a.line2}, ${a.pincode}`)}`}><span>Map</span></a></div></section>
      <section className="panel"><h2 className="t20">What to hand over</h2><ul className="lines">{o.items.map((i) => <li key={i.id}><span className="pic">{i.photo && <img src={photo(i.photo)} alt="" />}</span><div><p className="t20">{i.name}</p><p className="muted">{i.label}</p></div><p className="t20 num">{i.qty}</p></li>)}</ul></section>
      <section className="panel pay" aria-label="Payment and code">
        <p className="muted">{cash ? "Collect in cash" : "Already paid"}</p><p className="t32 num">{cash ? rupees(cash) : "Take no cash"}</p>
        {!out ? <><Trouble of={problem} /><Button kind="primary" busy={busy} onClick={() => act("start")}>Start delivery</Button><p className="muted">The customer gets their code when you start.</p></>
          : locked ? <p className="b">The code was wrong 5 times. Call the shop to finish this order.</p> : (
            <form className="ask" onSubmit={(e) => { e.preventDefault(); act("complete", { code: new FormData(e.currentTarget).get("code"), cash_paise: cash }); }}>
              <Field label="Code from the customer" name="code" inputMode="numeric" autoComplete="off" maxLength={4} pattern="[0-9]{4}" title="4 digits" required className="digits" error={problem?.code === "wrong_code" ? problem.message : undefined} />
              {cash > 0 && <label className="tick"><input type="checkbox" name="cash" required />I have {rupees(cash)} in my hand</label>}
              {problem?.code !== "wrong_code" && <Trouble of={problem} />}
              <Button kind="primary" type="submit" busy={busy}>Delivered</Button>
            </form>)}
      </section>
      {out && <details className="panel"><summary>I could not deliver this</summary><form className="ask" onSubmit={(e) => { e.preventDefault(); act("fail", { reason: new FormData(e.currentTarget).get("reason") }); }}><Why /><Button kind="danger" type="submit" busy={busy}>Bring it back</Button></form></details>}
    </div>
  );
}
