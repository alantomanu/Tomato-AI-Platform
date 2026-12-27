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
  await expect(page.getByRole("link", { name: "Applications" })).toHaveCount(0);

  const teamsRes = await page.goto("/teams");
  expect(teamsRes?.ok()).toBeTruthy();
  await expect(page.getByRole("heading", { name: "Teams" })).toBeVisible();

  const tracesRes = await page.goto("/traces");
  expect(tracesRes?.ok()).toBeTruthy();
  await expect(page.getByRole("heading", { name: "Traces" })).toBeVisible();

  const usageRes = await page.goto("/usage");
  expect(usageRes?.ok()).toBeTruthy();
  await expect(page.getByRole("heading", { name: "Usage" })).toBeVisible();

  const promptsRes = await page.goto("/prompts");
  expect(promptsRes?.ok()).toBeTruthy();
  await expect(page.getByRole("heading", { name: "Prompts" })).toBeVisible();

  const evalsRes = await page.goto("/evals");
  expect(evalsRes?.ok()).toBeTruthy();
  await expect(page.getByRole("heading", { name: "Evals" })).toBeVisible();
});

test("legacy applications route redirects to the dashboard", async ({ page }) => {
  await page.goto("/applications");
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();
});
