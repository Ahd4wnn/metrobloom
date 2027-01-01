import { test } from "@playwright/test";
import { API, api, as, expect, newCustomer, order, people, ready, totp } from "./help";

const asha = () => people().Asha.token;
test("the owner sees a delivery in the day's sales, the week and the month, and can download it", async ({ page, context }) => {
  const before = await api(asha(), "GET", "/reports/sales"), o = await order((await newCustomer()).token, "delivered", { slug: "croton" }); await as(context, asha());
  const rs = (await api(asha(), "GET", "/reports/sales")).sales_paise; expect(rs).toBeGreaterThanOrEqual(before.sales_paise + o.total_paise);
  await page.goto("/staff"); await ready(page); await expect(page.getByRole("heading", { name: "Home" })).toBeVisible(); await expect(page.locator(".sum")).toContainText("Delivered"); await page.getByRole("link", { name: "See reports" }).click(); await expect(page).toHaveURL("/staff/sales");
  const shown = async () => Number((await page.locator(".figure").innerText()).replace(/[^\d.]/g, "")) * 100;
  expect(await shown()).toBeGreaterThanOrEqual(rs);
  for (const kind of ["Week", "Month"]) { await page.getByRole("navigation", { name: "Period" }).getByRole("link", { name: kind }).click(); await expect(page).toHaveURL(new RegExp(`kind=${kind.toLowerCase()}`)); await expect.poll(shown).toBeGreaterThanOrEqual(rs); }
  await page.goto("/staff/sales"); await page.getByRole("link", { name: "Earlier" }).click(); await expect(page).toHaveURL(/date=/); await page.getByRole("link", { name: "Later" }).click(); await expect(page.getByRole("link", { name: "Later" })).toHaveCount(0);
  await page.goto("/staff/sales?date=2026-02-10"); await expect(page.getByText("Nothing delivered yet")).toBeVisible(); await page.goto("/staff/sales");
  const [file] = await Promise.all([page.waitForEvent("download"), page.getByRole("link", { name: "Download for Excel" }).click()]); expect(file.suggestedFilename()).toMatch(/^metrobloom-.*-day\.csv$/);
});
test("the owner chooses their own dates, in days or over many months", async ({ page, context }) => {
  await order((await newCustomer()).token, "delivered", { slug: "croton" }); await as(context, asha()); await page.goto("/staff/sales?shop=1"); await ready(page);
  await page.getByRole("navigation", { name: "Period" }).getByRole("link", { name: "Dates" }).click(); await expect(page).toHaveURL(/kind=custom.*end=.*shop=1/); await expect(page.getByRole("heading", { name: "Sales by day" })).toBeVisible();
  const total = page.locator(".figure"), sales = async (q: string) => (await api(asha(), "GET", `/reports/sales?shop=1&kind=custom&${q}`)).sales_paise / 100, today = await page.getByLabel("To").inputValue();
  expect(await sales(`date=${today}&end=${today}`)).toBeGreaterThan(0);
  await page.getByLabel("From").fill("2026-02-10"); await page.getByRole("button", { name: "Show" }).click(); await expect(page.getByRole("heading", { name: "Sales by month" })).toBeVisible(); await expect(page).toHaveURL(/date=2026-02-10.*/); await expect(page).toHaveURL(/shop=1/);
  await page.getByText("Show as a table").click(); await expect(page.getByRole("cell", { name: /^February 2026$/ })).toBeVisible(); await expect(page.getByRole("cell", { name: /^January 2026$/ })).toHaveCount(0);
  await page.getByLabel("From").fill("2026-03-31"); await page.getByLabel("To").fill("2026-03-01"); await page.getByRole("button", { name: "Show" }).click(); await expect(page.getByRole("heading", { name: "1 March to 31 March" })).toBeVisible(); await expect(total).toHaveText("₹0");
  expect(await page.getByRole("link", { name: "Download for Excel" }).getAttribute("href")).toContain("kind=custom&date=2026-03-01&end=2026-03-31&shop=1");
});
test("the owner logs in with the texted code and the authenticator app", async ({ page }) => {
  const me = people().Asha; await page.goto("/staff"); await expect(page).toHaveURL(/\/login/); await ready(page);
  await page.getByLabel("Phone number").fill(me.phone); await page.getByRole("button", { name: "Send code" }).click(); await expect(page.getByRole("heading", { name: "Enter the code" })).toBeVisible();
  await page.getByLabel("6-digit code").fill((await (await fetch(`${API}/test/code/${me.phone}`)).json()).code); await page.getByRole("button", { name: "Log in" }).click(); await expect(page.getByRole("heading", { name: "One more code" })).toBeVisible();
  expect((await page.request.get("/api/v1/reports/sales")).ok()).toBe(false); // the first code alone opens nothing
  await page.getByLabel("6-digit code").fill(totp(me.totp!)); await page.getByRole("button", { name: "Log in" }).click(); await expect(page).toHaveURL("/staff");
});
test("sales can be seen for one shop", async ({ page, context }) => {
  await order((await newCustomer()).token, "delivered", { pincode: "560041", online: true }); await as(context, asha()); await page.goto("/staff/sales?kind=week"); await ready(page);
  await page.getByLabel("Shop").selectOption({ label: "Jayanagar" }); await expect(page).toHaveURL(/kind=week.*shop=2/); await expect(page.getByRole("cell", { name: "Indiranagar" })).toHaveCount(0); await expect(page.getByRole("cell", { name: "Jayanagar" })).toBeVisible();
});
async function asked(online: boolean) {
  const me = await newCustomer(), o = await order(me.token, "delivered", { online, slug: "croton" });
  await api(people().Meera.token, "POST", `/staff/orders/${o.number}/refund-request`, { amount_paise: o.total_paise, reason: "Arrived with broken stems" }); return { me, o };
}
test("an online refund goes back through Razorpay, for the amount the owner chose", async ({ page, context }) => {
  const { me, o } = await asked(true); await as(context, asha()); await page.goto("/staff/refunds"); await ready(page);
  const box = page.locator(".task", { hasText: o.number }); await expect(box).toContainText("The shop says: Arrived with broken stems"); await box.getByLabel("Amount to give back, ₹").fill("100"); await box.getByRole("button", { name: "Refund" }).click(); await expect(box).toHaveCount(0);
  expect((await api(me.token, "GET", `/orders/${o.number}`)).refunds).toMatchObject([{ status: "paid", amount_paise: 10000 }]);
  await page.getByRole("link", { name: "Finished" }).click(); await expect(page.getByRole("row", { name: new RegExp(o.number) })).toContainText("Paid by Razorpay");
});
test("a cash refund needs the reference of the money sent", async ({ page, context }) => {
  const { o } = await asked(false); await as(context, asha()); await page.goto("/staff/refunds"); await ready(page);
  const box = page.locator(".task", { hasText: o.number }); await box.getByRole("button", { name: "I sent it" }).click(); await expect(box).toBeVisible(); // the browser asks for the reference
  await box.getByLabel("UPI or bank reference").fill("UPI 4451"); await box.getByRole("button", { name: "I sent it" }).click(); await expect(box).toHaveCount(0);
  await page.goto("/staff/refunds?status=done"); await expect(page.getByRole("row", { name: new RegExp(o.number) })).toContainText("Paid by hand, UPI 4451");
});
test("shop staff give a refund for their own shop's order", async ({ page, context }) => {
  const me = await newCustomer(), o = await order(me.token, "delivered", { online: true, slug: "croton" }), other = await order((await newCustomer()).token, "delivered", { pincode: "560041", online: true }); await api(people().Kiran.token, "POST", `/staff/orders/${other.number}/refund-request`, { amount_paise: 100, reason: "Late" });
  await as(context, people().Meera.token); await page.goto(`/staff/orders/${o.number}`); await ready(page); await page.getByText("Give a refund").click(); await page.getByLabel("Amount, ₹").fill("50"); await page.getByLabel(/Why\?/).fill("Two broken leaves"); await page.getByRole("button", { name: "Go to refund" }).click(); await expect(page).toHaveURL("/staff/refunds");
  await expect(page.getByText(other.number)).toHaveCount(0); const box = page.locator(".task", { hasText: o.number }); await box.getByRole("button", { name: "Refund" }).click(); await expect(box).toHaveCount(0);
  expect((await api(me.token, "GET", `/orders/${o.number}`)).refunds).toMatchObject([{ status: "paid", amount_paise: 5000 }]);
  await page.getByRole("link", { name: "Finished" }).click(); await expect(page.getByRole("row", { name: new RegExp(o.number) })).toContainText("Paid by Razorpay (Meera)");
});
test("a declined refund tells the customer why", async ({ page, context }) => {
  const { me, o } = await asked(true); await as(context, asha()); await page.goto("/staff/refunds"); await ready(page);
  const box = page.locator(".task", { hasText: o.number }); await box.getByRole("button", { name: "Decline" }).click(); await box.getByLabel(/Why not/).fill("The photo shows no damage"); await box.getByRole("button", { name: "Decline" }).click(); await expect(box).toHaveCount(0);
  expect((await api(me.token, "GET", `/orders/${o.number}`)).refunds).toMatchObject([{ status: "declined", decision_reason: "The photo shows no damage" }]);
});
test("a new shop gets hours, pincodes and delivery times, and then customers can order", async ({ page, context }) => {
  const n = Date.now() % 1e5, name = `Mysore ${n}`, code = String(570000 + n % 9999); await as(context, asha()); await page.goto("/staff/shops"); await ready(page); await page.getByRole("link", { name: "Add shop" }).click();
  await page.getByLabel("Name").fill("Indiranagar"); await page.getByLabel("Address").fill("1 Palace Road"); await page.getByLabel("City").fill("Mysore"); await page.getByRole("checkbox", { name: "Sunday" }).uncheck();
  await page.getByRole("button", { name: "Add shop" }).click(); await expect(page.getByText("There is already a shop called Indiranagar.")).toBeVisible();
  await page.getByLabel("Name").fill(name); await page.getByLabel("Monday, closes").fill("08:00"); await page.getByRole("button", { name: "Add shop" }).click(); await expect(page.getByRole("alert")).toHaveText("Opening time must be before closing time.");
  await page.getByLabel("Monday, closes").fill("18:00"); await page.getByRole("button", { name: "Add shop" }).click(); await expect(page.getByRole("heading", { name })).toBeVisible(); await ready(page);
  const id = Number(page.url().split("/").pop()), shop = (await api(asha(), "GET", "/shops")).find((s: any) => s.id === id); expect(shop.hours["0"]).toEqual(["09:00", "18:00"]); expect(shop.hours["6"]).toBeUndefined();
  const codes = page.getByLabel(/Pincodes/), save = page.getByRole("button", { name: "Save pincodes" });
  await codes.fill(`${code}, 5700`); await save.click(); await expect(page.getByText("5700 is not a pincode. A pincode has 6 digits.")).toBeVisible();
  await codes.fill(`${code} 560038`); await save.click(); await expect(page.getByText("560038 belongs to Indiranagar. Remove it there first.")).toBeVisible();
  await codes.fill(code); await save.click(); await expect(page.getByText("now delivers to 1 pincode.")).toBeVisible();
  await page.getByRole("button", { name: "Add a time" }).click(); await page.getByLabel("To", { exact: true }).fill("13:00"); await page.getByRole("button", { name: "Add a time" }).click();
  await page.getByLabel("From").nth(1).fill("12:00"); await page.getByLabel("To", { exact: true }).nth(1).fill("17:00"); await page.getByRole("button", { name: "Save times" }).click(); await expect(page.getByRole("alert")).toHaveText("Two slots on the same day overlap.");
  await page.getByLabel("From").nth(1).fill("13:00"); await page.getByRole("button", { name: "Save times" }).click(); await expect(page.getByText("New orders use these times now.")).toBeVisible();
  expect((await api(asha(), "GET", `/shops/${(await api(null, "GET", `/pincodes/${code}`)).shop_id}/slots`)).length).toBeGreaterThan(1);
  await page.reload(); await ready(page); await expect(page.locator(".slot")).toHaveCount(2); await expect(page.locator(".slot").first().getByRole("checkbox", { checked: true })).toHaveCount(7);
  await page.getByLabel("Customers").selectOption("no"); await page.getByRole("button", { name: "Save shop" }).click(); await expect(page.getByText("Saved.")).toBeVisible(); expect((await api(null, "GET", `/pincodes/${code}`)).served).toBe(false);
});
test("the owner adds a person, and someone who left can no longer log in", async ({ page, context }) => {
  const name = `Sunil ${Date.now() % 1e5}`, number = `97${String(Date.now()).slice(-8)}`; await as(context, asha()); await page.goto("/staff/people/new"); await ready(page);
  await page.getByLabel("Name").fill(name); await page.getByLabel("Phone number").fill(people().Ravi.phone); await page.getByLabel("Job").selectOption("manager"); await page.getByRole("button", { name: "Add person" }).click(); await expect(page.getByRole("alert")).toHaveText("That number already works here.");
  await page.getByLabel("Phone number").fill(number); await page.getByRole("button", { name: "Add person" }).click(); const row = page.getByRole("row", { name: new RegExp(name) }); await expect(row).toContainText("Staff");
  await api(null, "POST", "/auth/otp", { phone: number }); const { token } = await api(null, "POST", "/auth/verify", { phone: number, code: (await (await fetch(`${API}/test/code/${number}`)).json()).code, app: true }); expect((await api(token, "GET", "/me")).role).toBe("manager");
  await row.getByRole("link", { name: /Edit/ }).click(); await page.getByLabel("Works here").selectOption("no"); await page.getByRole("button", { name: "Save" }).click(); await expect(row).toContainText("Left");
  await expect(api(token, "GET", "/me")).rejects.toThrow("401");
});
test("a customer who keeps refusing cash orders is listed, and can be allowed cash again", async ({ page, context }) => {
  const me = await newCustomer(), id = (await api(me.token, "GET", "/me")).id, listed = async () => (await api(asha(), "GET", "/customers/blocked")).some((b: any) => b.id === id);
  for (let i = 0; i < 3 && !(await listed()); i++) { const o = await order(me.token, "out"); await api(people().Ravi.token, "POST", `/delivery/orders/${o.number}/fail`, { reason: "refused" }); }
  expect(await listed()).toBe(true); await as(context, asha()); await page.goto("/staff/people"); await ready(page);
  await page.getByRole("row", { name: new RegExp(me.phone.replace(/(.{5})/, "$1 ")) }).getByRole("button", { name: /Allow cash/ }).click(); await expect.poll(listed).toBe(false);
});
test("settings are saved, and a wrong GST number is not", async ({ page, context }) => {
  await as(context, asha()); await page.goto("/staff/settings"); await ready(page); await page.getByLabel(/GST number/).fill("12345"); await page.getByRole("button", { name: "Save settings" }).click(); await expect(page.getByText("A GST number has 15 letters and digits.")).toBeVisible();
  await page.getByLabel(/GST number/).fill(""); await page.getByLabel("Largest order paid in cash, ₹").fill("2001"); await page.getByRole("button", { name: "Save settings" }).click(); await expect(page.getByText("Saved.")).toBeVisible();
  const now = await api(null, "GET", "/delivery-info"); expect(now).toEqual({ cod_limit_paise: 200100, delivery_fee_paise: 4900, free_delivery_from_paise: null });
  await page.getByLabel("Largest order paid in cash, ₹").fill("2000"); await page.getByRole("button", { name: "Save settings" }).click(); await expect.poll(async () => (await api(null, "GET", "/delivery-info")).cod_limit_paise).toBe(200000);
});
test("the owner sees who changed a price, and from what", async ({ page, context }) => {
  const meera = people().Meera.token, p = (await api(meera, "GET", "/staff/plants?q=fiddle")).plants[0], s = p.sizes[0], put = (version: number, price: number) => api(meera, "PUT", `/plants/${p.id}`, { ...p, version, category_ids: p.categories.map((c: any) => c.id), sizes: p.sizes.map((z: any) => (z.id === s.id ? { ...z, price_paise: price } : z)) });
  const v = (await put(p.version, s.price_paise + 100)).version; await put(v, s.price_paise);
  await as(context, asha()); await page.goto("/staff/changes"); await ready(page); const rs = (n: number) => new Intl.NumberFormat("en-IN").format(n / 100);
  await expect(page.getByText(`${p.name}: price of ${s.label} from ₹${rs(s.price_paise)} to ₹${rs(s.price_paise + 100)}`).first()).toBeVisible();
});
test("the owner moves an order to the other shop", async ({ page, context }) => {
  const me = await newCustomer(), o = await order(me.token); await as(context, asha()); await page.goto(`/staff/orders/${o.number}`); await ready(page);
  await page.getByText("Move to another shop").click(); await page.getByLabel("Shop").selectOption({ label: "Jayanagar" }); await page.getByRole("button", { name: "Move order" }).click(); await expect(page.locator(".head")).toContainText(`${o.number}, Jayanagar`);
});
test("the developer sees the load and what needs attention, and only that", async ({ page, context }) => {
  await as(context, people().Dev.token); await page.goto("/staff"); await expect(page).toHaveURL("/staff/live"); await ready(page);
  await expect(page.getByRole("heading", { name: /requests? in the last hour/ })).toBeVisible(); await expect(page.getByText("There is no backup yet")).toBeVisible();
  await expect(page.locator(".sum", { hasText: "Memory" })).toContainText(/[1-9]\d?%.*[1-9]\d* MB/s);
  await page.getByRole("link", { name: "Reports" }).first().click(); await page.getByRole("link", { name: "Month" }).click(); await expect(page).toHaveURL(/kind=month/); await expect(page.locator(".figure")).not.toHaveText("0");
  for (const at of ["/staff/sales", "/staff/refunds", "/staff/people"]) expect((await page.goto(at))!.status(), at).toBe(403);
});
test("shop staff cannot open the owner's or the developer's pages", async ({ page, context }) => {
  await as(context, people().Kiran.token); for (const at of ["/staff/sales", "/staff/crashes", "/staff/shops/1", "/staff/people", "/staff/changes", "/staff/live", "/staff/health"]) expect((await page.goto(at))!.status(), at).toBe(403);
  expect((await fetch(`${API}/api/v1/reports/sales.csv`, { headers: { cookie: `mb_session=${people().Kiran.token}` } })).status).toBe(403);
});
test("the owner puts a picture, then a video, at the top of the app, and goes back to the normal one", async ({ page, context }) => {
  const live = () => api(null, "GET", "/app-banner"), pick = page.locator("input[type=file]"), save = page.getByRole("button", { name: "Save banner" });
  await as(context, asha()); await page.goto("/staff"); await ready(page); await page.goto("/staff/banner"); await ready(page);
  await expect(page.getByText("Big plants, brought home")).toBeVisible(); await expect(save).toBeDisabled(); await expect(page.getByRole("button", { name: "Use the normal banner" })).toHaveCount(0);
  await pick.setInputFiles("public/photos/large-areca.webp"); await page.getByLabel("Headline").fill("Palms are here"); await page.getByLabel("Line below it").fill(""); await expect(page.locator(".app-banner")).toHaveText("Palms are here");
  expect((await live()).photo).toBeNull(); await save.click(); await expect(page.getByText("Saved.", { exact: false })).toBeVisible();
  const first = await live(); expect(first).toMatchObject({ title: "Palms are here", line: "", video: null }); expect(first.photo).toBeTruthy();
  await pick.setInputFiles("../backend/tests/phone.mov"); await save.click(); await expect.poll(async () => (await live()).video, { timeout: 30_000 }).toBeTruthy(); await expect(page.locator(".app-banner video")).toBeVisible();
  await pick.setInputFiles({ name: "notes.png", mimeType: "image/png", buffer: Buffer.from("hello") }); await save.click(); await expect(page.getByText("Please choose a JPEG, PNG or WebP photo.")).toBeVisible();
  await page.getByRole("button", { name: "Use the normal banner" }).click(); await expect(page.getByText("Big plants, brought home")).toBeVisible(); expect((await live()).photo).toBeNull();
});
test("a tester can use the code on the screen, but staff never see theirs there", async ({ page }) => {
  await page.goto("/login"); await ready(page); await page.getByLabel("Phone number").fill(`97${Math.floor(1e7 + Math.random() * 8e7)}`); await page.getByRole("button", { name: "Send code" }).click();
  await expect(page.getByText(/^Test version\. Your code is \d{6}\.$/)).toBeVisible(); await page.getByRole("button", { name: "Use this code" }).click(); await expect(page).toHaveURL("/");
  await page.context().clearCookies(); await page.goto("/login"); await ready(page); await page.getByLabel("Phone number").fill(people().Kiran.phone); await page.getByRole("button", { name: "Send code" }).click();
  await expect(page.getByRole("heading", { name: "Enter the code" })).toBeVisible(); await expect(page.getByText("Test version")).toHaveCount(0);
});
