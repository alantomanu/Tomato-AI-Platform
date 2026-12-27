import { resolveBackendApiBaseUrl } from "@fsdp/web-config";

const CLIENT_ID_ENV = "ADMIN_WEB_FSDP_CLIENT_ID";
const CLIENT_SECRET_ENV = "ADMIN_WEB_FSDP_CLIENT_SECRET";

type CachedToken = { token: string; expiresAtMs: number };

let cached: CachedToken | null = null;

/**
 * OAuth2 client-credentials token for this Next server (BFF → FastAPI).
 * Returns null when credentials are not configured or token exchange fails.
 */
export async function getPlatformUserApplicationAccessToken(): Promise<string | null> {
  const clientId = process.env[CLIENT_ID_ENV]?.trim() ?? "";
  const clientSecret = process.env[CLIENT_SECRET_ENV]?.trim() ?? "";
  if (!clientId || !clientSecret) {
    return null;
  }

  const now = Date.now();
  if (cached && cached.expiresAtMs > now + 30_000) {
    return cached.token;
  }

  const origin = resolveBackendApiBaseUrl();
  if (!origin) {
    return null;
  }

  const tokenUrl = new URL("/api/v1/auth/oauth/token", `${origin.replace(/\/$/, "")}/`);
  const response = await fetch(tokenUrl, {
    method: "POST",
    headers: {
      Accept: "application/json",
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      grant_type: "client_credentials",
      client_id: clientId,
      client_secret: clientSecret,
    }),
  });

  if (!response.ok) {
    return null;
  }

  const payload: unknown = await response.json();
  if (!payload || typeof payload !== "object") {
    return null;
  }
  const o = payload as Record<string, unknown>;
  const accessToken = o.access_token;
  const expiresIn = o.expires_in;
  if (typeof accessToken !== "string" || accessToken.length === 0) {
    return null;
  }
  const ttlSeconds =
    typeof expiresIn === "number" && Number.isFinite(expiresIn)
      ? expiresIn
      : 3600;

  cached = {
    token: accessToken,
    expiresAtMs: now + ttlSeconds * 1000 - 60_000,
  };
  return cached.token;
}
