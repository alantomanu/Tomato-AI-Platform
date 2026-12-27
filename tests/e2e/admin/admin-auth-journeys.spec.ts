import { expect, test } from "@playwright/test";

test("legacy login and invitation routes redirect home", async ({ page }) => {
  await page.goto("/login");
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();

  await page.goto("/auth/verify");
  await expect(page).toHaveURL(/\/$/);
});
