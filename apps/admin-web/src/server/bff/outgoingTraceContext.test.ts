import { describe, expect, it } from "vitest";

import {
  createOutgoingTraceparent,
  traceIdFromTraceparent,
} from "./outgoingTraceContext";

describe("createOutgoingTraceparent", () => {
  it("returns a valid W3C traceparent (version 00, sampled)", () => {
    const tp = createOutgoingTraceparent();
    expect(tp).toMatch(
      /^00-[0-9a-f]{32}-[0-9a-f]{16}-01$/i,
    );
  });

  it("produces distinct values across calls", () => {
    const a = createOutgoingTraceparent();
    const b = createOutgoingTraceparent();
    expect(a).not.toBe(b);
  });
});

describe("traceIdFromTraceparent", () => {
  it("parses trace id from a valid traceparent", () => {
    const tp =
      "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01";
    expect(traceIdFromTraceparent(tp)).toBe(
      "0af7651916cd43dd8448eb211c80319c",
    );
  });

  it("returns null for invalid input", () => {
    expect(traceIdFromTraceparent("")).toBeNull();
    expect(traceIdFromTraceparent("01-bad")).toBeNull();
  });
});
