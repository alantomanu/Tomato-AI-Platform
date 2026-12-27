import { expect, test } from "@playwright/test";

const apiBaseUrl = process.env.E2E_API_BASE_URL ?? "http://127.0.0.1:8000";

test.describe("full-stack API integration", () => {
  test.skip(
    process.env.E2E_FULL_STACK !== "1",
    "Set E2E_FULL_STACK=1 to run against live API + database",
  );

  test("API liveness and readiness respond", async ({ request }) => {
    const health = await request.get(`${apiBaseUrl}/health`);
    expect(health.ok()).toBeTruthy();

    const ready = await request.get(`${apiBaseUrl}/ready`);
    expect(ready.ok()).toBeTruthy();
  });

  test("admin bootstrap exposes backend API URL when API is configured", async ({
    page,
  }) => {
    const response = await page.goto("/bootstrap");
    expect(response?.ok()).toBeTruthy();
    const payload = (await response?.json()) as {
      backendApiBaseUrl?: string;
    };
    expect(payload.backendApiBaseUrl).toMatch(/^https?:\/\//);
  });

  test("applications list reaches API through the admin BFF", async ({ page }) => {
    const apiResponsePromise = page.waitForResponse(
      (res) =>
        res.url().includes("/api/v1/applications") &&
        res.request().method() === "GET",
      { timeout: 15_000 },
    );

    await page.goto("/applications");
    const apiResponse = await apiResponsePromise;
    expect([200, 401, 403, 503]).toContain(apiResponse.status());
  });
});
