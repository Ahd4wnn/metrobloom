import { useState } from "react";
import { useRevalidator } from "react-router";
import { load } from "../lib/load.server";
import { rupees } from "../lib/money";
import { send, useAction } from "../lib/send";
import { count, stamp, date } from "../lib/words";
import { Button, Field, Head, Price, Trouble } from "../ui";
import { paise } from "./act";
import { useMe } from "./frame";
import type { Route } from "./+types/cash";

type With = { rider_id: number; rider: string; shop_id: number; shop: string; paise: number; orders: { number: string; paise: number; delivered_at: string }[] };
type Done = { id: number; expected_paise: number; received_paise: number; difference_paise: number; note: string; at: string; rider: string; shop: string };
export const meta = () => [{ title: "Cash | MetroBloom" }, { name: "robots", content: "noindex" }];
export const loader = ({ request }: Route.LoaderArgs) => load<{ with_riders: With[]; handovers: Done[] }>(request, "/staff/cash");
export const gap = (paise: number) => (paise === 0 ? "Exact" : `${rupees(Math.abs(paise))} ${paise < 0 ? "short" : "over"}`);

export default function Cash({ loaderData: { with_riders, handovers } }: Route.ComponentProps) {
  const total = with_riders.reduce((n, w) => n + w.paise, 0), many = useMe().role === "owner";
  return (
    <>
      <Head title="Cash" note={total ? "When a delivery person gives you their cash, count it and record it here." : "Everything has been handed over."} />
      {with_riders.map((w, i) => <Handover key={`${w.rider_id}-${w.shop_id}-${w.orders.length}`} w={w} first={i === 0} shop={many} />)}
      <section className="panel">
        <h2 className="t24">Already handed over</h2>
        {handovers.length === 0 ? <p className="muted">Nothing yet.</p> : (
          <table className="stack"><thead><tr><th>When</th><th>From</th><th>Shop</th><th>Note</th><th className="r">Received</th><th className="r">Difference</th></tr></thead>
            <tbody>{handovers.map((h) => <tr key={h.id}><td>{date(h.at)}, {stamp(h.at).split(", ")[1]}</td><td className="b">{h.rider}</td><td>{h.shop}</td><td className="long">{h.note || "None"}</td><td className="r"><Price paise={h.received_paise} /></td><td className={`r ${h.difference_paise ? "b" : ""}`}>{gap(h.difference_paise)}</td></tr>)}</tbody></table>
        )}
      </section>
    </>
  );
}

function Handover({ w, first, shop }: { w: With; first: boolean; shop: boolean }) {
  const [got, setGot] = useState(String(w.paise / 100)), { run, busy, problem } = useAction(), fresh = useRevalidator(), off = got !== "" && paise(got) !== w.paise;
  return (
    <section className="panel task" aria-label={`Cash from ${w.rider}`}>
      <div><h2 className="t24">{w.rider} has {rupees(w.paise)}</h2>
      <p className="muted">From {count(w.orders.length, "order")}{shop && ` in ${w.shop}`}: {w.orders.slice(0, 3).map((o) => o.number).join(", ")}{w.orders.length > 3 && ` and ${w.orders.length - 3} more`}</p></div>
      <form className="ask" onSubmit={(e) => { e.preventDefault(); const note = new FormData(e.currentTarget).get("note") ?? ""; run(async () => { try { await send("POST", "/staff/cash/handover", { rider_id: w.rider_id, order_numbers: w.orders.map((o) => o.number), received_paise: paise(got), note }); } finally { await fresh.revalidate(); } }); }}>
        <Field label="Cash you counted, ₹" name="got" id={`got-${w.rider_id}-${w.shop_id}`} type="number" min={0} step="0.01" required value={got} onChange={(e) => setGot(e.target.value)} />
        {off && <Field label={`Why is it ${gap(paise(got) - w.paise)}?`} name="note" id={`note-${w.rider_id}-${w.shop_id}`} required maxLength={200} />}
        <Trouble of={problem} />
        <Button kind={first ? "primary" : "quiet"} type="submit" busy={busy}>Record cash</Button>
      </form>
    </section>
  );
}
