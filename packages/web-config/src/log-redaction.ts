/**
 * Redact secret-like material before console, RUM, or structured client logs.
 * Aligns with `packages/config/src/py_config/redaction.py` patterns where practical.
 */

export const LOG_REDACTED = "[REDACTED]";
export const LOG_REDACTED_URL = "[REDACTED_URL]";

const DEFAULT_SENSITIVE_KEY_SUBSTRINGS = [
  "password",
  "passwd",
  "secret",
  "token",
  "api_key",
  "apikey",
  "api-key",
  "private_key",
  "privatekey",
  "authorization",
  "credential",
  "access_token",
  "refresh_token",
  "jwt",
];

const AWS_ACCESS_KEY_ID = /AKIA[0-9A-Z]{16}/g;

const JWT_LIKE = /eyJ[A-Za-z0-9_-]*\.eyJ[A-Za-z0-9_-]*\.[A-Za-z0-9_-]*/g;

const GITHUB_PAT = /ghp_[0-9a-zA-Z]{20,}/g;

/** OpenAI / Anthropic-style keys often copied into errors. */
const SK_LIKE_LONG = /\bsk-(?:proj-|ant-)?[A-Za-z0-9_-]{24,}\b/g;

function shouldRedactKey(key: string): boolean {
  const k = key.toLowerCase();
  return DEFAULT_SENSITIVE_KEY_SUBSTRINGS.some((p) => k.includes(p));
}

function redactPresignedLikeHttpUrls(text: string): string {
  return text.replace(/https?:\/\/[^\s"'<>[\]()]+/gi, (raw) => {
    if (
      /\bX-Amz-[A-Za-z0-9_-]+\b/.test(raw) ||
      /[?&]signature=/i.test(raw) ||
      /[?&]access_token=/i.test(raw)
    ) {
      return LOG_REDACTED_URL;
    }
    return raw;
  });
}

/**
 * Inline secrets embedded in prose (URLs with SigV4 query, JWTs, PATs, AKIA IDs, etc.).
 */
export function redactSecretsInString(text: string): string {
  if (!text || typeof text !== "string") {
    return text;
  }
  let out = redactPresignedLikeHttpUrls(text);
  out = out.replace(JWT_LIKE, LOG_REDACTED);
  out = out.replace(AWS_ACCESS_KEY_ID, LOG_REDACTED);
  out = out.replace(GITHUB_PAT, LOG_REDACTED);
  out = out.replace(SK_LIKE_LONG, LOG_REDACTED);
  return out;
}

/**
 * Strip URL credentials and query (queries often carry SigV4 / tokens). Keeps origin + path for debugging.
 */
export function redactUrlForLog(url: string): string {
  try {
    const u = new URL(url);
    if (u.username || u.password) {
      u.username = "";
      u.password = "";
    }
    u.search = "";
    return u.toString();
  } catch {
    return redactSecretsInString(url);
  }
}

function sanitizeLeaf(value: unknown): unknown {
  if (typeof value === "string") {
    return redactSecretsInString(value);
  }
  return value;
}

/**
 * Shallow-ish clone for JSON/console: redacts sensitive keys and string patterns in nested plain objects.
 * Does not handle Map/Set/Date beyond JSON-safe behavior.
 */
export function sanitizeStructuredLogPayload(value: unknown): unknown {
  if (value === null || value === undefined) {
    return value;
  }
  if (typeof value === "string") {
    return redactSecretsInString(value);
  }
  if (typeof value !== "object") {
    return value;
  }
  if (Array.isArray(value)) {
    return value.map((item) =>
      typeof item === "object" && item !== null
        ? sanitizeStructuredLogPayload(item)
        : sanitizeLeaf(item),
    );
  }
  const obj = value as Record<string, unknown>;
  const out: Record<string, unknown> = {};
  for (const [key, child] of Object.entries(obj)) {
    if (shouldRedactKey(key)) {
      out[key] = LOG_REDACTED;
      continue;
    }
    if (typeof child === "object" && child !== null) {
      out[key] = sanitizeStructuredLogPayload(child);
    } else {
      out[key] = sanitizeLeaf(child);
    }
  }
  return out;
}

/**
 * Compact, redacted representation for console.* (substitute for printing raw Errors / unknown throws).
 */
export function formatUnknownForSafeLog(error: unknown, maxLength = 4000): string {
  let base: string;
  if (error instanceof Error) {
    base = `${error.name}: ${error.message}`;
    if (error.stack) {
      base += `\n${error.stack}`;
    }
  } else {
    try {
      base =
        typeof error === "string"
          ? error
          : JSON.stringify(error, (_k, v) => (typeof v === "bigint" ? String(v) : v));
    } catch {
      base = String(error);
    }
  }
  const redacted = redactSecretsInString(base);
  if (redacted.length <= maxLength) {
    return redacted;
  }
  return `${redacted.slice(0, maxLength - 3)}...`;
}
