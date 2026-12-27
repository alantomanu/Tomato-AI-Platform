import { expect, test } from "@playwright/test";

test("admin tomato teams page loads", async ({ page }) => {
  const response = await page.goto("/teams");
  expect(response?.ok()).toBeTruthy();
  await expect(page).toHaveURL(/\/teams$/);
  await expect(page.getByRole("heading", { name: "Teams" })).toBeVisible();
  await expect(page.getByLabel("Team name")).toBeVisible();
});

test("admin tomato traces page loads", async ({ page }) => {
  const response = await page.goto("/traces");
  expect(response?.ok()).toBeTruthy();
  await expect(page.getByRole("heading", { name: "Traces" })).toBeVisible();
});

test("admin tomato usage page loads", async ({ page }) => {
  const response = await page.goto("/usage");
  expect(response?.ok()).toBeTruthy();
  await expect(page.getByRole("heading", { name: "Usage" })).toBeVisible();
});

test("admin can create a tomato team from the teams page", async ({ page }) => {
  const response = await page.goto("/teams");
  expect(response?.ok()).toBeTruthy();
  const teamName = `E2E team ${Date.now()}`;
  await page.getByLabel("Team name").fill(teamName);
  await page.getByRole("button", { name: "Create team" }).click();
  await expect(page.getByRole("button", { name: new RegExp(teamName) })).toBeVisible();
});
