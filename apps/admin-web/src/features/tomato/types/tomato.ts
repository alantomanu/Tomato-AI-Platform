export interface TomatoSpendByTeam {
  team_id: string;
  team_name: string;
  spend_inr: string;
  total_tokens: number;
}

export interface TomatoOverview {
  request_count: number;
  error_count: number;
  success_count: number;
  total_tokens: number;
  spend_inr: string;
  error_rate: number;
  p50_latency_ms: number | null;
  p95_latency_ms: number | null;
  cache_hits?: number;
  cache_hit_rate?: number;
  spend_by_team?: TomatoSpendByTeam[];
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
  cache_hit?: boolean;
  provider?: string | null;
  tokens?: number;
  cost_inr?: string;
}

export interface TomatoTraceQuery {
  q?: string;
  team_id?: string;
  provider?: string;
  status?: string;
  cache_hit?: boolean;
  fallback?: boolean;
  sort?: string;
}

export interface TomatoUsageQuery {
  q?: string;
  team_id?: string;
  usage_source?: string;
  sort?: string;
}

export interface TomatoPromptVersion {
  id: string;
  version_number: number;
  status: string;
  system_prompt: string | null;
  user_template: string | null;
}

export interface TomatoPrompt {
  id: string;
  team_id: string;
  name: string;
  slug: string;
  status: string;
  active_version_id: string | null;
  versions: TomatoPromptVersion[];
}

export interface TomatoEvalRun {
  id: string;
  team_id: string;
  name: string;
  status: string;
  dataset_id: string;
}

export interface TomatoEvalComparisonRow {
  prompt_version_id: string | null;
  model_id: string;
  accuracy: number;
  avg_latency_ms: number;
  avg_cost: number;
  cases: number;
}

export interface TomatoEvalRunDetail extends TomatoEvalRun {
  comparison?: TomatoEvalComparisonRow[];
  error_summary?: string | null;
}

export interface TomatoModel {
  id?: string;
  model_name: string;
  provider_slug?: string;
  status?: string;
  is_embeddings_supported?: boolean;
}

export interface TomatoShadowReport {
  completed: number;
  match_rate: number;
}

export interface TomatoUsageRow {
  id: string;
  team_id: string;
  team_name?: string;
  input_tokens?: number;
  output_tokens?: number;
  thinking_tokens?: number;
  visible_output_tokens?: number;
  total_tokens: number;
  total_cost_inr: string;
  usage_source: string;
}
