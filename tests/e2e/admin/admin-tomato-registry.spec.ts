import { expect, test } from "@playwright/test";

test("admin tomato prompts page loads", async ({ page }) => {
  const response = await page.goto("/prompts");
  expect(response?.ok()).toBeTruthy();
  await expect(page.getByRole("heading", { name: "Prompts" })).toBeVisible();
  await expect(page.getByLabel("Prompt name")).toBeVisible();
});

test("admin tomato evals page loads", async ({ page }) => {
  const response = await page.goto("/evals");
  expect(response?.ok()).toBeTruthy();
  await expect(page.getByRole("heading", { name: "Evals" })).toBeVisible();
});
