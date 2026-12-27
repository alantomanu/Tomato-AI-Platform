import type { FullConfig } from "@playwright/test";

const fullStack = process.env.E2E_FULL_STACK === "1";

export default async function globalSetup(_config: FullConfig): Promise<void> {
  if (!fullStack) {
    return;
  }
  const { execSync } = await import("node:child_process");
  execSync("bash scripts/e2e-full-stack-prepare.sh", {
    cwd: process.cwd(),
    stdio: "inherit",
  });
}
