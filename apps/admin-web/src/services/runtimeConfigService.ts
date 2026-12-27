import { RuntimeBootstrapConfig } from "@/types/runtimeConfig";
import { validateRuntimeBootstrapConfig } from "@/utils/runtimeConfigValidation";

let cachedRuntimeConfigPromise: Promise<RuntimeBootstrapConfig> | null = null;

async function fetchRuntimeConfig(): Promise<RuntimeBootstrapConfig> {
  const response = await fetch("/bootstrap", {
    cache: "no-store",
    headers: {
      Accept: "application/json",
    },
  });

  if (!response.ok) {
    throw new Error("Unable to load runtime bootstrap configuration.");
  }

  const payload: unknown = await response.json();
  return validateRuntimeBootstrapConfig(payload);
}

export async function getRuntimeBootstrapConfig(): Promise<RuntimeBootstrapConfig> {
  if (!cachedRuntimeConfigPromise) {
    cachedRuntimeConfigPromise = fetchRuntimeConfig();
  }

  try {
    return await cachedRuntimeConfigPromise;
  } catch (error) {
    cachedRuntimeConfigPromise = null;
    throw error;
  }
}

/**
 * Same-origin `/api/v1` base aligned with the public API shape; Next proxies to FastAPI `API_BASE_URL`.
 *
 * The browser does not call the FastAPI origin directly: cookies (session, CSRF)
 * stay on the admin host while the server forwards to `API_BASE_URL`.
 */
export async function getBackendApiV1BaseUrl(): Promise<string> {
  return "/api/v1";
}
