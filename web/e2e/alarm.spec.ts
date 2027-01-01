import { test, type Page } from "@playwright/test";
import { API, api, as, expect, HERE, newCustomer, order, people, ready } from "./help";

/** Counts the notes the browser really plays. */
const listen = (page: Page) => page.addInitScript(() => { const w = window as any, play = OscillatorNode.prototype.start; w.notes = 0; w.rings = []; OscillatorNode.prototype.start = function (...a) { w.notes++; if (Date.now() - (w.rings.at(-1) ?? 0) > 1_000) w.rings.push(Date.now()); return play.apply(this, a); }; });
const notes = (page: Page) => page.evaluate(() => (window as any).notes as number);
/** Other tests make orders all the time, so these decide for themselves what is waiting. */
async function waiting(page: Page, orders: string[]) {
  const now = { orders };
  await page.route("**/api/v1/alerts", (r) => r.fulfill({ json: { orders: now.orders.map((number) => ({ number, shop: "Indiranagar", plants: "Areca palm" })), key: null } }));
  return now;
}
/** As if the last ring was a minute ago. */
const minutePassed = (page: Page) => page.evaluate(() => { localStorage.rang = Date.now() - 60_000; });
const strip = (page: Page) => page.getByRole("status", { name: "Order alerts" });

test("the dashboard rings once a minute until every order is confirmed, on any page", async ({ page, context }) => {
  test.setTimeout(180_000);
  await as(context, people().Meera.token); await listen(page); const now = await waiting(page, ["MB-000901"]);
  await page.goto("/staff/stock"); await ready(page); await expect(strip(page)).toContainText("Hear a sound"); expect(await notes(page)).toBe(0);
  await page.getByRole("button", { name: "Turn on" }).click(); await expect.poll(() => notes(page)).toBeGreaterThan(0); // the test chime
  await expect(strip(page)).toContainText("For notifications too"); await page.getByRole("button", { name: "OK", exact: true }).click(); // this browser refuses notifications
  await expect(strip(page)).toContainText("1 order is waiting to be confirmed"); await expect(strip(page)).toContainText("MB-000901, Areca palm, Indiranagar");
  await expect.poll(() => page.evaluate(() => (window as any).rings.length), { timeout: 70_000 }).toBe(2); // rings again by itself
  const [first, second] = await page.evaluate(() => (window as any).rings as number[]); expect(second - first).toBeGreaterThan(59_000); expect(second - first).toBeLessThan(63_000);

  await page.getByRole("button", { name: "Quiet for 10 min" }).click(); await expect(strip(page)).toHaveCount(0);
  let before = await notes(page); await minutePassed(page); await page.waitForTimeout(17_000); expect(await notes(page)).toBe(before);
  await page.evaluate(() => { localStorage.rang = Date.now(); }); now.orders = ["MB-000901", "MB-000902"]; await expect.poll(() => notes(page), { timeout: 17_000 }).toBeGreaterThan(before); // a new order rings at once
  await expect(strip(page)).toContainText("MB-000902");

  now.orders = []; await expect(strip(page)).toHaveCount(0, { timeout: 17_000 });
  before = await notes(page); await minutePassed(page); await page.waitForTimeout(17_000); expect(await notes(page)).toBe(before);
});
test("two open tabs ring once, and the second takes over when the first closes", async ({ page, context }) => {
  test.setTimeout(90_000); await as(context, people().Meera.token); await context.addInitScript(() => { localStorage.alarm = "on"; });
  const second = await context.newPage();
  for (const p of [page, second]) { await listen(p); await waiting(p, ["MB-000901"]); await p.goto("/staff/stock"); await ready(p); await p.locator("h1").click(); }
  await expect.poll(() => notes(page), { timeout: 17_000 }).toBeGreaterThan(0); await minutePassed(page); await page.waitForTimeout(17_000); expect(await notes(second)).toBe(0);
  await minutePassed(second); await page.close(); await expect.poll(() => notes(second), { timeout: 17_000 }).toBeGreaterThan(0);
});
test("a new order shows on the orders page by itself, and turning alerts off is remembered", async ({ page, context }) => {
  await as(context, people().Kiran.token); await context.addInitScript(() => { localStorage.alarm ??= "on"; }); await listen(page); const connected = page.waitForResponse("**/api/v1/live"); await page.goto("/staff/orders"); await ready(page); await connected; await page.locator("main").click({ position: { x: 4, y: 4 } }); await page.waitForTimeout(4_000); // past the ring for the orders that already wait
  const before = await notes(page), o = await order((await newCustomer()).token, "placed", { pincode: "560041" }); await expect(page.getByText(o.number).first()).toBeVisible({ timeout: 2_000 }); await expect.poll(() => notes(page), { timeout: 4_000 }).toBeGreaterThan(before);
  await page.getByRole("button", { name: "Turn off order alerts" }).click(); await expect(strip(page)).toHaveCount(0); await page.reload(); await ready(page);
  await expect(page.getByRole("button", { name: "Turn on order alerts" })).toBeVisible(); await expect(strip(page)).toHaveCount(0);
});
test("the developer and delivery people hear nothing", async ({ page, context }) => {
  for (const [who, at] of [["Dev", "/staff/live"], ["Ravi", "/deliver"]]) { await as(context, people()[who].token); await page.goto(at); await ready(page); await expect(strip(page)).toHaveCount(0); await expect(page.getByText(/order alerts/)).toHaveCount(0); }
});
test("the notification names the order, and says nothing about it once logged out", async ({ page, context }) => {
  await context.grantPermissions(["notifications"], { origin: HERE }); await as(context, people().Meera.token); await order((await newCustomer()).token); await page.goto("/staff/stock"); await ready(page);
  const [worker] = await Promise.all([context.waitForEvent("serviceworker"), page.evaluate(() => navigator.serviceWorker.register("/sw.js").then(() => navigator.serviceWorker.ready).then(() => {}))]);
  const pushed = () => worker.evaluate(async () => { const s = self as any, done: Promise<unknown>[] = [], e = new Event("push") as any; let shown: unknown[] = []; s.registration.showNotification = async (title: string, o: any) => { shown = [title, o.body, o.data]; }; e.waitUntil = (p: Promise<unknown>) => done.push(p); s.dispatchEvent(e); await Promise.all(done); return shown as string[]; });
  const [title, body, url] = await pushed(); expect(title).toMatch(/^(An order is|\d+ orders are) waiting to be confirmed$/); expect(body).toMatch(/^MB-\d+, .+, Indiranagar$/); expect(url).toMatch(/^\/staff\/orders/);
  await context.clearCookies(); expect(await pushed()).toEqual(["An order is waiting to be confirmed", "Open MetroBloom to see it.", "/staff/orders"]);
});
test("a crash in the browser reaches the developer, who marks it as fixed", async ({ page, context }) => {
  const what = `plant ${"abcdefghij"[Date.now() % 10]}${Math.random().toString(36).replace(/[\d.]/g, "")} is broken`;
  await page.goto("/"); await ready(page); await page.evaluate((w) => { setTimeout(() => { throw new TypeError(w); }); }, what);
  const mine = async (fixed: boolean) => (await api(people().Dev.token, "GET", `/admin/crashes?fixed=${fixed}`)).filter((c: any) => c.title === `TypeError: ${what}`); await expect.poll(async () => (await mine(false)).length).toBe(1);
  await as(context, people().Dev.token); await page.goto("/staff/live"); await expect(page.locator(".alerts")).toContainText("not fixed yet"); await page.getByRole("link", { name: "Crashes" }).first().click();
  const box = page.locator(".crash", { hasText: what }); await expect(box).toContainText("Browser, 1 time"); await box.getByRole("button", { name: /Mark as fixed/ }).click(); await expect(box).toHaveCount(0); expect(await mine(true)).toHaveLength(1);
  await page.getByRole("link", { name: "Fixed" }).click(); await expect(box).toBeVisible();
});
test("nobody else opens the crash page", async ({ page, context }) => {
  for (const who of ["Asha", "Meera"]) { await as(context, people()[who].token); expect((await page.goto("/staff/crashes"))!.status(), who).toBe(403); }
  expect((await fetch(`${API}/api/v1/admin/crashes`)).status).toBe(401);
});
