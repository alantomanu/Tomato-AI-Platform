/**
 * Allowlisted FastAPI `/api/v1/...` segments reachable through the admin BFF.
 * OAuth token exchange stays server-only (`fsdpApplicationToken`) — never proxied from the browser.
 */
export function resolveBffV1Segments(
  segments: string[] | undefined,
): string[] | null {
  const s = segments ?? [];
  if (s.length === 0) {
    return null;
  }
  if (s[0] !== "applications" && s[0] !== "tomato") {
    return null;
  }
  return s;
}
