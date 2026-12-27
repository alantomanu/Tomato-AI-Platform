import { describe, expect, it } from "vitest";

import { resolveBffV1Segments } from "@/server/bff/fsdpBffPathPolicy";
import { sanitizeSetCookieForSameSiteBff } from "@/server/bff/sanitizeSetCookie";

describe("sanitizeSetCookieForSameSiteBff", () => {
  it("strips Domain so the cookie is stored for the admin origin", () => {
    const raw =
      "session_id=abc; HttpOnly; Max-Age=86400; Path=/; SameSite=lax; Domain=api.example.com";
    expect(sanitizeSetCookieForSameSiteBff(raw)).not.toMatch(/domain=/i);
    expect(sanitizeSetCookieForSameSiteBff(raw)).toContain("session_id=abc");
  });
});

describe("resolveBffV1Segments", () => {
  it("allows applications root for same-origin API surface", () => {
    expect(resolveBffV1Segments(["applications"])).toEqual(["applications"]);
    expect(resolveBffV1Segments(["applications", "app-1"])).toEqual([
      "applications",
      "app-1",
    ]);
    expect(resolveBffV1Segments(["tomato", "teams"])).toEqual(["tomato", "teams"]);
  });

  it("rejects auth, admin, empty, and unknown roots", () => {
    expect(resolveBffV1Segments(["auth", "session"])).toBeNull();
    expect(resolveBffV1Segments(["admin", "users"])).toBeNull();
    expect(resolveBffV1Segments(["auth", "oauth", "token"])).toBeNull();
    expect(resolveBffV1Segments([])).toBeNull();
    expect(resolveBffV1Segments(undefined)).toBeNull();
    expect(resolveBffV1Segments(["unknown"])).toBeNull();
  });
});
