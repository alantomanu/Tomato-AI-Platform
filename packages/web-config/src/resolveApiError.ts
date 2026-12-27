/**
 * Resolve API `error_code` (+ optional `context`) to operator-safe copy via bundled messages (rule 31).
 */

export type ApiErrorPayload = {
  error_code?: string;
  context?: Record<string, string | number>;
  request_id?: string;
};

export function extractErrorCodeFromApiJsonPayload(payload: unknown): ApiErrorPayload | null {
  if (!payload || typeof payload !== "object") {
    return null;
  }
  const record = payload as Record<string, unknown>;

  if (typeof record.error_code === "string") {
    return {
      error_code: record.error_code,
      context:
        record.context && typeof record.context === "object"
          ? (record.context as Record<string, string | number>)
          : undefined,
      request_id:
        typeof record.request_id === "string" ? record.request_id : undefined,
    };
  }

  const nested = record.detail;
  if (nested && typeof nested === "object" && !Array.isArray(nested)) {
    const d = nested as Record<string, unknown>;
    if (typeof d.error_code === "string") {
      return {
        error_code: d.error_code,
        context:
          d.context && typeof d.context === "object"
            ? (d.context as Record<string, string | number>)
            : undefined,
        request_id:
          typeof d.request_id === "string" ? d.request_id : undefined,
      };
    }
  }

  return null;
}

export type ErrorTranslateFn = (
  key: string,
  values?: Record<string, string | number>,
) => string;

export function resolveApiErrorMessage(
  translate: ErrorTranslateFn,
  errorCode: string | undefined,
  context?: Record<string, string | number>,
  unknownFallback = "unknown",
): string {
  if (!errorCode?.trim()) {
    return translate(unknownFallback);
  }
  const key = errorCode.trim();
  try {
    return translate(key, context);
  } catch {
    return translate(unknownFallback);
  }
}
