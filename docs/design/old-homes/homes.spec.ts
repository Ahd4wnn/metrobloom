import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
const out = process.env.SHOTS;

for (const id of ["a", "b", "c"]) for (const [w, h] of [[360, 740], [768, 1024], [1440, 900], [1920, 1080]])
  test(`home ${id} at ${w}`, async ({ page }) => {
    await page.setViewportSize({ width: w, height: h });
    await page.goto(`/design/${id}`); await page.waitForLoadState("networkidle");
    await page.evaluate(async () => { document.querySelectorAll("img").forEach((i) => (i.loading = "eager")); await document.fonts.ready; await Promise.all([...document.images].map((i) => i.decode().catch(() => {}))); });
    if (out) { await page.screenshot({ path: `${out}/${id}-${w}-top.png` }); await page.screenshot({ path: `${out}/${id}-${w}.png`, fullPage: true }); }
    const faults = await page.evaluate(() => {
      const bad: string[] = [], mid = document.documentElement.clientWidth / 2;
      if (document.documentElement.scrollWidth > innerWidth) bad.push(`page scrolls sideways: ${document.documentElement.scrollWidth}`);
      document.querySelectorAll("h1, section > h2, .go, .mark").forEach((e) => { const r = e.getBoundingClientRect(), off = r.x + r.width / 2 - mid; if (Math.abs(off) > 1) bad.push(`${e.textContent} is ${off}px off centre`); });
      document.querySelectorAll("a, label").forEach((e) => { const r = e.getBoundingClientRect(); if (r.width && r.height < 47.5) bad.push(`${e.textContent} is only ${r.height}px tall`); });
      document.querySelectorAll("img").forEach((i) => { if (!i.naturalWidth) bad.push(`missing ${i.src}`); });
      document.querySelectorAll(".go").forEach((e) => { if (parseFloat(getComputedStyle(e).borderRadius) > 8) bad.push("round button"); });
      return bad;
    });
    expect.soft(faults).toEqual([]);
    expect.soft((await new AxeBuilder({ page }).analyze()).violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target).join(" ")}`)).toEqual([]);
  });

test("the room follows the time of day, by keyboard too", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/design/a"); await page.waitForLoadState("networkidle");
  for (const t of ["Morning", "Midday", "Night"]) {
    await page.getByRole("radio", { name: t }).focus(); await page.keyboard.press("Space");
    await expect(page.locator(".view img[data-on=true]")).toHaveCSS("opacity", "1");
    await expect(page.locator(".da")).toHaveAttribute("data-time", t.toLowerCase());
    await page.waitForTimeout(800);
    if (out) await page.screenshot({ path: `${out}/a-${t}.png` });
  }
});
test("choosing a plant changes what it says", async ({ page }) => {
  await page.goto("/design/b"); await page.waitForLoadState("networkidle");
  await page.getByText("Peace lily", { exact: true }).first().click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("I'll tell you when I'm thirsty.");
});
