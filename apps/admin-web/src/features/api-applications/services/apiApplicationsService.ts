import { readOperatorFacingApiError } from "@fsdp/web-config";
import type { ApiApplicationRow, RegisterApplicationResult } from "@/features/api-applications/types/apiApplications";
import { getBackendApiV1BaseUrl } from "@/services/runtimeConfigService";

async function apiV1BaseUrl(): Promise<string> {
  return (await getBackendApiV1BaseUrl()).replace(/\/$/, "");
}

export async function fetchApiApplications(): Promise<ApiApplicationRow[]> {
  const base = await apiV1BaseUrl();
  const response = await fetch(`${base}/applications`, {
    method: "GET",
    credentials: "include",
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(await readOperatorFacingApiError(response));
  }
  const data = (await response.json()) as { applications?: unknown };
  const raw = data.applications;
  if (!Array.isArray(raw)) {
    return [];
  }
  const out: ApiApplicationRow[] = [];
  for (const row of raw) {
    if (!row || typeof row !== "object") {
      continue;
    }
    const o = row as Record<string, unknown>;
    if (
      typeof o.id === "string" &&
      typeof o.display_name === "string" &&
      typeof o.client_id === "string" &&
      typeof o.status === "string"
    ) {
      out.push({
        id: o.id,
        display_name: o.display_name,
        client_id: o.client_id,
        allowed_scopes: Array.isArray(o.allowed_scopes)
          ? o.allowed_scopes.filter((x): x is string => typeof x === "string")
          : [],
        status: o.status,
        created_at: typeof o.created_at === "string" ? o.created_at : null,
      });
    }
  }
  return out;
}

export async function registerApiApplication(input: {
  displayName: string;
}): Promise<RegisterApplicationResult> {
  const base = await apiV1BaseUrl();
  const response = await fetch(`${base}/applications`, {
    method: "POST",
    credentials: "include",
    headers: {
      Accept: "application/json",
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ display_name: input.displayName.trim() }),
  });
  if (!response.ok) {
    throw new Error(await readOperatorFacingApiError(response));
  }
  return (await response.json()) as RegisterApplicationResult;
}

export async function deleteApiApplication(applicationId: string): Promise<void> {
  const base = await apiV1BaseUrl();
  const response = await fetch(`${base}/applications/${encodeURIComponent(applicationId)}`, {
    method: "DELETE",
    credentials: "include",
    headers: { Accept: "application/json" },
  });
  if (!response.ok) {
    throw new Error(await readOperatorFacingApiError(response));
  }
}

export async function patchApiApplicationStatus(input: {
  applicationId: string;
  status: "active" | "inactive";
}): Promise<void> {
  const base = await apiV1BaseUrl();
  const response = await fetch(
    `${base}/applications/${encodeURIComponent(input.applicationId)}/status`,
    {
      method: "PATCH",
      credentials: "include",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ status: input.status }),
    },
  );
  if (!response.ok) {
    throw new Error(await readOperatorFacingApiError(response));
  }
}
