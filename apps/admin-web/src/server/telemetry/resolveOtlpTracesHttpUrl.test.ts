import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { resolveOtlpTracesHttpUrl } from "./resolveOtlpTracesHttpUrl";

describe("resolveOtlpTracesHttpUrl", () => {
  const original = { ...process.env };

  beforeEach(() => {
    delete process.env.OTEL_EXPORTER_OTLP_TRACES_ENDPOINT;
    delete process.env.OTEL_EXPORTER_OTLP_ENDPOINT;
    delete process.env.OBSERVABILITY_TRACING_ENDPOINT;
  });

  afterEach(() => {
    process.env = { ...original };
  });

  it("prefers OTEL_EXPORTER_OTLP_TRACES_ENDPOINT", () => {
    process.env.OTEL_EXPORTER_OTLP_TRACES_ENDPOINT = "http://collector:4318/v1/traces";
    expect(resolveOtlpTracesHttpUrl()).toBe("http://collector:4318/v1/traces");
  });

  it("derives /v1/traces from OTLP base", () => {
    process.env.OTEL_EXPORTER_OTLP_ENDPOINT = "http://localhost:4318";
    expect(resolveOtlpTracesHttpUrl()).toBe("http://localhost:4318/v1/traces");
  });

  it("strips signal suffix then appends traces path", () => {
    process.env.OTEL_EXPORTER_OTLP_ENDPOINT = "http://localhost:4318/v1/logs";
    expect(resolveOtlpTracesHttpUrl()).toBe("http://localhost:4318/v1/traces");
  });

  it("returns null when unset", () => {
    expect(resolveOtlpTracesHttpUrl()).toBeNull();
  });
});
