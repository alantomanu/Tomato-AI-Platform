import { readOperatorFacingApiError } from "@fsdp/web-config";
import type {
  TomatoApiKey,
  TomatoEvalRun,
  TomatoEvalRunDetail,
  TomatoModel,
  TomatoOverview,
  TomatoPrompt,
  TomatoShadowReport,
  TomatoTeam,
  TomatoTrace,
  TomatoTraceQuery,
  TomatoUsageQuery,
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
  limits: { rpm?: number; budget_inr?: number; token_limit?: number },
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

function withQuery(path: string, query: Record<string, string | boolean | undefined>): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value === undefined || value === "") {
      continue;
    }
    params.set(key, String(value));
  }
  const encoded = params.toString();
  return encoded ? `${path}?${encoded}` : path;
}

export async function fetchTomatoTraces(query: TomatoTraceQuery = {}): Promise<TomatoTrace[]> {
  const response = await fetch(
    await tomatoUrl(
      withQuery("/traces", {
        q: query.q,
        team_id: query.team_id,
        provider: query.provider,
        status: query.status,
        cache_hit: query.cache_hit,
        fallback: query.fallback,
        sort: query.sort,
      }),
    ),
    {
      method: "GET",
      credentials: "include",
      headers: { Accept: "application/json" },
      cache: "no-store",
    },
  );
  const data = await readJson<{ traces?: TomatoTrace[] }>(response);
  return Array.isArray(data.traces) ? data.traces : [];
}

export async function fetchTomatoUsage(query: TomatoUsageQuery = {}): Promise<TomatoUsageRow[]> {
  const response = await fetch(
    await tomatoUrl(
      withQuery("/usage", {
        q: query.q,
        team_id: query.team_id,
        usage_source: query.usage_source,
        sort: query.sort,
      }),
    ),
    {
      method: "GET",
      credentials: "include",
      headers: { Accept: "application/json" },
      cache: "no-store",
    },
  );
  const data = await readJson<{ usage?: TomatoUsageRow[] }>(response);
  return Array.isArray(data.usage) ? data.usage : [];
}

export async function fetchTomatoPrompts(): Promise<TomatoPrompt[]> {
  const response = await fetch(await tomatoUrl("/prompts"), {
    method: "GET",
    credentials: "include",
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  const data = await readJson<{ prompts?: TomatoPrompt[] }>(response);
  return Array.isArray(data.prompts) ? data.prompts : [];
}

export async function createTomatoPrompt(input: {
  team_id: string;
  name: string;
  slug: string;
}): Promise<TomatoPrompt> {
  const response = await fetch(await tomatoUrl("/prompts"), {
    method: "POST",
    credentials: "include",
    headers: { Accept: "application/json", "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
  return readJson<TomatoPrompt>(response);
}

export async function addTomatoPromptVersion(
  promptId: string,
  body: { system_prompt?: string; user_template?: string },
): Promise<{ id: string; version_number: number }> {
  const response = await fetch(
    await tomatoUrl(`/prompts/${encodeURIComponent(promptId)}/versions`),
    {
      method: "POST",
      credentials: "include",
      headers: { Accept: "application/json", "Content-Type": "application/json" },
      body: JSON.stringify(body),
    },
  );
  return readJson<{ id: string; version_number: number }>(response);
}

export async function promoteTomatoPrompt(promptId: string, versionId: string): Promise<void> {
  const response = await fetch(
    await tomatoUrl(`/prompts/${encodeURIComponent(promptId)}/promote`),
    {
      method: "POST",
      credentials: "include",
      headers: { Accept: "application/json", "Content-Type": "application/json" },
      body: JSON.stringify({ version_id: versionId }),
    },
  );
  await readJson<unknown>(response);
}

export async function fetchTomatoEvalRun(runId: string): Promise<TomatoEvalRunDetail> {
  const response = await fetch(await tomatoUrl(`/eval-runs/${encodeURIComponent(runId)}`), {
    method: "GET",
    credentials: "include",
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  return readJson<TomatoEvalRunDetail>(response);
}

export async function fetchTomatoEvalRuns(): Promise<TomatoEvalRun[]> {
  const response = await fetch(await tomatoUrl("/eval-runs"), {
    method: "GET",
    credentials: "include",
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  const data = await readJson<{ runs?: TomatoEvalRun[] }>(response);
  return Array.isArray(data.runs) ? data.runs : [];
}

export async function createTomatoDataset(input: {
  team_id: string;
  name: string;
  cases: Array<{ input: string; expected_output: { content: string } }>;
}): Promise<{ id: string }> {
  const response = await fetch(await tomatoUrl("/eval-datasets"), {
    method: "POST",
    credentials: "include",
    headers: { Accept: "application/json", "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
  return readJson<{ id: string }>(response);
}

export async function startTomatoEvalRun(input: {
  team_id: string;
  dataset_id: string;
  name: string;
  prompt_version_ids: string[];
  model_names: string[];
}): Promise<TomatoEvalRun> {
  const response = await fetch(await tomatoUrl("/eval-runs"), {
    method: "POST",
    credentials: "include",
    headers: { Accept: "application/json", "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
  return readJson<TomatoEvalRun>(response);
}

export async function fetchTomatoModels(): Promise<TomatoModel[]> {
  const response = await fetch(await tomatoUrl("/models"), {
    method: "GET",
    credentials: "include",
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  const data = await readJson<{ models?: TomatoModel[] }>(response);
  return Array.isArray(data.models) ? data.models : [];
}

export async function fetchTomatoShadowReport(): Promise<TomatoShadowReport> {
  const response = await fetch(await tomatoUrl("/shadow-report"), {
    method: "GET",
    credentials: "include",
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  return readJson<TomatoShadowReport>(response);
}

export async function updateTomatoGuardrails(
  teamId: string,
  body: { blocked_topics: string[]; cache_enabled?: boolean },
): Promise<void> {
  const response = await fetch(
    await tomatoUrl(`/teams/${encodeURIComponent(teamId)}/guardrails`),
    {
      method: "PUT",
      credentials: "include",
      headers: { Accept: "application/json", "Content-Type": "application/json" },
      body: JSON.stringify(body),
    },
  );
  await readJson<unknown>(response);
}
