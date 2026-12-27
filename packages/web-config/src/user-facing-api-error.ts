/**
 * Operators and learners must never see infra jargon (DB, SQL, stack traces, migrations).
 * Prefer stable API `detail` strings from the backend; use this module as defense in depth
 * when displaying any HTTP error body in UI (see `.cursor/rules/06-api-design-and-error-handling.mdc`).
 */

export const DEFAULT_OPERATOR_SAFE_FALLBACK =
  "Something went wrong. Please try again.";

/** Patterns that indicate internal/infra detail slipped through — replace with {@link DEFAULT_OPERATOR_SAFE_FALLBACK}. */
const TECHNICAL_OR_INTERNAL_PATTERN =
  /\b(database|postgresql|mysql|sqlite|sqlalchemy|migration|alembic|traceback|ProgrammingError|OperationalError|IntegrityError|ECONNREFUSED|ENOTFOUND|502\s+bad\s+gateway|504\s+gateway|internal\s+server\s+error)\b/i;

export function sanitizeOperatorFacingDetail(
  text: string,
  fallback: string = DEFAULT_OPERATOR_SAFE_FALLBACK,
): string {
  const t = text.trim();
  if (!t) {
    return fallback;
  }
  if (TECHNICAL_OR_INTERNAL_PATTERN.test(t)) {
    return fallback;
  }
  /** Avoid dumping HTML proxy errors or huge payloads into UI. */
  if (t.length > 800) {
    return fallback;
  }
  return t;
}

/** Extract a human-readable message from common FastAPI / platform JSON error shapes. */
export function extractDetailFromApiJsonPayload(payload: unknown): string | null {
  if (!payload || typeof payload !== "object") {
    return null;
  }
  const record = payload as Record<string, unknown>;

  if (typeof record.detail === "string") {
    return record.detail;
  }

  if (Array.isArray(record.detail)) {
    const parts: string[] = [];
    for (const item of record.detail) {
      if (!item || typeof item !== "object") {
        continue;
      }
      const row = item as Record<string, unknown>;
      const msg = row.msg;
      const loc = row.loc;
      if (typeof msg !== "string") {
        continue;
      }
      const path =
        Array.isArray(loc) && loc.length > 0
          ? loc
              .filter((x) => x !== "body" && typeof x === "string")
              .join(".")
          : "";
      parts.push(path ? `${path}: ${msg}` : msg);
    }
    if (parts.length > 0) {
      return parts.join(" ");
    }
  }

  if (
    record.detail &&
    typeof record.detail === "object" &&
    "message" in record.detail
  ) {
    const d = record.detail as Record<string, unknown>;
    if (typeof d.message === "string") {
      return d.message;
    }
  }

  if (typeof record.message === "string") {
    return record.message;
  }

  if (typeof record.error === "string" && record.error.trim()) {
    return record.error.trim();
  }

  return null;
}

/**
 * Read JSON from a failed `fetch` response and return text safe to show operators.
 * Does not consume `response` body twice — call once per failed response.
 */
export async function readOperatorFacingApiError(
  response: Response,
  options?: { fallback?: string },
): Promise<string> {
  const fallback = options?.fallback ?? DEFAULT_OPERATOR_SAFE_FALLBACK;
  if (response.status === 429) {
    const retryAfter = response.headers.get("Retry-After");
    if (retryAfter && /^\d+$/.test(retryAfter.trim())) {
      return `Too many requests. Try again in about ${retryAfter.trim()}s.`;
    }
    return "Too many requests. Please wait a moment and try again.";
  }
  try {
    const payload: unknown = await response.json();
    const raw = extractDetailFromApiJsonPayload(payload);
    if (raw) {
      return sanitizeOperatorFacingDetail(raw, fallback);
    }
  } catch {
    /* ignore JSON parse errors (empty body, HTML, etc.) */
  }
  return fallback;
}
