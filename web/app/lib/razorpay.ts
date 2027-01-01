import { Problem, send } from "./send";
import type { MyOrder } from "./types";

type Paid = { razorpay_payment_id: string; razorpay_order_id: string; razorpay_signature: string };
declare global { interface Window { Razorpay?: new (o: object) => { open(): void } } }

const script = () => window.Razorpay ? Promise.resolve() : new Promise<void>((done, fail) => {
  const s = document.createElement("script");
  s.src = import.meta.env.VITE_PAY_SCRIPT ?? "https://checkout.razorpay.com/v1/checkout.js"; // only the preview changes this
  s.onload = () => done();
  s.onerror = () => { s.remove(); fail(new Problem(0, "offline", "The payment page did not load. Please check your internet and try again.")); };
  document.head.append(s);
});

/** Opens Razorpay's window. Resolves to the order once it has closed, whether or not it was paid. */
export async function payOnline(o: MyOrder): Promise<void> {
  if (!o.pay) return;
  await script();
  const paid = await new Promise<Paid | null>((done) => new window.Razorpay!({
    key: o.pay!.key, order_id: o.pay!.order_id, amount: o.total_paise, currency: "INR", name: "MetroBloom", description: o.number,
    prefill: { name: o.customer_name, contact: o.phone ?? "" }, theme: { color: "#ff5500" }, handler: done, modal: { ondismiss: () => done(null) },
  }).open());
  if (paid) await send("POST", "/payments/verify", paid);
}
