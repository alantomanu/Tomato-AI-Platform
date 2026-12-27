/**
 * Resolve OTLP HTTP traces URL for the admin-web Node server.
 * Aligns with backend env conventions (`OTEL_EXPORTER_OTLP_*`, optional `OBSERVABILITY_TRACING_ENDPOINT`).
 * All values are read at runtime via `runtimeEnv` (build-once, configure-anywhere).
 */
import { runtimeEnv } from "./runtimeEnv";

export function resolveOtlpTracesHttpUrl(): string | null {
  const explicitTraces = runtimeEnv("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT")?.trim();
  if (explicitTraces) {
    return explicitTraces;
  }

  let configured =
    runtimeEnv("OBSERVABILITY_TRACING_ENDPOINT")?.trim() ||
    runtimeEnv("OTEL_EXPORTER_OTLP_ENDPOINT")?.trim() ||
    "";

  if (!configured) {
    return null;
  }

  let base = configured.replace(/\/$/, "");
  for (const suffix of ["/v1/traces", "/v1/logs", "/v1/metrics"]) {
    if (base.endsWith(suffix)) {
      base = base.slice(0, -suffix.length);
      break;
    }
  }

  if (!base) {
    return null;
  }

  return `${base}/v1/traces`;
}
