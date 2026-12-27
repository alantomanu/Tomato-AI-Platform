import { randomBytes } from "node:crypto";

/**
 * Build a W3C Trace Context `traceparent` value (version 00, sampled).
 * Used when the browser did not send one so the API/worker chain always
 * has a trace id to join in Tempo.
 *
 * @see https://www.w3.org/TR/trace-context/
 */
export function createOutgoingTraceparent(): string {
  const traceId = randomBytes(16).toString("hex");
  const parentSpanId = randomBytes(8).toString("hex");
  return `00-${traceId}-${parentSpanId}-01`;
}

/** Extract 32-char hex trace id from a valid `00-` traceparent, or null. */
export function traceIdFromTraceparent(traceparent: string): string | null {
  const trimmed = traceparent.trim();
  const match = /^00-([0-9a-f]{32})-[0-9a-f]{16}-[0-9a-f]{2}$/i.exec(trimmed);
  return match ? match[1].toLowerCase() : null;
}
