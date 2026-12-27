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
  await expect(page.getByLabel("Search traces")).toBeVisible();
  await expect(page.getByLabel("Sort traces")).toBeVisible();
});

test("admin tomato traces can filter by status", async ({ page }) => {
  const response = await page.goto("/traces");
  expect(response?.ok()).toBeTruthy();
  await page.getByLabel("Status").click();
  await page.getByRole("option", { name: "Failed" }).click();
  await expect(page.getByLabel("Status")).toContainText("Failed");
  const table = page.getByRole("table");
  const empty = page.getByText("No traces match these filters.");
  await expect(table.or(empty)).toBeVisible();
});

test("admin tomato usage page loads", async ({ page }) => {
  const response = await page.goto("/usage");
  expect(response?.ok()).toBeTruthy();
  await expect(page.getByRole("heading", { name: "Usage" })).toBeVisible();
  await expect(page.getByRole("term").filter({ hasText: "Total spend (INR)" })).toBeVisible();
  await expect(page.getByLabel("Search usage")).toBeVisible();
  await expect(page.getByLabel("Team")).toBeVisible();
  await expect(page.getByLabel("Usage source")).toBeVisible();
  await expect(page.getByLabel("Sort usage")).toBeVisible();
  await expect(page.getByRole("button", { name: "Clear filters" })).toBeVisible();
  await expect(page.getByRole("term").filter({ hasText: "Input tokens" })).toBeVisible();
  await expect(page.getByRole("term").filter({ hasText: "Output tokens" })).toBeVisible();
  await expect(page.getByRole("term").filter({ hasText: "Thinking tokens" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Usage ledger" })).toBeVisible();
  await expect(page.getByRole("columnheader", { name: "Input tokens" })).toBeVisible();
  await expect(page.getByRole("columnheader", { name: "Output tokens" })).toBeVisible();
  await expect(page.getByRole("columnheader", { name: "Thinking tokens" })).toBeVisible();
});

test("admin tomato usage can sort by spend", async ({ page }) => {
  const response = await page.goto("/usage");
  expect(response?.ok()).toBeTruthy();
  await page.getByLabel("Sort usage").click();
  await page.getByRole("option", { name: "Spend high to low" }).click();
  await expect(page.getByLabel("Sort usage")).toContainText("Spend high to low");
  const totalSpend = page.getByText("Total spend (INR)");
  const emptyUsage = page.getByText("No usage records yet.");
  const noMatch = page.getByText("No usage records match these filters.");
  await expect(totalSpend.or(emptyUsage).or(noMatch)).toBeVisible();
});

test("admin dashboard links to evals and hides Applications", async ({ page }) => {
  const response = await page.goto("/");
  expect(response?.ok()).toBeTruthy();
  await expect(page.getByRole("link", { name: "Open Evals" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Applications" })).toHaveCount(0);
});

test("admin sidebar lists tomato pages and hides Applications", async ({ page }) => {
  const response = await page.goto("/");
  expect(response?.ok()).toBeTruthy();
  const openNav = page.getByRole("button", { name: "Open navigation" });
  if (await openNav.isVisible()) {
    await openNav.click();
  }
  await expect(page.getByRole("link", { name: "Teams", exact: true })).toBeVisible();
  await expect(page.getByRole("link", { name: "Traces", exact: true })).toBeVisible();
  await expect(page.getByRole("link", { name: "Usage", exact: true })).toBeVisible();
  await expect(page.getByRole("link", { name: "Prompts", exact: true })).toBeVisible();
  await expect(page.getByRole("link", { name: "Evals", exact: true })).toBeVisible();
  await expect(page.getByRole("link", { name: "Applications" })).toHaveCount(0);
});

test("admin can create a tomato team from the teams page", async ({ page }) => {
  const response = await page.goto("/teams");
  expect(response?.ok()).toBeTruthy();
  const teamName = `E2E team ${Date.now()}`;
  await page.getByLabel("Team name").fill(teamName);
  await page.getByRole("button", { name: "Create team" }).click();
  await expect(page.getByRole("button", { name: new RegExp(teamName) })).toBeVisible();
});
