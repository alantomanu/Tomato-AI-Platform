import { defineConfig, devices } from "@playwright/test";

const adminBaseUrl = process.env.ADMIN_BASE_URL ?? "http://127.0.0.1:3000";
const apiBaseUrl = process.env.E2E_API_BASE_URL ?? "http://127.0.0.1:8000";
const fullStack = process.env.E2E_FULL_STACK === "1";

const adminEnv = fullStack
  ? {
      API_BASE_URL: apiBaseUrl,
      ENVIRONMENT: "test",
    }
  : undefined;

const apiEnv = fullStack
  ? {
      ENVIRONMENT: "test",
      DATABASE_URL:
        process.env.E2E_DATABASE_URL ??
        "postgresql+asyncpg://fsdp_user:fsdp_password@127.0.0.1:5432/fsdp_platform",
      REDIS_URL: process.env.E2E_REDIS_URL ?? "redis://127.0.0.1:6379/0",
      JWT_SECRET_KEY: process.env.JWT_SECRET_KEY ?? "e2e-test-jwt-secret-change-me-32chars",
      AUTH_SUPER_ADMIN_EMAIL:
        process.env.E2E_MAGIC_LINK_EMAIL ?? "super-admin@example.com",
    }
  : undefined;

export default defineConfig({
  testDir: "./tests/e2e",
  globalSetup: fullStack ? "./tests/e2e/global-setup.ts" : undefined,
  timeout: 30_000,
  expect: {
    timeout: 10_000,
  },
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  workers: process.env.CI ? 2 : undefined,
  reporter: process.env.CI
    ? [["github"], ["html", { open: "never" }]]
    : [["list"], ["html", { open: "never" }]],
  use: {
    trace: "on-first-retry",
    video: "retain-on-failure",
    screenshot: "on",
    baseURL: adminBaseUrl,
  },
  projects: [
    {
      name: "admin-web",
      use: { ...devices["Desktop Chrome"], baseURL: adminBaseUrl },
      testMatch: /admin\/.*\.spec\.ts/,
      testIgnore: /admin\/.*-visual\.spec\.ts/,
    },
    {
      name: "admin-web-visual",
      use: { ...devices["Desktop Chrome"], baseURL: adminBaseUrl },
      testMatch: /admin\/.*-visual\.spec\.ts/,
    },
  ],
  webServer: process.env.PW_SKIP_WEBSERVER
    ? undefined
    : fullStack
      ? [
          {
            command:
              "cd apps/api && uv run alembic upgrade head && uv run uvicorn api.main:app --host 127.0.0.1 --port 8000",
            url: `${apiBaseUrl}/health`,
            reuseExistingServer: !process.env.CI,
            timeout: 180_000,
            env: apiEnv,
          },
          {
            command: "pnpm --filter @fsdp/admin-web dev",
            port: 3000,
            reuseExistingServer: !process.env.CI,
            timeout: 120_000,
            env: adminEnv,
          },
        ]
      : [
          {
            command: "pnpm --filter @fsdp/admin-web dev",
            port: 3000,
            reuseExistingServer: !process.env.CI,
            timeout: 120_000,
          },
        ],
});
