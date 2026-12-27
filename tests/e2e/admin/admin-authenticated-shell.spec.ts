import { expect, test } from "@playwright/test";

const applicationsPayload = {
  applications: [
    {
      id: "app_e2e_1",
      display_name: "E2E Bootstrap App",
      client_id: "e2e-client",
      allowed_scopes: ["read"],
      status: "active",
      created_at: "2026-01-01T00:00:00Z",
    },
  ],
};

test("applications page lists mocked credentials", async ({ page }) => {
  await page.route("**/api/v1/applications", async (route) => {
    if (route.request().method() === "GET") {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify(applicationsPayload),
      });
      return;
    }
    await route.continue();
  });

  const response = await page.goto("/applications");
  expect(response?.ok()).toBeTruthy();
  await expect(page.getByRole("heading", { name: "Applications" })).toBeVisible();
  await expect(page.getByText("E2E Bootstrap App")).toBeVisible();
  await expect(page.getByText("e2e-client")).toBeVisible();
});
