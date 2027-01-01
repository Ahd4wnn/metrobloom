import { useRef, useState } from "react";
import { useNavigate, useRevalidator } from "react-router";
import { emptyCart, useCart } from "../lib/cart";
import { load, pincodeOf } from "../lib/load.server";
import { rupees } from "../lib/money";
import { payOnline } from "../lib/razorpay";
import { Problem, send, useAction, useAnswer } from "../lib/send";
import type { Address, MyOrder, Quote } from "../lib/types";
import { count } from "../lib/words";
import { Button, Field, LinkButton, Price, ShopFrame, Trouble } from "../ui";
import type { Route } from "./+types/checkout";

export const meta = () => [{ title: "Checkout | MetroBloom" }, { name: "robots", content: "noindex" }];
export const loader = async ({ request }: Route.LoaderArgs) => ({ addresses: await load<Address[]>(request, "/addresses"), pincode: pincodeOf(request) });

export default function Checkout({ loaderData: { addresses, pincode } }: Route.ComponentProps) {
  const cart = useCart(), navigate = useNavigate(), fresh = useRevalidator(), { run, busy, problem } = useAction();
  const [address, setAddress] = useState<number | "new">(() => (addresses.find((a) => a.pincode === pincode) ?? addresses[0])?.id ?? "new");
  const [typed, setTyped] = useState(pincode ?? ""), [method, setPay] = useState<"razorpay" | "cod">("razorpay");
  const [again, setAgain] = useState(0);
  const attempt = useRef({ body: "", key: "" }), left = useRef(false);
  const to = address === "new" ? typed : addresses.find((a) => a.id === address)?.pincode ?? "", ready = /^[1-9]\d{5}$/.test(to);

  const asked = useAnswer(JSON.stringify([to, cart, again]), ready && cart?.length ? async () => {
    return { to, quote: await send<Quote>("POST", "/quote", { pincode: to, items: cart }) };
  } : null);
  const offer = asked.value?.to === to ? asked.value : null, pay = offer && !offer.quote.online ? "cod" : offer?.quote.cod_allowed ? method : "razorpay";

  function submit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget), q = offer?.quote;
    if (!q) return;
    run(async () => {
      let id = address;
      if (id === "new") {
        id = (await send<Address>("POST", "/addresses", Object.fromEntries(["name", "phone", "line1", "line2", "landmark", "pincode"].map((k) => [k, form.get(k)])))).id;
        setAddress(id); await fresh.revalidate();
      }
      const body = { items: cart, address_id: id, payment_method: pay, expected_total_paise: q.total_paise }, text = JSON.stringify(body);
      // The same choices keep the same key, so pressing again after a lost connection never makes a second order.
      if (attempt.current.body !== text) attempt.current = { body: text, key: crypto.randomUUID() };
      let o: MyOrder;
      try { o = await send<MyOrder>("POST", "/orders", body, { "Idempotency-Key": attempt.current.key }); }
      catch (e) {
        if (e instanceof Problem && ["price_changed", "out_of_stock", "slot_full", "cod_not_allowed"].includes(e.code)) setAgain((n) => n + 1);
        throw e;
      }
      left.current = true; document.cookie = `pincode=${to}; path=/; max-age=31536000; samesite=lax`;
      emptyCart();
      if (o.pay) await payOnline(o).catch(() => {}); // the order page shows what happened, and lets them try again
      navigate(`/orders/${o.number}`);
    });
  }

  if (cart && !cart.length && !left.current && !busy) return <ShopFrame><div className="column empty-page"><h1 className="t56">Your cart is empty</h1><p>Add a plant first, then come back.</p><LinkButton to="/#plants" kind="primary">See the plants</LinkButton></div></ShopFrame>;
  const q = offer?.quote, out = !!q?.unavailable.length, fields = problem?.extra.fields ?? {};
  return (
    <ShopFrame>
      <div className="column">
        <h1 className="t56">Checkout</h1>
        <form onSubmit={submit}>
          {addresses.length === 0 ? <h2 className="t24 where">Where to?</h2> : <fieldset className="choice choice-2">
            <legend className="t24">Where to?</legend>
            {addresses.map((a) => <label key={a.id} data-ui="choice"><input type="radio" name="address" checked={address === a.id} onChange={() => setAddress(a.id)} /><span className="b">{a.line1}</span><span>{a.line2}, {a.pincode}</span></label>)}
            <label data-ui="choice"><input type="radio" name="address" checked={address === "new"} onChange={() => setAddress("new")} /><span className="b">New address</span><span>In Bangalore</span></label>
          </fieldset>}
          {address === "new" && <AddressFields errors={fields} pincode={typed} onPincode={setTyped} />}
          {!ready ? <p className="muted waiting">Enter your pincode to see the total.</p> : asked.fresh && asked.problem ? <div className="waiting"><Trouble of={asked.problem} />{asked.problem.code !== "not_served" && <Button onClick={() => setAgain(again + 1)}>Try again</Button>}</div> : !offer ? <p className="muted waiting">Checking your pincode</p> : <>
            <section className="soon"><h2 className="t24">When?</h2><p>{q!.full ? "Every delivery in the next 3 days is taken. Please try again tomorrow." : "In 24 to 72 hours. The shop picks the day and tells you on WhatsApp."}</p></section>
            <fieldset className={q!.online ? "choice choice-2" : "choice"}>
              <legend className="t24">How will you pay?</legend>
              {q!.online && <label data-ui="choice"><input type="radio" name="pay" checked={pay === "razorpay"} onChange={() => setPay("razorpay")} /><span className="b">Pay online</span><span>UPI, card or net banking</span></label>}
              <label data-ui="choice"><input type="radio" name="pay" disabled={!q!.cod_allowed} checked={pay === "cod"} onChange={() => setPay("cod")} /><span className="b">Cash on delivery</span><span>{q!.cod_allowed ? "Pay at your door" : q!.cod_reason === "over_limit" ? `Up to ${rupees(q!.cod_limit_paise)}` : "Not available for you"}</span></label>
            </fieldset>
            <dl className="bill">
              {q!.lines.map((l) => <div key={l.size_id}><dt>{l.name}, {l.label.toLowerCase()}{l.qty > 1 && ` × ${l.qty}`}</dt><dd>{l.ok ? <Price paise={l.price_paise * l.qty} /> : l.available ? `Only ${l.available} left` : "Sold out"}</dd></div>)}
              <div><dt>Delivery</dt><dd>{q!.delivery_paise ? <Price paise={q!.delivery_paise} /> : "Free"}</dd></div>
              <div className="bill-total"><dt>Total</dt><dd><Price paise={q!.total_paise} /></dd></div>
            </dl>
            <Trouble of={problem} />
            <div className="act act-stack">
              {out ? <LinkButton to="/cart" kind="primary">Fix your cart</LinkButton> : <Button kind="primary" type="submit" busy={busy} disabled={q!.full || !asked.fresh}>{pay === "razorpay" ? `Pay ${rupees(q!.total_paise)}` : "Place order"}</Button>}
              <p className="muted">{out ? `${count(q!.unavailable.length, "plant")} in your cart cannot be delivered.` : "You can cancel until the shop packs your plants."}</p>
            </div>
          </>}
        </form>
      </div>
    </ShopFrame>
  );
}

type Errors = Record<string, string>;
export function AddressFields({ errors, pincode, onPincode }: { errors: Errors; pincode?: string; onPincode?: (v: string) => void }) {
  return (
    <section className="fields" aria-label="New address">
      <Field label="Full name" name="name" autoComplete="name" required maxLength={60} error={errors.name} /><Field label="Phone for delivery" name="phone" type="tel" autoComplete="tel" required maxLength={20} error={errors.phone} />
      <Field label="House and street" name="line1" autoComplete="address-line1" required maxLength={120} error={errors.line1} /><Field label="Area" name="line2" autoComplete="address-line2" required maxLength={120} error={errors.line2} />
      <Field label="Pincode" name="pincode" inputMode="numeric" autoComplete="postal-code" required maxLength={6} pattern="[1-9][0-9]{5}" title="6 digits" error={errors.pincode} {...(onPincode ? { value: pincode, onChange: (e: React.ChangeEvent<HTMLInputElement>) => onPincode(e.target.value.trim()) } : {})} /><Field label="Landmark (optional)" name="landmark" maxLength={120} error={errors.landmark} />
    </section>
  );
}
