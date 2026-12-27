import { RuntimeBootstrapConfig } from "@/types/runtimeConfig";

export function validateRuntimeBootstrapConfig(
  payload: unknown,
): RuntimeBootstrapConfig {
  if (!payload || typeof payload !== "object") {
    throw new Error("Runtime bootstrap payload is missing.");
  }

  const candidate = payload as Partial<RuntimeBootstrapConfig>;

  if (
    typeof candidate.backendApiBaseUrl !== "string" ||
    candidate.backendApiBaseUrl.trim().length === 0
  ) {
    throw new Error(
      "Runtime bootstrap configuration is missing `backendApiBaseUrl`.",
    );
  }

  return {
    backendApiBaseUrl: candidate.backendApiBaseUrl,
    featureToggles:
      candidate.featureToggles && typeof candidate.featureToggles === "object"
        ? candidate.featureToggles
        : {},
    metadata: {
      applicationName: candidate.metadata?.applicationName ?? "Admin",
      generatedAt: candidate.metadata?.generatedAt ?? new Date(0).toISOString(),
    },
  };
}
