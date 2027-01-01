import { test } from "@playwright/test";
import { addAddress, as, expect, fillCart, newCustomer, ready, sizeOf } from "./help";

test("checkout works by keyboard, and focus is always visible", async ({ page, context }) => {
  const me = await newCustomer(); await addAddress(me.token); await as(context, me.token); await fillCart(page, [{ size_id: (await sizeOf("snake-plant")).id, qty: 1 }]);
  await page.setViewportSize({ width: 1280, height: 900 }); await page.goto("/checkout"); await ready(page);
  await page.getByRole("radio", { name: /Pay online/ }).focus(); await page.keyboard.press("ArrowDown");
  await expect(page.getByRole("radio", { name: /Cash on delivery/ })).toBeChecked();
  expect(await page.locator("label:has(:focus-visible)").evaluate((e) => getComputedStyle(e).outlineStyle)).toBe("solid");
  await page.keyboard.press("Tab"); await expect(page.getByRole("button", { name: "Place order" })).toBeFocused();
});
test("home still fits at 320px", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 640 }); await page.goto("/"); await ready(page);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
});
