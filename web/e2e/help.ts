import { createHmac } from "node:crypto";
import { existsSync, readFileSync } from "node:fs";
import { expect, type BrowserContext, type Page } from "@playwright/test";

export const API = "http://127.0.0.1:8001", HERE = "http://localhost:5174";
type Person = { token: string; totp: string | null; phone: string; id: number };
export const people = (): Record<string, Person> => (existsSync("e2e/.people.json") ? JSON.parse(readFileSync("e2e/.people.json", "utf8")) : {});

export async function api(token: string | null, method: string, path: string, body?: unknown, headers = {}) {
  const file = body instanceof FormData;
  const r = await fetch(`${API}/api/v1${path}`, { method, headers: { origin: HERE, ...(token ? { cookie: `mb_session=${token}` } : {}), ...(file || !body ? {} : { "Content-Type": "application/json" }), ...headers }, body: file ? body : body ? JSON.stringify(body) : undefined });
  const json = await r.json();
  if (!r.ok) throw new Error(`${method} ${path}: ${r.status} ${JSON.stringify(json)}`);
  return json;
}
export const newCustomer = async (): Promise<{ token: string; phone: string }> => (await fetch(`${API}/test/customer`, { method: "POST", headers: { origin: HERE } })).json();
export const cookie = (name: string, value: string) => ({ name, value, url: HERE });
export const as = (context: BrowserContext, token: string) => context.addCookies([cookie("mb_session", token)]);
export const ready = async (page: Page) => { await page.waitForLoadState("networkidle"); await page.evaluate(() => document.fonts.ready); };
export const sizeOf = async (slug: string, at = 0) => (await api(null, "GET", `/plants/${slug}`)).sizes[at];
export const fillCart = (page: Page, lines: { size_id: number; qty: number }[]) => page.addInitScript((l) => { if (!sessionStorage.filled) { sessionStorage.filled = 1; localStorage.cart = JSON.stringify(l); } }, lines);

export async function addAddress(token: string, pincode = "560038") {
  return api(token, "POST", "/addresses", { name: "Ananya", phone: "9845012345", line1: "14, 2nd Cross", line2: "Indiranagar", landmark: "", pincode });
}
type Stage = "placed" | "confirmed" | "packed" | "out" | "delivered" | "failed" | "rejected";
/** An order taken as far as `stage`, through the same steps people take. */
export async function order(token: string, stage: Stage = "placed", { online = false, slug = "marigold", pincode = "560038" } = {}): Promise<any> {
  const who = people(), [shop, rider] = pincode === "560038" ? [who.Meera, who.Ravi] : [who.Kiran, who.Joseph];
  const address = await addAddress(token, pincode), items = [{ size_id: (await sizeOf(slug)).id, qty: 1 }];
  const quote = await api(token, "POST", "/quote", { pincode, items });
  let o = await api(token, "POST", "/orders", { items, address_id: address.id, payment_method: online ? "razorpay" : "cod", expected_total_paise: quote.total_paise }, { "Idempotency-Key": crypto.randomUUID() });
  if (online) { const p = await (await fetch(`http://127.0.0.1:8002/pay/${o.pay.order_id}`, { method: "POST" })).json(); o = await api(token, "POST", "/payments/verify", { razorpay_order_id: o.pay.order_id, razorpay_payment_id: p.id, razorpay_signature: await sign(`${o.pay.order_id}|${p.id}`) }); }
  const staff = (action: string, body = {}) => api(shop.token, "POST", `/staff/orders/${o.number}/${action}`, body), ride = (action: string, body = {}) => api(rider.token, "POST", `/delivery/orders/${o.number}/${action}`, body);
  if (stage === "rejected") await staff("reject", { reason: "The plants were damaged" });
  const far = ["placed", "confirmed", "packed", "out", "delivered", "failed"].indexOf(stage);
  if (far >= 1) await staff("confirm");
  if (far >= 2) await staff("pack");
  if (far >= 3) { await staff("assign", { rider_id: rider.id }); await ride("start"); }
  if (stage === "delivered") await ride("complete", { code: (await api(token, "GET", `/orders/${o.number}`)).code, cash_paise: online ? 0 : o.total_paise });
  if (stage === "failed") await ride("fail", { reason: "not_home" });
  return api(token, "GET", `/orders/${o.number}`);
}
export async function sign(text: string) {
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode("secret"), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return Buffer.from(await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(text))).toString("hex");
}
/** What the owner's authenticator app shows now. */
export function totp(secret: string) {
  const bits = [...secret].map((c) => "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567".indexOf(c).toString(2).padStart(5, "0")).join(""), key = Buffer.from(bits.match(/.{8}/g)!.map((b) => parseInt(b, 2))), step = Buffer.alloc(8);
  step.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30_000)));
  const h = createHmac("sha1", key).update(step).digest();
  return String((h.readUInt32BE(h[19] & 15) & 0x7fffffff) % 1e6).padStart(6, "0");
}
/** Stands in for Razorpay's own window: pays at once, or closes if `pays` is false. */
export async function fakeRazorpay(page: Page, pays = true) {
  await page.exposeFunction("signForTest", sign);
  await page.route("https://checkout.razorpay.com/**", (r) => r.fulfill({ contentType: "text/javascript", body: `window.Razorpay = class { constructor(o) { this.o = o } async open() {
    if (!${pays}) return this.o.modal.ondismiss();
    const p = await (await fetch("http://127.0.0.1:8002/pay/" + this.o.order_id, { method: "POST" })).json();
    this.o.handler({ razorpay_payment_id: p.id, razorpay_order_id: this.o.order_id, razorpay_signature: await signForTest(this.o.order_id + "|" + p.id) }) } }` }));
}
export { expect };
