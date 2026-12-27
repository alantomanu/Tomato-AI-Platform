import { diag, DiagConsoleLogger, DiagLogLevel } from "@opentelemetry/api";
import { CompositePropagator, W3CBaggagePropagator, W3CTraceContextPropagator } from "@opentelemetry/core";
import { OTLPTraceExporter } from "@opentelemetry/exporter-trace-otlp-http";
import { Resource } from "@opentelemetry/resources";
import { BatchSpanProcessor } from "@opentelemetry/sdk-trace-base";
import { NodeTracerProvider } from "@opentelemetry/sdk-trace-node";

import { redactUrlForLog, sanitizeStructuredLogPayload } from "@fsdp/web-config";

import { resolveOtlpTracesHttpUrl } from "./resolveOtlpTracesHttpUrl";
import { runtimeEnv } from "./runtimeEnv";

const LOG_PREFIX = "[admin-web] OpenTelemetry";

let adminWebTracingRegistered = false;

export function isAdminWebNodeTracingEnabled(): boolean {
  return adminWebTracingRegistered;
}

function shouldLogRegistrationHints(): boolean {
  return runtimeEnv("VITEST") !== "true";
}

function parseBatchScheduleDelayMillis(): number {
  const raw = runtimeEnv("OTEL_BSP_SCHEDULE_DELAY_MILLIS")?.trim();
  if (!raw) {
    return 5000;
  }
  const parsed = Number.parseInt(raw, 10);
  return Number.isFinite(parsed) && parsed > 0 ? parsed : 5000;
}

/**
 * Register Node TracerProvider + W3C propagators when an OTLP traces URL is configured.
 * Idempotent. Skipped when `OTEL_SDK_DISABLED=true` or no traces URL.
 */
export function registerAdminWebNodeTelemetry(): void {
  if (adminWebTracingRegistered) {
    return;
  }

  if (runtimeEnv("OTEL_SDK_DISABLED") === "true") {
    if (shouldLogRegistrationHints()) {
      console.info(sanitizeStructuredLogPayload({
          prefix: LOG_PREFIX,
          event: "otel_registration_skipped",
          reason: "OTEL_SDK_DISABLED",
        }),
      );
    }
    return;
  }

  const tracesUrl = resolveOtlpTracesHttpUrl();
  if (!tracesUrl) {
    if (shouldLogRegistrationHints()) {
      console.info(sanitizeStructuredLogPayload({
          prefix: LOG_PREFIX,
          event: "otel_registration_skipped",
          reason: "no_otlp_traces_url",
          hint: "Set OTEL_EXPORTER_OTLP_ENDPOINT or OTEL_EXPORTER_OTLP_TRACES_ENDPOINT at runtime, then restart.",
        }),
      );
    }
    return;
  }

  if (runtimeEnv("ADMIN_WEB_OTEL_DIAG") === "1") {
    diag.setLogger(new DiagConsoleLogger(), DiagLogLevel.DEBUG);
  }

  const serviceName = runtimeEnv("OTEL_SERVICE_NAME")?.trim() || "admin-web";
  const serviceVersion = runtimeEnv("OTEL_SERVICE_VERSION")?.trim() || "0.1.0";
  const deploymentEnvironment =
    runtimeEnv("ADMIN_WEB_ENVIRONMENT")?.trim() ||
    runtimeEnv("OTEL_DEPLOYMENT_ENV")?.trim() ||
    "unknown";

  const resource = Resource.default().merge(
    new Resource({
      "service.name": serviceName,
      "service.version": serviceVersion,
      "deployment.environment": deploymentEnvironment,
    }),
  );

  const provider = new NodeTracerProvider({ resource });
  const timeoutRaw = runtimeEnv("OTEL_EXPORTER_OTLP_TIMEOUT")?.trim();
  const timeoutMillis = timeoutRaw ? Number.parseFloat(timeoutRaw) * 1000 : 10_000;

  const exporter = new OTLPTraceExporter({
    url: tracesUrl,
    timeoutMillis: Number.isFinite(timeoutMillis) ? timeoutMillis : 10_000,
  });

  const scheduledDelayMillis = parseBatchScheduleDelayMillis();

  provider.addSpanProcessor(
    new BatchSpanProcessor(exporter, {
      scheduledDelayMillis,
    }),
  );

  provider.register({
    propagator: new CompositePropagator({
      propagators: [new W3CTraceContextPropagator(), new W3CBaggagePropagator()],
    }),
  });

  adminWebTracingRegistered = true;

  if (shouldLogRegistrationHints()) {
    console.info(sanitizeStructuredLogPayload({
        prefix: LOG_PREFIX,
        event: "otel_registration_enabled",
        tracesUrl: redactUrlForLog(tracesUrl),
        serviceName,
        batchScheduleDelayMillis: scheduledDelayMillis,
      }),
    );
  }
}
