import { test } from "@playwright/test";
import { addAddress, api, as, cookie, expect, fakeRazorpay, fillCart, newCustomer, order, people, ready, sizeOf } from "./help";

test("every category tile opens its own page", async ({ page }) => {
  await page.goto("/"); await ready(page);
  await expect(page.locator(".kinds li")).toHaveCount(5);
  for (const name of ["Fruit trees", "Flowering plants", "Indoor plants", "Big plants", "Outdoor plants"]) {
    await page.locator(".kinds").getByRole("link", { name }).click();
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(name);
    await page.goBack(); await expect(page.locator(".hero")).toBeVisible();
  }
});
test("choosing where a tree will live narrows the list", async ({ page }) => {
  await page.goto("/c/fruit-trees"); await ready(page);
  await expect(page.locator(".card")).toHaveCount(2);
  await page.getByText("Balcony", { exact: true }).click();
  await expect(page.locator(".card")).toHaveCount(1); await expect(page).toHaveURL(/place=balcony/);
});
test("each shortcut leads to plants that fit it", async ({ page }) => {
  for (const need of ["shade", "dry", "pets", "first", "budget", "tall"]) { await page.goto(`/plants?need=${need}`); expect(await page.locator(".card").count()).toBeGreaterThan(0); }
});
test("search finds plants by name or type, and says when nothing matches", async ({ page }) => {
  await page.goto("/"); await ready(page); await page.getByRole("link", { name: "Search" }).click();
  const box = page.getByRole("searchbox", { name: "Search for a plant" });
  await box.fill("lemon"); await box.press("Enter");
  await expect(page.locator(".card")).toHaveCount(1); await expect(page.getByText("Lemon tree")).toBeVisible();
  await box.fill("cactus"); await box.press("Enter");
  await expect(page.getByText(/No plant matches "cactus"/)).toBeVisible();
});
test("the pincode check answers both ways and is remembered", async ({ page }) => {
  await page.goto("/"); await ready(page);
  const box = page.getByLabel("Your pincode"), go = page.getByRole("button", { name: "Check delivery" }), say = page.locator(".answer");
  await box.fill("12"); await go.click(); await expect(say).toHaveText("A pincode has 6 digits.");
  await box.fill("110001"); await go.click(); await expect(say).toContainText("We do not deliver to 110001 yet");
  await box.fill("560038"); await go.click(); await expect(say).toHaveText("We deliver to 560038.");
  await page.goto("/p/lemon-tree"); await expect(page.locator(".rows")).toContainText("in 24 to 72 hours");
  await page.goto("/p/orange-tree"); await expect(page.getByRole("button", { name: "Sold out" }).first()).toBeDisabled();
});
test("the height picture is drawn to scale and follows the size", async ({ page }) => {
  await page.goto("/p/lemon-tree"); await ready(page);
  await page.getByRole("button", { name: "Height" }).click();
  for (const [size, cm, beside, other] of [["Young", 45, "a dining table", 75], ["Medium", 90, "a person", 165]] as const) {
    await page.getByRole("radio", { name: new RegExp(size) }).check();
    await expect(page.getByRole("img", { name: `a plant of ${cm} cm next to ${beside}` })).toBeVisible();
    const tall = (s: string) => page.locator(s).evaluate((e) => e.getBoundingClientRect().height);
    expect((await tall(".height img")) / (await tall(".height svg"))).toBeCloseTo(cm / other, 2);
  }
  await expect.poll(() => page.locator(".height img").evaluate((i: HTMLImageElement) => i.naturalWidth)).toBeGreaterThan(0);
  expect(await page.locator(".height img").evaluate((i: HTMLImageElement) => Math.abs(i.naturalWidth / i.naturalHeight - i.width / i.height))).toBeLessThan(0.01);
});
test("each answer under Not sure what to pick shows a different plant and leads to its list", async ({ page }) => {
  await page.goto("/"); await ready(page);
  await expect(page.locator(".picks li")).toHaveCount(6);
  expect(new Set(await page.locator(".picks img").evaluateAll((all) => all.map((i) => (i as HTMLImageElement).src))).size).toBe(6);
  await page.getByRole("link", { name: /I forget to water/ }).click(); await expect(page).toHaveURL(/need=dry/); await expect(page.locator(".card").first()).toBeVisible();
});
test("every plant photo loads", async ({ page }) => {
  const broken: string[] = []; page.on("response", (r) => { if (/\/(photos|media)\//.test(r.url()) && r.status() >= 400) broken.push(`${r.status()} ${r.url()}`); });
  for (const s of ["/", "/plants?q=", "/c/big-plants", "/p/lemon-tree", "/p/croton"]) { await page.goto(s); await page.evaluate(() => document.querySelectorAll("img").forEach((i) => (i.loading = "eager"))); await page.waitForLoadState("networkidle"); }
  expect(broken).toEqual([]);
});
test("Add to cart is on the first screen of the product page", async ({ page }) => {
  for (const [width, height] of [[1280, 720], [768, 1024], [360, 640]]) {
    await page.setViewportSize({ width, height }); await page.goto("/p/lemon-tree"); await ready(page);
    await expect(page.locator(".offer .btn-primary")).toBeInViewport({ ratio: 1 });
    await expect(page.locator(".buy-bar .num").first()).toBeInViewport({ ratio: 1 }); await expect(page.locator(".cards > li")).toHaveCount(4);
  }
});
test("the cart follows the quantity, and the last one removes the plant", async ({ page }) => {
  await page.goto("/p/snake-plant"); await ready(page);
  await page.getByRole("button", { name: "Add to cart" }).first().click(); await expect(page.locator(".top")).toContainText("Cart (1)");
  await page.getByRole("link", { name: "Go to your cart" }).click();
  await expect(page.locator(".bill-total")).toContainText("₹498");
  await page.getByRole("button", { name: "One more Snake plant" }).click(); await expect(page.locator(".bill-total")).toContainText("₹947");
  await page.reload(); await expect(page.locator(".bill-total")).toContainText("₹947");
  await page.getByRole("button", { name: "One less Snake plant" }).click(); await page.getByRole("button", { name: "Remove Snake plant" }).click();
  await expect(page.getByRole("heading", { name: "Your cart is empty" })).toBeVisible();
});
test("a sold-out plant blocks checkout until it is removed", async ({ page, context }) => {
  await context.addCookies([cookie("pincode", "560038")]);
  await fillCart(page, [{ size_id: (await sizeOf("orange-tree")).id, qty: 1 }, { size_id: (await sizeOf("snake-plant")).id, qty: 1 }]);
  await page.goto("/cart");
  await expect(page.getByText("Sold out near you")).toBeVisible(); await expect(page.getByRole("button", { name: "Checkout" })).toBeDisabled();
  await page.getByRole("button", { name: "Remove Orange tree" }).click(); await expect(page.getByRole("link", { name: "Checkout" })).toBeVisible();
});

test("first visit to order: log in by code, new address, cash on delivery", async ({ page }) => {
  const phone = `97${String(Date.now()).slice(-8)}`;
  await page.goto("/p/marigold"); await ready(page); await page.getByRole("button", { name: "Add to cart" }).first().click();
  await page.goto("/cart"); await page.getByRole("link", { name: "Checkout" }).click();
  await expect(page).toHaveURL(/\/login\?next=%2Fcheckout/); await ready(page);
  await page.getByLabel("Phone number").fill("12345"); await page.getByRole("button", { name: "Send code" }).click();
  await expect(page.getByRole("textbox")).toHaveAccessibleDescription("Enter a 10-digit Indian mobile number.");
  await page.getByLabel("Phone number").fill(phone); await page.getByRole("button", { name: "Send code" }).click();
  await page.getByLabel("6-digit code").fill("000000"); await page.getByRole("button", { name: "Log in" }).click();
  await expect(page.locator(".field-error")).toContainText("That code is not right");
  const { code } = await (await fetch(`http://127.0.0.1:8001/test/code/${phone}`)).json();
  await page.getByLabel("6-digit code").fill(code); await page.getByRole("button", { name: "Log in" }).click();
  await expect(page).toHaveURL(/\/checkout$/); await ready(page);
  for (const [k, v] of [["Full name", "Asha Rao"], ["Phone for delivery", phone], ["House and street", "9, 5th Main"], ["Area", "Indiranagar"], ["Pincode", "110001"]]) await page.getByLabel(k).fill(v);
  await expect(page.getByText("We do not deliver to 110001 yet.")).toBeVisible();
  await page.getByLabel("Pincode").fill("560038");
  await expect(page.getByText("The shop picks the day and tells you on WhatsApp.")).toBeVisible();
  await page.getByRole("radio", { name: /Cash on delivery/ }).check(); await page.getByRole("button", { name: "Place order" }).click();
  await expect(page.getByRole("heading", { name: "Your order is placed" })).toBeVisible(); await expect(page.getByText(/It comes in 24 to 72 hours/)).toBeVisible();
  await expect(page.locator(".bill")).toContainText("Cash at your door₹198"); await expect(page.locator(".top")).toContainText(/Cart$/);
  await page.getByRole("button", { name: "Cancel order" }).click(); await page.getByRole("button", { name: "Yes, cancel" }).click();
  await expect(page.getByRole("heading", { name: "This order is cancelled" })).toBeVisible();
});
test("paying online, and paying later after closing the window", async ({ page, context }) => {
  const me = await newCustomer(); await addAddress(me.token); await as(context, me.token);
  await fillCart(page, [{ size_id: (await sizeOf("croton")).id, qty: 1 }]); await fakeRazorpay(page, false);
  await page.goto("/checkout"); await page.getByRole("button", { name: "Pay ₹248" }).click();
  await expect(page.getByRole("heading", { name: "Finish paying" })).toBeVisible(); await expect(page.getByText(/holding your plants until/)).toBeVisible();
  const url = page.url(), other = await context.newPage(); await fakeRazorpay(other); await other.goto(url); await ready(other);
  await other.getByRole("button", { name: "Pay ₹248" }).click();
  await expect(other.getByRole("heading", { name: "Your order is placed" })).toBeVisible(); await expect(other.locator(".bill")).toContainText("Paid online");
});
const rs = (paise: number) => `₹${(paise / 100).toLocaleString("en-IN")}`;
test("a price that changed is shown before anyone pays", async ({ page, context }) => {
  const me = await newCustomer(), boss = people().Meera.token; await addAddress(me.token); await as(context, me.token);
  const size = await sizeOf("jasmine"), plant = (await api(boss, "GET", "/staff/plants?q=jasmine")).plants[0];
  await fillCart(page, [{ size_id: size.id, qty: 1 }]); await page.goto("/checkout"); await expect(page.locator(".bill-total")).toContainText(rs(size.price_paise + 4900));
  const body = { ...plant, category_ids: plant.categories.map((c: any) => c.id), sizes: plant.sizes.map((s: any) => (s.id === size.id ? { ...s, price_paise: size.price_paise + 2000 } : s)) };
  await api(boss, "PUT", `/plants/${plant.id}`, body);
  await page.getByRole("radio", { name: /Cash on delivery/ }).check(); await page.getByRole("button", { name: "Place order" }).click();
  await expect(page.getByRole("alert")).toContainText("The total has changed"); await expect(page.locator(".bill-total")).toContainText(rs(size.price_paise + 6900));
  await page.getByRole("button", { name: "Place order" }).click(); await expect(page.getByRole("heading", { name: "Your order is placed" })).toBeVisible();
});
test("an order over the cash limit can only be paid online", async ({ page, context }) => {
  const me = await newCustomer(); await addAddress(me.token); await as(context, me.token);
  await fillCart(page, [{ size_id: (await sizeOf("fiddle-leaf-fig")).id, qty: 1 }]); await page.goto("/checkout");
  await expect(page.getByRole("radio", { name: /Cash on delivery/ })).toBeDisabled(); await expect(page.getByText("Up to ₹2,000")).toBeVisible();
});
test("the delivery code appears by itself when the plants leave", async ({ page, context }) => {
  const me = await newCustomer(), who = people(), o = await order(me.token, "packed"); await as(context, me.token);
  await page.goto(`/orders/${o.number}`); await ready(page); await expect(page.locator(".code")).toHaveCount(0);
  await api(who.Meera.token, "POST", `/staff/orders/${o.number}/assign`, { rider_id: who.Ravi.id }); await api(who.Ravi.token, "POST", `/delivery/orders/${o.number}/start`);
  await page.evaluate(() => document.dispatchEvent(new Event("visibilitychange")));
  await expect(page.locator(".code-digits")).toHaveText(/^\d{4}$/); await expect(page.getByRole("link", { name: "Call Ravi" })).toBeVisible();
});
test("asking for a refund with a photo", async ({ page, context }) => {
  const me = await newCustomer(), o = await order(me.token, "delivered", { online: true }); await as(context, me.token);
  await page.goto(`/orders/${o.number}`); await page.getByRole("link", { name: "Ask for a refund" }).click(); await ready(page);
  await page.locator("input[type=file]").setInputFiles({ name: "x.jpg", mimeType: "image/jpeg", buffer: Buffer.from("not a photo") });
  await page.getByRole("button", { name: "Ask for a refund" }).click(); await expect(page.getByRole("alert")).toHaveText("Please choose a JPEG, PNG or WebP photo.");
  await page.locator("input[type=file]").setInputFiles("public/bloom.webp"); await page.getByRole("button", { name: "Ask for a refund" }).click();
  await expect(page.getByText("We are checking your refund of ₹198.")).toBeVisible();
  await page.goto(`/orders/${o.number}/refund`); await expect(page).toHaveURL(`/orders/${o.number}`);
});
test("account: name, address, delete", async ({ page, context }) => {
  const me = await newCustomer(); await addAddress(me.token); await as(context, me.token);
  await page.goto("/account"); await ready(page);
  await page.getByLabel("Name").fill("Asha"); await page.getByRole("button", { name: "Save name" }).click(); await expect(page.getByText("Saved.")).toBeVisible();
  await page.getByRole("button", { name: /Remove 14/ }).click(); await expect(page.locator(".lines li")).toHaveCount(0);
  await page.getByRole("button", { name: "Delete account" }).click(); await page.getByRole("button", { name: "Delete for good" }).click();
  await expect(page.locator(".hero")).toBeVisible(); await page.goto("/account"); await expect(page).toHaveURL(/\/login/);
});
test("other people's orders and unknown pages are not found", async ({ page, context }) => {
  const mine = await newCustomer(), other = await newCustomer(), o = await order(mine.token); await as(context, other.token);
  for (const p of [`/orders/${o.number}`, "/p/nothing", "/c/nothing", "/nothing", "/policies/nothing"]) { expect((await page.goto(p))!.status(), p).toBe(404); await expect(page.getByRole("heading", { level: 1 })).toHaveText("We cannot find that page"); }
});
test("logging in never sends anyone to another site", async ({ page, context }) => {
  const { safeNext } = await import("../app/lib/next");
  expect(["//evil.com", "/\\evil.com", "https://evil.com", "javascript:x", "/a b", null].map(safeNext)).toEqual(Array(6).fill(null)); expect(safeNext("/orders?x=1")).toBe("/orders?x=1");
});
test("search engines get a sitemap and safe product data", async ({ request }) => {
  expect(await (await request.get("/sitemap.xml")).text()).toContain("/p/lemon-tree</loc>"); expect(await (await request.get("/robots.txt")).text()).toContain("Disallow: /staff");
  const html = await (await request.get("/p/lemon-tree")).text(), json = JSON.parse(/<script type="application\/ld\+json">(.*?)<\/script>/s.exec(html)![1]);
  expect(json.offers[0]).toMatchObject({ price: "449.00", priceCurrency: "INR" });
});
