import { test, type Browser } from "@playwright/test";
import { API, api, as, expect, HERE, newCustomer, order, people, ready } from "./help";

const SOON = { timeout: 2_000 };
/** A page in its own browser, already connected. */
async function open(browser: Browser, token: string, url: string) {
  const context = await browser.newContext({ baseURL: HERE }); await as(context, token); const page = await context.newPage(), connected = page.waitForResponse("**/api/v1/live");
  await page.goto(url); await ready(page); await connected; await page.waitForTimeout(500); return page;
}
test("the customer, the shop and the delivery person all see each step within two seconds", async ({ browser }) => {
  const me = await newCustomer(), o = await order(me.token), step = (what: string, body = {}) => api(people().Meera.token, "POST", `/staff/orders/${o.number}/${what}`, body);
  const [mine, shop, bag] = await Promise.all([open(browser, me.token, `/orders/${o.number}`), open(browser, people().Asha.token, `/staff/orders/${o.number}`), open(browser, people().Ravi.token, "/deliver")]);
  await step("confirm"); await expect(mine.locator("h1")).toHaveText("The shop has your order", SOON); await expect(shop.getByRole("button", { name: "Packed" })).toBeVisible(SOON);
  await step("pack"); await expect(shop.getByRole("button", { name: "Packed" })).toHaveCount(0, SOON);
  const ravi = (await api(people().Ravi.token, "GET", "/me")).id; await expect(bag.locator(`a[href="/deliver/${o.number}"]`)).toHaveCount(0);
  await step("assign", { rider_id: ravi }); await expect(bag.locator(`a[href="/deliver/${o.number}"]`)).toBeVisible(SOON);
  for (const p of [mine, shop, bag]) await p.context().close();
});
test("a second tab shares the connection, and takes it over when the first closes", async ({ context }) => {
  const me = await newCustomer(), o = await order(me.token); await as(context, me.token); let opened = 0; context.on("request", (r) => { if (r.url().endsWith("/live")) opened++; });
  const a = await context.newPage(), b = await context.newPage(); for (const p of [a, b]) { await p.goto(`/orders/${o.number}`); await ready(p); } await b.waitForTimeout(500); expect(opened).toBe(1);
  await api(people().Meera.token, "POST", `/staff/orders/${o.number}/confirm`, {}); for (const p of [a, b]) await expect(p.locator("h1")).toHaveText("The shop has your order", SOON);
  const again = b.waitForResponse("**/api/v1/live"); await a.close(); await again; await b.waitForTimeout(300);
  await api(people().Meera.token, "POST", `/staff/orders/${o.number}/reject`, { reason: "The plant is damaged" }).catch(() => api(me.token, "POST", `/orders/${o.number}/cancel`)); await expect(b.locator("h1")).not.toHaveText("The shop has your order", SOON);
});
test("nobody connects without logging in", async () => { expect((await fetch(`${API}/api/v1/live`)).status).toBe(401); });
