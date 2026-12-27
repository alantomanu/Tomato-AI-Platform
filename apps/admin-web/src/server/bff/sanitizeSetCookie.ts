/**
 * Rewrites upstream `Set-Cookie` values so the browser stores them on the admin
 * origin (BFF) instead of the FastAPI host.
 */
export function sanitizeSetCookieForSameSiteBff(setCookieValue: string): string {
  return setCookieValue
    .split(";")
    .map((part) => part.trim())
    .filter((part) => part.length > 0 && !/^domain=/i.test(part))
    .join("; ");
}
