import { writeFileSync } from "node:fs";
import { addAddress, api, newCustomer, order, people, sizeOf } from "./help";

/** One customer with an order in every state, for the design checks. */
export default async function setup() {
  const me = await newCustomer(), stranger = await newCustomer(), t = me.token;
  const [delivered, rejected, out, placed] = [await order(t, "delivered", { online: true }), await order(t, "rejected"), await order(t, "out", { slug: "snake-plant" }), await order(t, "placed", { slug: "areca-palm" })];
  const size = await sizeOf("croton"), address = await addAddress(t), items = [{ size_id: size.id, qty: 1 }];
  const paying = await api(t, "POST", "/orders", { items, address_id: address.id, payment_method: "razorpay", expected_total_paise: size.price_paise + 4900 }, { "Idempotency-Key": crypto.randomUUID() });
  for (const a of (await api(t, "GET", "/addresses")).slice(1)) await api(t, "DELETE", `/addresses/${a.id}`);
  const next = async (...a: [Parameters<typeof order>[1], Parameters<typeof order>[2]]) => order((await newCustomer()).token, ...a); // one customer may have only 5 open orders
  const [waiting, packed, failed, carrying] = [await next("placed", { slug: "hibiscus", online: true }), await next("packed", { slug: "croton" }), await next("failed", { slug: "jasmine", online: true }), await next("out", { slug: "lemon-tree" })];
  await next("confirmed", { slug: "hibiscus" }); await next("placed", { slug: "rubber-plant", pincode: "560041" }); await next("delivered", { slug: "lemon-tree" });
  const given = await next("packed", { slug: "croton", online: true }); await api(people().Meera.token, "POST", `/staff/orders/${given.number}/assign`, { rider_id: people().Ravi.id });
  for (const online of [true, false]) { const back = await next("delivered", { slug: "croton", online }); await api(people().Meera.token, "POST", `/staff/orders/${back.number}/refund-request`, { amount_paise: 5000, reason: "Two leaves were broken when it arrived" }); }
  const gone = await next("delivered", { slug: "croton" }); await api(people().Meera.token, "POST", `/staff/orders/${gone.number}/refund-request`, { amount_paise: 5000, reason: "The pot was cracked" });
  await api(people().Asha.token, "POST", `/refunds/${(await api(people().Asha.token, "GET", "/refunds")).at(-1).id}/decline`, { reason: "The photo shows the pot is fine" });
  for (const [source, title, place, detail] of [["browser", "TypeError: Cannot read properties of undefined (reading 'price_paise')", "/checkout", "at Checkout (https://metrobloom.in/assets/checkout-Dq81xk2.js:1:4821)\n    at renderWithHooks (https://metrobloom.in/assets/index-B7c0pQ.js:9:44120)"], ["website", "RangeError: Invalid time value", "/orders", "at day (/srv/metrobloom/web/build/server/index.js:2210:14)"]]) await api(null, "POST", "/crashes", { source, title, place, detail });
  const { plants: [plant] } = await api(people().Meera.token, "GET", "/staff/plants?q=lemon"), [category] = await api(people().Meera.token, "GET", "/staff/categories");
  const person = (await api(people().Asha.token, "GET", "/staff"))[0].id;
  writeFileSync("e2e/.orders.json", JSON.stringify({ token: t, stranger: stranger.token, delivered: delivered.number, rejected: rejected.number, out: out.number, placed: placed.number, paying: paying.number, waiting: waiting.number, packed: packed.number, given: given.number, failed: failed.number, carrying: carrying.number, plant: plant.id, person, category: category.id, sizes: [(await sizeOf("rubber-plant", 1)).id, (await sizeOf("snake-plant", 1)).id, (await sizeOf("orange-tree", 1)).id] }));
}
