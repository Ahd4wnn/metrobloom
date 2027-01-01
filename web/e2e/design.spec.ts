import AxeBuilder from "@axe-core/playwright";
import { existsSync, readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";
import { as, cookie, fillCart, people } from "./help";

const made = existsSync("e2e/.orders.json") ? JSON.parse(readFileSync("e2e/.orders.json", "utf8")) : {};
const shop: Record<string, string> = {
  home: "/", category: "/c/fruit-trees", search: "/plants?q=", nothing: "/plants?q=cactus", plant: "/p/lemon-tree", "plant-height": "/p/lemon-tree#height", "plant-sold-out": "/p/orange-tree",
  cart: "/cart", "cart-empty": "/cart?empty", login: "/login", "login-code": "/login?code", checkout: "/checkout", "checkout-new": "/checkout?new", "my-orders": "/orders", "order-paying": `/orders/${made.paying}`, "order-placed": `/orders/${made.placed}`, "order-out": `/orders/${made.out}`,
  "order-home": `/orders/${made.delivered}`, "order-cancelled": `/orders/${made.rejected}`, refund: `/orders/${made.delivered}/refund`, account: "/account", refunds: "/policies/refunds", lost: "/nothing",
};
const M = "Meera", R = "Ravi", O = "Asha", D = "Dev";
const staff: Record<string, [string, string]> = {
  "m-orders": [M, "/staff/orders"], "m-packed": [M, "/staff/orders?status=packed"], "m-failed": [M, "/staff/orders?status=delivery_failed"], "m-done": [M, "/staff/orders?status=done"], "m-all": [M, "/staff/orders?shop=all"], "m-find": [M, `/staff/orders?q=${made.waiting?.slice(3)}`], "m-more": [M, "/staff/orders#more"], "m-order-new": [M, `/staff/orders/${made.waiting}`], "m-order-packed": [M, `/staff/orders/${made.packed}`], "m-order-failed": [M, `/staff/orders/${made.failed}`], "m-order-done": [M, `/staff/orders/${made.delivered}`],
  "m-products": [M, "/staff/products"], "m-product": [M, `/staff/products/${made.plant}`], "m-product-new": [M, "/staff/products/new"], "m-upload": [M, "/staff/products/upload"], "m-categories": [M, "/staff/categories"], "m-category": [M, `/staff/categories/${made.category}`], "m-stock": [M, "/staff/stock"], "m-cash": [M, "/staff/cash"], "m-refunds": [M, "/staff/refunds"], "m-ring": [M, "/staff/orders?ring"], "m-order-day": [M, `/staff/orders/${made.packed}#open`],
  "o-home": [O, "/staff"], "o-sales": [O, "/staff/sales"], "o-sales-month": [O, "/staff/sales?kind=month"], "o-sales-dates": [O, `/staff/sales?kind=custom&date=${new Date(Date.now() - 300 * 864e5).toISOString().slice(0, 10)}`], "o-orders": [O, "/staff/orders"], "o-order": [O, `/staff/orders/${made.waiting}`], "o-refunds": [O, "/staff/refunds"], "o-refunds-done": [O, "/staff/refunds?status=done"], "o-cash": [O, "/staff/cash"], "o-products": [O, "/staff/products"], "o-stock": [O, "/staff/stock"], "o-changes": [O, "/staff/changes"],
  "o-shops": [O, "/staff/shops"], "o-shop": [O, "/staff/shops/1"], "o-shop-new": [O, "/staff/shops/new"], "o-people": [O, "/staff/people"], "o-person": [O, `/staff/people/${made.person}`], "o-person-new": [O, "/staff/people/new"], "o-settings": [O, "/staff/settings"], "o-banner": [O, "/staff/banner"], "a-banner": [D, "/staff/banner"],
  "a-live": [D, "/staff/live"], "a-report": [D, "/staff/health"], "a-orders": [D, "/staff/orders"], "a-crashes": [D, "/staff/crashes#open"], "a-crashes-fixed": [D, "/staff/crashes?fixed"],
  "r-list": [R, "/deliver"], "r-order": [R, `/deliver/${made.carrying}`], "r-start": [R, `/deliver/${made.given}`], "r-done": [R, `/deliver/${made.delivered}`],
};
const widths = [360, 768, 1024, 1280, 1920];

for (const [s, url, who] of [...Object.entries(shop).map(([s, url]) => [s, url]), ...Object.entries(staff).map(([s, [who, url]]) => [s, url, who])]) for (const w of widths) test(`${s} at ${w}px follows the design rules`, async ({ page, context }) => {
  await page.setViewportSize({ width: w, height: w < 700 ? 740 : 900 });
  await context.addCookies([cookie("pincode", "560038")]); if (who) await as(context, people()[who].token); else if (!/^(home|login|lost)/.test(s)) await as(context, url.endsWith("?new") ? made.stranger : made.token);
  if (!url.endsWith("?empty")) await fillCart(page, [{ size_id: made.sizes[0], qty: 1 }, { size_id: made.sizes[1], qty: 2 }, ...(s === "cart" ? [{ size_id: made.sizes[2], qty: 1 }] : [])]);
  if (url.endsWith("?ring")) await page.addInitScript(() => { localStorage.alarm = "on"; });
  await page.goto(url); await page.waitForLoadState("networkidle");
  if (url.endsWith("?ring")) { await page.locator("main").click({ position: { x: 4, y: 4 } }); await expect(page.locator(".ring")).toContainText("waiting to be confirmed"); }
  if (url.endsWith("#more") && w < 1024) await page.locator(".dock summary").click();
  if (url.endsWith("#open")) await page.locator("main summary").first().click();
  if (url.endsWith("#height")) await page.getByRole("button", { name: "Height" }).click();
  await page.evaluate(() => document.fonts.ready);
  await page.waitForLoadState("networkidle");
  await page.evaluate(() => document.querySelectorAll("img").forEach((i) => (i.loading = "eager"))); await page.waitForLoadState("networkidle");
  await page.evaluate(() => Promise.all([...document.images].map((i) => i.decode().catch(() => {}))));
  await expect(page.locator(".loader")).toBeHidden(); await page.waitForTimeout(700);
  if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/${s}-${w}.png`, fullPage: true });

  const faults = await page.evaluate(() => {
    const out: string[] = [], W = document.documentElement.clientWidth;
    const name = (e: Element) => `${e.tagName.toLowerCase()}.${e.className} "${(e.textContent ?? "").trim().slice(0, 24)}"`;
    const seen = (e: Element) => { const r = e.getBoundingClientRect(); return r.width > 1 && r.height > 1 && !e.closest(".sr, .skip"); };
    if (document.documentElement.scrollWidth > W) out.push(`page scrolls sideways by ${document.documentElement.scrollWidth - W}px`);

    for (const e of document.querySelectorAll(".top .logo, .wrap, .column, .kinds, .search, .hero h1, .hero img, .promise, .shelf-top > *, .picks, .tools, .edit, .line, .cards, .column > *, .needs-of, .steps, .buy, .code, .bill")) {
      if (!seen(e) || e.closest(".staff")) continue; const r = e.getBoundingClientRect(), off = r.left - (W - r.right);
      if (Math.abs(off) > 1) out.push(`off centre by ${off.toFixed(1)}px: ${name(e)}`);
    }
    // In the dashboard, the page sits in the middle of what the menu leaves, and everything on it shares the same two edges.
    const page = document.querySelector(".staff");
    if (page) {
      const a = page.parentElement!.getBoundingClientRect(), all = [...(page.querySelector(":scope > .column-form") ?? page).children].filter(seen).map((e) => ({ e, r: e.getBoundingClientRect() }));
      for (const { e, r } of all) { if (Math.abs(r.left - a.left - (a.right - r.right)) > 1) out.push(`off centre: ${name(e)}`); if (Math.abs(r.width - all[0].r.width) > 1) out.push(`other width than the page: ${name(e)}`); }
      for (const row of page.querySelectorAll(".halves")) { const [x, y] = [...row.children].map((c) => c.getBoundingClientRect()); if (Math.abs(x.width - y.width) > 1) out.push("halves are uneven"); }
    }
    for (const grid of document.querySelectorAll(".kinds, .choice, .line")) {
      const g = grid.getBoundingClientRect(), rows = new Map<number, DOMRect[]>();
      for (const c of grid.children) { if (c.tagName === "LEGEND" || !seen(c)) continue; const r = c.getBoundingClientRect(), k = Math.round(r.top); rows.set(k, [...(rows.get(k) ?? []), r]); }
      for (const row of rows.values()) { const l = Math.min(...row.map((r) => r.left)) - g.left, r = g.right - Math.max(...row.map((x) => x.right)); if (Math.abs(l - r) > 1) out.push(`uneven row: ${name(grid)}`); }
    }
    for (const b of document.querySelectorAll(".btn")) {
      const o = b.getBoundingClientRect(), i = b.firstElementChild!.getBoundingClientRect();
      if (Math.abs(i.left - o.left - (o.right - i.right)) > 1) out.push(`label off centre: ${name(b)}`);
    }
    for (const b of document.querySelectorAll("button, summary, .btn, .stages a, .kinds a, .filter label, .views button, .stepper button, .plain, .ticks label, select, nav a, input:not([type=radio], [type=checkbox]), .choice label")) if (seen(b) && b.getBoundingClientRect().height < 48) out.push(`under 48px tall: ${name(b)}`);

    const scale = new Set(["12/16", "14/24", "16/24", "20/24", "24/32", "32/40", "40/48", "56/64"]);
    for (const e of document.querySelectorAll("body *")) {
      if (!seen(e) || e.closest(".hero h1")) continue; const c = getComputedStyle(e);
      if ([...e.childNodes].some((n) => n.nodeType === 3 && n.textContent!.trim())) { const k = `${parseFloat(c.fontSize)}/${parseFloat(c.lineHeight)}`; if (!scale.has(k)) out.push(`type ${k}: ${name(e)}`); }
      const step = e.closest("[data-ui]") ? 4 : 8;
      for (const p of ["paddingTop", "paddingBottom", "paddingLeft", "paddingRight", "rowGap", "columnGap", "marginTop", "marginBottom"] as const) { const v = parseFloat(c[p]); if (v && !e.matches(".hero") && v % step) out.push(`${p} ${v}px: ${name(e)}`); }
    }
    for (const td of document.querySelectorAll("td")) { const r = document.createRange(); r.selectNodeContents(td); if (!td.querySelector(".btn, .thing, select") && !(innerWidth < 1280 && td.matches(".long")) && r.getBoundingClientRect().height > 30) out.push(`table cell wraps: ${name(td)}`); }
    const halves = [...document.querySelectorAll(".product > *")].map((e) => e.getBoundingClientRect());
    if (halves.length && W >= 768 && Math.abs(halves[0].left - (W - halves[1].right)) > 1) out.push("product halves are uneven");
    const tip = document.querySelector(".bar-now .tip"), title = tip?.closest("section")?.querySelector("h2");
    if (tip && title && tip.getBoundingClientRect().top - title.getBoundingClientRect().bottom < 16) out.push("chart label crowds its heading");
    const primary = [...document.querySelectorAll(".btn-primary")].filter(seen).length;
    if (primary > 1) out.push(`${primary} primary buttons`);
    for (const sheet of document.styleSheets) for (const r of sheet.cssRules) if (/(?<!repeating-)linear-gradient/.test(r.cssText)) out.push("linear-gradient in CSS");
    return [...new Set(out)];
  });
  expect.soft(faults).toEqual([]);

  const axe = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"]).analyze();
  expect(axe.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target).join(" | ")}`)).toEqual([]);
});
