import {
  context,
  propagation,
  ROOT_CONTEXT,
  SpanStatusCode,
  trace,
} from "@opentelemetry/api";

import { traceIdFromTraceparent } from "@/server/bff/outgoingTraceContext";

import { headersTextMapGetter, headersTextMapSetter } from "./headerPropagation";
import { isAdminWebNodeTracingEnabled } from "./registerAdminWebNodeTelemetry";

const TRACER_NAME = "@fsdp/admin-web";

function dropUndefined(attrs: Record<string, string | undefined>): Record<string, string> {
  const out: Record<string, string> = {};
  for (const [k, v] of Object.entries(attrs)) {
    if (v !== undefined) {
      out[k] = v;
    }
  }
  return out;
}

/**
 * Run `fn` inside an active span when admin-web Node tracing is enabled; otherwise `fn()` only.
 */
export async function withActiveServerSpan<T>(
  name: string,
  attributes: Record<string, string | undefined>,
  fn: () => Promise<T>,
): Promise<T> {
  if (!isAdminWebNodeTracingEnabled()) {
    return fn();
  }

  const tracer = trace.getTracer(TRACER_NAME);
  const attrs = dropUndefined(attributes);

  return tracer.startActiveSpan(name, { attributes: attrs }, async (span) => {
    try {
      return await fn();
    } catch (err) {
      span.recordException(err as Error);
      span.setStatus({ code: SpanStatusCode.ERROR });
      throw err;
    } finally {
      span.end();
    }
  });
}

/**
 * Extract W3C context from the incoming request, run `fn` under a BFF span, and inject
 * propagation into `headers` before the upstream `fetch`.
 */
export async function runBffUpstreamSpan<T>(
  request: Request,
  spanName: string,
  attributes: Record<string, string | undefined>,
  fn: (injectPropagation: (headers: Headers) => void) => Promise<T>,
): Promise<T> {
  if (!isAdminWebNodeTracingEnabled()) {
    return fn(() => {
      /* no-op when tracing is off */
    });
  }

  const parentContext = propagation.extract(
    ROOT_CONTEXT,
    request.headers,
    headersTextMapGetter,
  );

  return context.with(parentContext, async () => {
    const tracer = trace.getTracer(TRACER_NAME);
    const attrs = dropUndefined(attributes);

    return tracer.startActiveSpan(spanName, { attributes: attrs }, async (span) => {
      const injectPropagation = (headers: Headers): void => {
        propagation.inject(context.active(), headers, headersTextMapSetter);
        const xTrace = headers.get("X-Trace-ID")?.trim();
        if (!xTrace) {
          const tp = headers.get("traceparent")?.trim();
          const tid = tp ? traceIdFromTraceparent(tp) : null;
          if (tid) {
            headers.set("X-Trace-ID", tid);
          }
        }
      };

      try {
        return await fn(injectPropagation);
      } catch (err) {
        span.recordException(err as Error);
        span.setStatus({ code: SpanStatusCode.ERROR });
        throw err;
      } finally {
        span.end();
      }
    });
  });
}
