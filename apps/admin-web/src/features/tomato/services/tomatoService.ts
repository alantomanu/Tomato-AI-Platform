import { readOperatorFacingApiError } from "@fsdp/web-config";
import type {
  TomatoApiKey,
  TomatoOverview,
  TomatoTeam,
  TomatoTrace,
  TomatoUsageRow,
} from "@/features/tomato/types/tomato";
import { getBackendApiV1BaseUrl } from "@/services/runtimeConfigService";

async function tomatoUrl(path: string): Promise<string> {
  const base = (await getBackendApiV1BaseUrl()).replace(/\/$/, "");
  return `${base}/tomato${path}`;
}

async function readJson<T>(response: Response): Promise<T> {
  if (!response.ok) {
    throw new Error(await readOperatorFacingApiError(response));
  }
  return (await response.json()) as T;
}

export async function fetchTomatoOverview(): Promise<TomatoOverview> {
  const response = await fetch(await tomatoUrl("/overview"), {
    method: "GET",
    credentials: "include",
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  return readJson<TomatoOverview>(response);
}

export async function fetchTomatoTeams(): Promise<TomatoTeam[]> {
  const response = await fetch(await tomatoUrl("/teams"), {
    method: "GET",
    credentials: "include",
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  const data = await readJson<{ teams?: TomatoTeam[] }>(response);
  return Array.isArray(data.teams) ? data.teams : [];
}

export async function createTomatoTeam(name: string): Promise<TomatoTeam> {
  const response = await fetch(await tomatoUrl("/teams"), {
    method: "POST",
    credentials: "include",
    headers: { Accept: "application/json", "Content-Type": "application/json" },
    body: JSON.stringify({ name }),
  });
  return readJson<TomatoTeam>(response);
}

export async function updateTomatoTeam(
  teamId: string,
  patch: { name?: string; status?: string },
): Promise<TomatoTeam> {
  const response = await fetch(await tomatoUrl(`/teams/${encodeURIComponent(teamId)}`), {
    method: "PATCH",
    credentials: "include",
    headers: { Accept: "application/json", "Content-Type": "application/json" },
    body: JSON.stringify(patch),
  });
  return readJson<TomatoTeam>(response);
}

export async function fetchTomatoKeys(teamId: string): Promise<TomatoApiKey[]> {
  const response = await fetch(
    await tomatoUrl(`/teams/${encodeURIComponent(teamId)}/api-keys`),
    {
      method: "GET",
      credentials: "include",
      headers: { Accept: "application/json" },
      cache: "no-store",
    },
  );
  const data = await readJson<{ api_keys?: TomatoApiKey[] }>(response);
  return Array.isArray(data.api_keys) ? data.api_keys : [];
}

export async function createTomatoKey(teamId: string): Promise<TomatoApiKey> {
  const response = await fetch(
    await tomatoUrl(`/teams/${encodeURIComponent(teamId)}/api-keys`),
    {
      method: "POST",
      credentials: "include",
      headers: { Accept: "application/json", "Content-Type": "application/json" },
      body: JSON.stringify({ name: "default" }),
    },
  );
  return readJson<TomatoApiKey>(response);
}

export async function revokeTomatoKey(teamId: string, keyId: string): Promise<void> {
  const response = await fetch(
    await tomatoUrl(
      `/teams/${encodeURIComponent(teamId)}/api-keys/${encodeURIComponent(keyId)}/revoke`,
    ),
    {
      method: "POST",
      credentials: "include",
      headers: { Accept: "application/json" },
    },
  );
  await readJson<{ status: string }>(response);
}

export async function updateTomatoRouting(teamId: string, strategy: string): Promise<void> {
  const response = await fetch(
    await tomatoUrl(`/teams/${encodeURIComponent(teamId)}/routing`),
    {
      method: "PUT",
      credentials: "include",
      headers: { Accept: "application/json", "Content-Type": "application/json" },
      body: JSON.stringify({ strategy }),
    },
  );
  await readJson<unknown>(response);
}

export async function updateTomatoLimits(
  teamId: string,
  limits: { rpm?: number; budget_inr?: number },
): Promise<void> {
  const response = await fetch(
    await tomatoUrl(`/teams/${encodeURIComponent(teamId)}/limits`),
    {
      method: "PUT",
      credentials: "include",
      headers: { Accept: "application/json", "Content-Type": "application/json" },
      body: JSON.stringify(limits),
    },
  );
  await readJson<unknown>(response);
}

export async function fetchTomatoTraces(): Promise<TomatoTrace[]> {
  const response = await fetch(await tomatoUrl("/traces"), {
    method: "GET",
    credentials: "include",
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  const data = await readJson<{ traces?: TomatoTrace[] }>(response);
  return Array.isArray(data.traces) ? data.traces : [];
}

export async function fetchTomatoUsage(): Promise<TomatoUsageRow[]> {
  const response = await fetch(await tomatoUrl("/usage"), {
    method: "GET",
    credentials: "include",
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  const data = await readJson<{ usage?: TomatoUsageRow[] }>(response);
  return Array.isArray(data.usage) ? data.usage : [];
}
