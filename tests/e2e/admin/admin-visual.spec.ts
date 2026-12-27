import { expect, test } from "@playwright/test";

test.describe("admin visual regression", () => {
  test("admin dashboard visual baseline", async ({ page }) => {
    await page.goto("/");
    await expect(page).toHaveScreenshot("admin-dashboard-page.png", {
      fullPage: true,
      animations: "disabled",
      threshold: 0,
      maxDiffPixels: 0,
      maxDiffPixelRatio: 0,
    });
  });

  test("admin not found page visual baseline", async ({ page }) => {
    await page.goto("/definitely-not-a-real-admin-route");
    await expect(page).toHaveScreenshot("admin-not-found-page.png", {
      fullPage: true,
      animations: "disabled",
      threshold: 0,
      maxDiffPixels: 0,
      maxDiffPixelRatio: 0,
    });
  });
});
