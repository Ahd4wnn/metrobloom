import { test } from "@playwright/test";
import { API, api, as, expect, newCustomer, order, people, ready } from "./help";

test("an order goes from new to delivered, through the shop and the delivery person", async ({ page, context, browser }) => {
  const me = await newCustomer(), o = await order(me.token, "placed", { slug: "croton" }), who = people(); await as(context, who.Meera.token);
  await page.goto(`/staff/orders/${o.number}`); await ready(page);
  await expect(page.locator(".head")).toContainText("No delivery day yet"); expect((await api(me.token, "GET", `/orders/${o.number}`)).slot).toBeNull();
  const days = page.getByLabel(/Delivery day/), all = await days.locator("option").allTextContents(); await days.selectOption({ index: 2 }); await page.getByRole("button", { name: "Confirm" }).click(); await expect(page.locator(".head")).toContainText(all[2]);
  await page.getByText("Change the delivery day").click(); await page.getByLabel(/New day/).selectOption({ index: 3 }); await page.getByRole("button", { name: "Change day" }).click(); await expect(page.locator(".head")).toContainText(all[3]);
  await page.getByRole("button", { name: "Packed" }).click();
  await page.getByLabel("Who delivers it?").selectOption({ label: "Ravi" }); await page.getByRole("button", { name: "Give order" }).click(); await expect(page.getByText("Ravi has this order")).toBeVisible();
  const ravi = await browser.newContext({ baseURL: "http://localhost:5174" }); await as(ravi, who.Ravi.token); const p = await ravi.newPage();
  await p.goto(`/deliver/${o.number}`); await ready(p); await expect(p.getByText("14, 2nd Cross, Indiranagar")).toBeVisible(); await expect(p.getByRole("link", { name: "Call" })).toHaveAttribute("href", "tel:+919845012345");
  await p.getByRole("button", { name: "Start delivery" }).click(); await expect(p.getByLabel("Code from the customer")).toBeVisible();
  const { code } = await api(me.token, "GET", `/orders/${o.number}`);
  await p.getByLabel("Code from the customer").fill(code === "0000" ? "1111" : "0000"); await p.getByRole("checkbox").check(); await p.getByRole("button", { name: "Delivered" }).click(); await expect(p.getByText("That code is not right. 4 tries left.")).toBeVisible();
  await p.getByLabel("Code from the customer").fill(code); await p.getByRole("button", { name: "Delivered" }).click();
  await expect(p.getByRole("heading", { name: "Delivered" })).toBeVisible(); await expect(p.getByText("Hand ₹248 to the shop.")).toBeVisible(); await ravi.close();
});
test("rejecting an order tells the customer why", async ({ page, context }) => {
  const me = await newCustomer(), o = await order(me.token); await as(context, people().Meera.token);
  await page.goto(`/staff/orders/${o.number}`); await ready(page); await page.getByRole("button", { name: "Reject" }).click();
  await page.getByLabel(/Why\?/).selectOption("A plant is sold out"); await page.getByRole("button", { name: "Reject order" }).click();
  await expect(page.getByRole("region", { name: "Rejected" })).toContainText("A plant is sold out"); expect((await api(me.token, "GET", `/orders/${o.number}`)).reason).toBe("A plant is sold out");
});
test("staff see the other shop's order but cannot act on it or see the customer's phone", async ({ page, context }) => {
  const me = await newCustomer(), o = await order(me.token, "placed", { pincode: "560041" }); await as(context, people().Meera.token);
  await page.goto(`/staff/orders/${o.number}`); await ready(page);
  await expect(page.getByText("Only Jayanagar can see this")).toBeVisible(); await expect(page.getByRole("button", { name: "Confirm" })).toHaveCount(0); expect(await page.content()).not.toContain("9845012345");
});
test("a failed delivery gets a new time, and dead plants leave the stock", async ({ page, context }) => {
  const me = await newCustomer(), o = await order(me.token, "failed", { slug: "hibiscus" }); await as(context, people().Meera.token);
  await page.goto(`/staff/orders/${o.number}`); await ready(page); await expect(page.getByText("It came back. Nobody was home.")).toBeVisible();
  await page.getByLabel(/how many came back dead/).selectOption("1"); await page.getByRole("button", { name: "Deliver again" }).click();
  await expect(page.getByLabel("Who delivers it?")).toBeVisible(); expect((await api(me.token, "GET", `/orders/${o.number}`)).status).toBe("packed");
});
test("five wrong codes hand the order to the shop", async ({ page, context }) => {
  const me = await newCustomer(), o = await order(me.token, "out"), who = people(), { code } = await api(me.token, "GET", `/orders/${o.number}`);
  for (let i = 0; i < 5; i++) await api(who.Ravi.token, "POST", `/delivery/orders/${o.number}/complete`, { code: code === "0000" ? "1111" : "0000", cash_paise: o.total_paise }).catch(() => {});
  await as(context, who.Meera.token); await page.goto(`/staff/orders/${o.number}`); await ready(page);
  await page.getByLabel("How do you know it arrived?").fill("Customer said so by phone"); await page.getByRole("checkbox").check(); await page.getByRole("button", { name: "Mark as delivered" }).click();
  await expect(page.getByText("Paid in cash")).toBeVisible();
});
test("shop staff add a product, see its height drawn while typing, and put it on sale", async ({ page, context }) => {
  const name = `Curry leaf ${Date.now() % 1e6}`; await as(context, people().Meera.token);
  await page.goto("/staff/products/new"); await ready(page);
  await page.getByLabel("Name", { exact: true }).fill(name); await page.getByLabel("Height with pot, cm").fill("50"); await page.getByLabel("Price, ₹").fill("249.50");
  await expect(page.getByRole("img", { name: /a plant of 50 cm next to a dining table/ })).toBeVisible();
  await page.getByLabel("Height with pot, cm").fill("120"); await expect(page.getByRole("img", { name: /a plant of 120 cm next to a person/ })).toBeVisible();
  await page.getByRole("checkbox", { name: "Outdoor plants" }).check(); await page.getByRole("button", { name: "Save and add photos" }).click();
  await expect(page.getByRole("heading", { name: `Edit ${name}` })).toBeVisible(); await ready(page);
  await page.getByRole("button", { name: "Save and show in the shop" }).click(); await expect(page.getByRole("alert")).toHaveText("Add a photo before customers can see this.");
  await page.locator("input[type=file]").setInputFiles("../backend/demo/large-rubber.webp"); await expect(page.getByAltText("Photo 1")).toBeVisible();
  await page.getByRole("button", { name: "Save and show in the shop" }).click(); await expect(page.getByText("Saved. Every shop now sees this.")).toBeVisible();
  const plant = (await api(null, "GET", `/plants?q=${encodeURIComponent(name)}`)).plants[0]; expect(plant.sizes[0]).toMatchObject({ height_cm: 120, price_paise: 24950 });
  await page.getByRole("button", { name: "Hide from the shop" }).click(); await expect(page.getByText("Saved. Customers cannot see it.")).toBeVisible(); // so later tests see the same shop
});
test("shop staff add products from Excel, after correcting a mistake", async ({ page, context }) => {
  const a = `Tulsi ${Date.now() % 1e6}`, rows = (light: string) => [["Product name", "Size", "Height with pot, cm", "Price, ₹", "Ready to sell in your shop", "Category", "Light", "Water", "Care"], [a, "Small", 20, 99, 7, "Outdoor plants", light, "Twice a week", "Easy for beginners"], [a, "Large", 40, 199.5]];
  const file = async (light: string) => ({ name: "products.xlsx", mimeType: "application/octet-stream", buffer: Buffer.from(await (await fetch(`${API}/test/sheet`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(rows(light)) })).arrayBuffer()) });
  await as(context, people().Meera.token); await page.goto("/staff/products"); await ready(page); await page.getByRole("link", { name: "Upload from Excel" }).click(); await ready(page);
  const [got] = await Promise.all([page.waitForEvent("download"), page.getByRole("link", { name: "Download template" }).click()]); expect(got.suggestedFilename()).toBe("metrobloom-products.xlsx");
  await page.locator("input[type=file]").setInputFiles(await file("Sunny")); await expect(page.getByRole("alert")).toContainText("1 thing to correct"); await expect(page.getByRole("row", { name: /Light/ })).toContainText("Choose one from the list."); await expect(page.getByRole("button", { name: /^Add/ })).toHaveCount(0);
  await page.locator("input[type=file]").setInputFiles(await file("Low to bright")); await expect(page.getByRole("heading", { name: "3. Check 1 new product" })).toBeVisible(); await expect(page.getByRole("status").filter({ hasText: "1 new product to check" })).toHaveCount(1); await expect(page.getByRole("row", { name: /Large, 40 cm/ })).toContainText("₹199.50");
  await page.getByRole("button", { name: "Add 1 product" }).click(); await expect(page.getByRole("heading", { name: "1 product added" })).toBeVisible(); await page.getByRole("link", { name: `Add a photo to ${a}` }).click(); await expect(page.getByRole("heading", { name: `Edit ${a}` })).toBeVisible();
  expect((await api(people().Meera.token, "GET", `/staff/plants?q=${encodeURIComponent(a)}`)).plants[0]).toMatchObject({ active: false, sizes: [{ available: 7, price_paise: 9900 }, { available: 0, price_paise: 19950 }] });
});
test("someone else's change is never overwritten", async ({ page, context }) => {
  const boss = people().Kiran.token, p = (await api(boss, "GET", "/staff/plants?q=bougainvillea")).plants[0]; await as(context, people().Meera.token);
  await page.goto(`/staff/products/${p.id}`); await ready(page);
  await api(boss, "PUT", `/plants/${p.id}`, { ...p, category_ids: p.categories.map((c: any) => c.id) });
  await page.getByRole("button", { name: "Save changes" }).click(); await expect(page.getByRole("alert")).toContainText("Someone else changed this while you were editing");
});
test("shop staff add a category, and it stays hidden until it has a product", async ({ page, context }) => {
  const name = `Herbs ${Date.now() % 1e6}`; await as(context, people().Meera.token); await page.goto("/staff/categories"); await ready(page);
  await page.getByLabel("New category").fill("Fruit trees"); await page.getByRole("button", { name: "Add category" }).click(); await expect(page.getByRole("alert")).toHaveText("Fruit trees already exists.");
  await page.getByLabel("New category").fill(name); await page.getByRole("button", { name: "Add category" }).click(); await expect(page.getByRole("heading", { name: `Edit ${name}` })).toBeVisible();
  await expect(page.getByLabel("Customers")).toBeDisabled(); await page.getByLabel("One line about it").fill("For the kitchen window"); await page.getByRole("button", { name: "Save category" }).click();
  await expect(page.getByRole("row", { name: new RegExp(name) })).toContainText("Hidden");
});
test("stock is saved for this shop only, and an order that came in first is noticed", async ({ page, context }) => {
  const who = people(), all = await api(who.Meera.token, "GET", `/shops/1/stock`), i = all.find((x: any) => x.name === "Monstera"); test.skip(!i, "no monstera in the sample shop"); await as(context, who.Meera.token);
  await page.goto("/staff/stock"); await ready(page); const row = page.getByRole("form", { name: `Monstera, ${i.label}` }), other = (await api(who.Kiran.token, "GET", "/shops/2/stock")).find((x: any) => x.size_id === i.size_id).available;
  await api(who.Meera.token, "PUT", `/shops/1/stock/${i.size_id}`, { available: i.available - 1, expected: i.available });
  await row.getByRole("spinbutton").fill("70"); await row.getByRole("button", { name: "Save" }).click(); await expect(row.getByRole("alert")).toContainText("An order came in");
  await row.getByRole("button", { name: "Save" }).click(); await expect.poll(async () => (await api(who.Meera.token, "GET", "/shops/1/stock")).find((x: any) => x.size_id === i.size_id).available).toBe(70);
  expect((await api(who.Kiran.token, "GET", "/shops/2/stock")).find((x: any) => x.size_id === i.size_id).available).toBe(other);
  await api(who.Meera.token, "PUT", `/shops/1/stock/${i.size_id}`, { available: 5000, expected: 70 });
});
test("cash that is short needs a reason", async ({ page, context }) => {
  await order((await newCustomer()).token, "delivered", { pincode: "560041" }); const who = people(), due = (await api(who.Kiran.token, "GET", "/staff/cash")).with_riders.find((w: any) => w.rider === "Joseph").paise; await as(context, who.Kiran.token);
  await page.goto("/staff/cash"); await ready(page); await page.getByLabel("Cash you counted, ₹").fill(String(due / 100 - 50));
  await page.getByLabel(/Why is it ₹50 short\?/).fill("Gave change"); await page.getByRole("button", { name: "Record cash" }).click();
  await expect(page.getByText("Everything has been handed over.")).toBeVisible(); await expect(page.getByRole("row", { name: /Joseph.*₹50 short/ }).first()).toBeVisible();
});
test("everyone lands on their own page, and nobody opens another's", async ({ browser }) => {
  const who = people(), me = await newCustomer();
  for (const [token, from, to] of [[who.Meera.token, "/staff", "/staff/orders"], [who.Ravi.token, "/staff", "/deliver"], [who.Ravi.token, "/staff/orders", "/deliver"], [who.Meera.token, "/deliver", "/staff/orders"]]) {
    const c = await browser.newContext({ baseURL: "http://localhost:5174" }); await as(c, token); const p = await c.newPage(); await p.goto(from); await expect(p, from).toHaveURL(to); await c.close();
  }
  const c = await browser.newContext({ baseURL: "http://localhost:5174" }), p = await c.newPage(); await p.goto("/staff/orders"); await expect(p).toHaveURL(/\/login/);
  await as(c, me.token); for (const at of ["/staff/orders", "/staff/products", "/deliver"]) expect((await p.goto(at))!.status(), at).toBe(403); await c.close();
});
