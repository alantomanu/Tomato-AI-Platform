import { expect, test } from "@playwright/test";

test("admin tomato prompts page loads", async ({ page }) => {
  const response = await page.goto("/prompts");
  expect(response?.ok()).toBeTruthy();
  await expect(page.getByRole("heading", { name: "Prompts" })).toBeVisible();
  await expect(page.getByLabel("Prompt name")).toBeVisible();
});

test("admin team dropdown stays compact and scrolls inside", async ({ page }) => {
  const response = await page.goto("/prompts");
  expect(response?.ok()).toBeTruthy();
  const teamSelect = page.getByLabel("Teams", { exact: true });
  await expect(teamSelect).toBeVisible();
  const trigger = await teamSelect.boundingBox();
  expect(trigger?.width ?? 0).toBeLessThanOrEqual(360);
  expect(trigger?.height ?? 0).toBe(48);
  await teamSelect.click();
  const listbox = page.getByRole("listbox");
  await expect(listbox).toBeVisible();
  const menu = await listbox.boundingBox();
  expect(menu?.width ?? 0).toBeLessThanOrEqual(360);
  expect(menu?.height ?? 0).toBeLessThanOrEqual(240);
  const overflow = await listbox.evaluate((node) => {
    const style = window.getComputedStyle(node);
    return {
      overflowY: style.overflowY,
      scrollHeight: node.scrollHeight,
      clientHeight: node.clientHeight,
    };
  });
  expect(["auto", "scroll"]).toContain(overflow.overflowY);
  if (overflow.scrollHeight > overflow.clientHeight) {
    expect(overflow.clientHeight).toBeLessThanOrEqual(240);
  }
});

test("admin tomato evals page loads", async ({ page }) => {
  const response = await page.goto("/evals");
  expect(response?.ok()).toBeTruthy();
  await expect(page.getByRole("heading", { name: "Evals" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Start eval run" })).toBeVisible();
  await expect(page.getByLabel("Prompt version A")).toBeVisible();
  await expect(page.getByLabel("Model A")).toBeVisible();
});

test("admin usage page shows spend summary when records exist", async ({ page }) => {
  const response = await page.goto("/usage");
  expect(response?.ok()).toBeTruthy();
  await expect(page.getByRole("heading", { name: "Usage" })).toBeVisible();
  const totalSpend = page.getByText("Total spend (INR)");
  const emptyUsage = page.getByText("No usage records yet.");
  await expect(totalSpend.or(emptyUsage)).toBeVisible();
});
