export interface TomatoOverview {
  request_count: number;
  error_count: number;
  success_count: number;
  total_tokens: number;
  spend_inr: string;
  error_rate: number;
  p50_latency_ms: number | null;
  p95_latency_ms: number | null;
}

export interface TomatoTeam {
  id: string;
  name: string;
  slug: string;
  status: string;
  description: string | null;
}

export interface TomatoApiKey {
  id: string;
  team_id: string;
  name: string;
  key_prefix: string;
  status: string;
  api_key?: string;
}

export interface TomatoTrace {
  id: string;
  request_id: string;
  team_id: string;
  requested_model: string;
  status: string;
  latency_ms: number | null;
  fallback: boolean;
}

export interface TomatoUsageRow {
  id: string;
  team_id: string;
  total_tokens: number;
  total_cost_inr: string;
  usage_source: string;
}
