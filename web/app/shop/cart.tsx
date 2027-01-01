import { useState } from "react";
import { Link } from "react-router";
import { setQty, useCart } from "../lib/cart";
import { pincodeOf } from "../lib/load.server";
import { rupees } from "../lib/money";
import { send, useAnswer } from "../lib/send";
import type { Quote } from "../lib/types";
import { photo } from "../lib/words";
import { Button, LinkButton, Price, ShopFrame, Stepper, Trouble } from "../ui";
import type { Route } from "./+types/cart";

export const meta = () => [{ title: "Cart | MetroBloom" }, { name: "robots", content: "noindex" }];
export const loader = ({ request }: Route.LoaderArgs) => ({ pincode: pincodeOf(request) });

export default function Cart({ loaderData: { pincode } }: Route.ComponentProps) {
  const cart = useCart(), [again, setAgain] = useState(0);
  const ask = (code: string | null) => send<Quote>("POST", "/quote", { pincode: code, items: cart });
  // A pincode we no longer serve must not hide the cart.
  const { value: quote, problem = null } = useAnswer(JSON.stringify([cart, pincode, again]), cart?.length ? () => ask(pincode).catch((e) => (e.code === "not_served" ? ask(null) : Promise.reject(e))) : null);

  if (cart && !cart.length) return (
    <ShopFrame><div className="column empty-page"><h1 className="t56">Your cart is empty</h1><p>Plants you add will wait here.</p><LinkButton to="/#plants" kind="primary">See the plants</LinkButton></div></ShopFrame>
  );
  const short = quote?.lines.some((l) => !l.ok), missing = quote?.unavailable.filter((id) => !quote.lines.some((l) => l.size_id === id)) ?? [];
  return (
    <ShopFrame>
      <div className="column">
        <h1 className="t56">Your cart</h1>
        {!quote ? <div className="waiting" aria-live="polite">{problem ? <><Trouble of={problem} /><Button onClick={() => setAgain(again + 1)}>Try again</Button></> : <p className="muted">Checking prices and stock</p>}</div> : <>
          <ul className="lines">
            {quote.lines.filter((l) => cart?.some((c) => c.size_id === l.size_id)).map((l) => {
              const qty = cart?.find((c) => c.size_id === l.size_id)?.qty ?? l.qty, out = l.available === 0;
              return (
                <li key={l.size_id} className={out ? "gone" : undefined}>
                  <Link className="pic" to={`/p/${l.slug}`} tabIndex={-1} aria-hidden="true">{l.photo && <img src={photo(l.photo)} alt="" />}</Link>
                  <div><Link className="t20" to={`/p/${l.slug}`}>{l.name}</Link><p className="muted">{l.label}, {l.height_cm} cm</p><p className="b">{out ? "Sold out near you" : l.ok ? <Price paise={l.price_paise * qty} /> : `Only ${l.available} left. Please take fewer.`}</p></div>
                  {out ? <Button aria-label={`Remove ${l.name}`} onClick={() => setQty(l.size_id, 0)}>Remove</Button> : <Stepper name={l.name} value={qty} max={Math.min(20, l.available ?? 20)} onChange={(n) => setQty(l.size_id, n)} />}
                </li>
              );
            })}
            {missing.map((id) => <li key={id} className="gone"><span className="pic" /><p>We no longer sell this plant.</p><Button onClick={() => setQty(id, 0)}>Remove</Button></li>)}
          </ul>
          <Bill q={quote} to={pincode} />
          <div className="act act-stack">
            {short || missing.length ? <Button kind="primary" disabled>Checkout</Button> : <LinkButton to="/checkout" kind="primary">Checkout</LinkButton>}
            <p className="muted">{short || missing.length ? "Please change the plants marked above first." : !quote.online ? "You pay in cash at your door." : quote.cod_allowed ? "You can pay online or in cash at your door." : quote.cod_reason === "over_limit" ? `Orders above ${rupees(quote.cod_limit_paise)} are paid online.` : "This order is paid online."}</p>
          </div>
        </>}
      </div>
    </ShopFrame>
  );
}

export function Bill({ q, to }: { q: Quote; to?: string | null }) {
  return (
    <dl className="bill">
      <div><dt>Plants</dt><dd><Price paise={q.items_paise} /></dd></div>
      <div><dt>Delivery{to && ` to ${to}`}</dt><dd>{q.delivery_paise ? <Price paise={q.delivery_paise} /> : "Free"}</dd></div>
      <div className="bill-total"><dt>Total</dt><dd><Price paise={q.total_paise} /></dd></div>
    </dl>
  );
}
