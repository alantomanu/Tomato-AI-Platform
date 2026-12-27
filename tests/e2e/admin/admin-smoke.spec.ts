import { expect, test } from "@playwright/test";

test("admin home route serves Dashboard", async ({ page }) => {
  const response = await page.goto("/");
  expect(response?.ok()).toBeTruthy();
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();
});

test("admin unknown route shows not found page (negative)", async ({ page }) => {
  const response = await page.goto("/definitely-not-a-real-admin-route");
  expect(response?.status()).toBe(404);
  await expect(page.getByRole("heading", { name: "Page not found" })).toBeVisible();
});

test("admin shell routes load without runtime errors", async ({ page }) => {
  const homeRes = await page.goto("/");
  expect(homeRes?.ok()).toBeTruthy();
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();

  const appsRes = await page.goto("/applications");
  expect(appsRes?.ok()).toBeTruthy();
  await expect(page).toHaveURL(/\/applications$/);
  await expect(page.getByRole("heading", { name: "Applications" })).toBeVisible();

  const teamsRes = await page.goto("/teams");
  expect(teamsRes?.ok()).toBeTruthy();
  await expect(page.getByRole("heading", { name: "Teams" })).toBeVisible();

  const tracesRes = await page.goto("/traces");
  expect(tracesRes?.ok()).toBeTruthy();
  await expect(page.getByRole("heading", { name: "Traces" })).toBeVisible();

  const usageRes = await page.goto("/usage");
  expect(usageRes?.ok()).toBeTruthy();
  await expect(page.getByRole("heading", { name: "Usage" })).toBeVisible();
});
