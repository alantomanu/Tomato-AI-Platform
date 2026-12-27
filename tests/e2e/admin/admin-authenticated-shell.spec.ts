import { expect, test } from "@playwright/test";

test("teams page is reachable from the operator shell", async ({ page }) => {
  const response = await page.goto("/teams");
  expect(response?.ok()).toBeTruthy();
  await expect(page.getByRole("heading", { name: "Teams" })).toBeVisible();
  await expect(page.getByLabel("Team name")).toBeVisible();
});
