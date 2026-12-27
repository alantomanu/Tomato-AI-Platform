/**
 * Server-side helpers for Next.js Route Handlers (`/bootstrap`, etc.).
 * Do not use `NEXT_PUBLIC_*` — client-visible config must come from `/bootstrap` at runtime
 * (build once, deploy anywhere).
 */

export const API_BASE_URL_ENV_KEY = "API_BASE_URL" as const;

const DEFAULT_DEV_API_BASE_URL = "http://localhost:8000";

/** Keys backed by `FeatureFlagsSettings` in `packages/config` (API + worker). */
const FEATURE_TOGGLE_ENV_KEYS = [
  ["FEATURE_ENABLE_EMAIL_NOTIFICATIONS", "enableEmailNotifications"],
] as const;

function parseEnvBoolean(value: string | undefined, defaultValue: boolean): boolean {
  if (value === undefined || value === "") {
    return defaultValue;
  }
  const normalized = value.trim().toLowerCase();
  return normalized === "1" || normalized === "true" || normalized === "yes" || normalized === "on";
}

/**
 * FastAPI origin (no `/api/v1` suffix). Empty in production when unset — callers should fail the request.
 * In development, falls back to localhost when `API_BASE_URL` is missing.
 */
export function resolveBackendApiBaseUrl(env: NodeJS.ProcessEnv = process.env): string {
  const fromEnv = env[API_BASE_URL_ENV_KEY]?.trim() ?? "";
  if (fromEnv) {
    return fromEnv;
  }
  if (env.NODE_ENV === "development") {
    return DEFAULT_DEV_API_BASE_URL;
  }
  return "";
}

/**
 * Feature toggles for JSON `/bootstrap` payloads (read from server env at request time).
 */
export function buildFeatureTogglesFromProcessEnv(
  env: NodeJS.ProcessEnv = process.env,
): Record<string, boolean> {
  const out: Record<string, boolean> = {};
  for (const [envKey, toggleKey] of FEATURE_TOGGLE_ENV_KEYS) {
    out[toggleKey] = parseEnvBoolean(env[envKey], false);
  }
  return out;
}

/**
 * Human-readable app name in bootstrap metadata (override with `WEB_APP_DISPLAY_NAME`).
 */
export function resolveWebAppDisplayName(
  env: NodeJS.ProcessEnv,
  defaultName: string,
): string {
  const fromEnv = env.WEB_APP_DISPLAY_NAME?.trim();
  return fromEnv && fromEnv.length > 0 ? fromEnv : defaultName;
}

export type DeploymentEnvironment = "dev" | "qa" | "staging" | "prod";

/**
 * Logical deployment tier for UI/diagnostics (from server env only — never from `NEXT_PUBLIC_*`).
 */
export function resolveDeploymentEnvironment(
  env: NodeJS.ProcessEnv = process.env,
): DeploymentEnvironment {
  const explicit = (env.DEPLOYMENT_ENV ?? env.ENVIRONMENT ?? "").trim().toLowerCase();
  if (
    explicit === "dev" ||
    explicit === "qa" ||
    explicit === "staging" ||
    explicit === "prod"
  ) {
    return explicit;
  }
  if (env.NODE_ENV === "production") {
    return "prod";
  }
  return "dev";
}

/**
 * Optional fail-fast for process supervisors / `instrumentation.ts` (server only).
 */
export function assertProductionBootstrapEnv(env: NodeJS.ProcessEnv = process.env): void {
  if (env.NODE_ENV !== "production") {
    return;
  }
  if (!resolveBackendApiBaseUrl(env)) {
    throw new Error(
      `Missing ${API_BASE_URL_ENV_KEY}: production Next.js servers must set the API origin for /bootstrap.`,
    );
  }
}
