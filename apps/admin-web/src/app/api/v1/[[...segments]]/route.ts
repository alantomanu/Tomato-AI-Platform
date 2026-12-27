import { trace } from "@opentelemetry/api";
import { resolveBackendApiBaseUrl } from "@fsdp/web-config";
import type { NextRequest } from "next/server";
import { NextResponse } from "next/server";

import { getPlatformUserApplicationAccessToken } from "@/server/bff/fsdpApplicationToken";
import { resolveBffV1Segments } from "@/server/bff/fsdpBffPathPolicy";
import {
  createOutgoingTraceparent,
  traceIdFromTraceparent,
} from "@/server/bff/outgoingTraceContext";
import { isAdminWebNodeTracingEnabled } from "@/server/telemetry/registerAdminWebNodeTelemetry";
import { runBffUpstreamSpan } from "@/server/telemetry/runWithServerSpan";
import { sanitizeSetCookieForSameSiteBff } from "@/server/bff/sanitizeSetCookie";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const PASSTHROUGH_RESPONSE_HEADERS = [
  "cache-control",
  "content-type",
  "etag",
  "x-request-id",
  "x-correlation-id",
  "x-trace-id",
  "traceparent",
  "tracestate",
] as const;

const CLIENT_HINT_HEADER_NAMES = [
  "sec-ch-ua",
  "sec-ch-ua-mobile",
  "sec-ch-ua-platform",
  "sec-ch-ua-arch",
  "sec-ch-ua-model",
] as const;

type RouteParams = { segments?: string[] };

async function proxyToPlatformUser(
  request: NextRequest,
  segments: string[] | undefined,
): Promise<NextResponse> {
  const allowed = resolveBffV1Segments(segments);
  if (!allowed) {
    return NextResponse.json({ error: "Not found" }, { status: 404 });
  }

  const apiBaseUrl = resolveBackendApiBaseUrl();
  if (!apiBaseUrl) {
    return NextResponse.json(
      {
        error:
          "Server misconfiguration: set API_BASE_URL to the FastAPI origin (no /api/v1 suffix).",
      },
      { status: 500 },
    );
  }

  const upstreamPath = allowed.join("/");
  const upstreamUrl = new URL(
    `/api/v1/${upstreamPath}`,
    `${apiBaseUrl.replace(/\/$/, "")}/`,
  );
  upstreamUrl.search = request.nextUrl.searchParams.toString();

  const method = request.method;

  return runBffUpstreamSpan(
    request,
    `bff.proxy ${method}`,
    {
      "http.request.method": method,
      "http.route": "/api/v1/[...segments]",
      "next.bff.upstream_path": `api/v1/${upstreamPath}`,
    },
    async (injectPropagation) => {
      const headers = new Headers();

      const accept = request.headers.get("accept");
      if (accept) {
        headers.set("Accept", accept);
      }
      const contentType = request.headers.get("content-type");
      if (contentType) {
        headers.set("Content-Type", contentType);
      }
      const userAgent = request.headers.get("user-agent");
      if (userAgent) {
        headers.set("User-Agent", userAgent);
      }
      const acceptLanguage = request.headers.get("accept-language");
      if (acceptLanguage) {
        headers.set("Accept-Language", acceptLanguage);
      }

      const browserOrigin = request.headers.get("origin");
      if (browserOrigin) {
        headers.set("Origin", browserOrigin);
      }
      const referer = request.headers.get("referer");
      if (referer) {
        headers.set("Referer", referer);
      }

      for (const name of CLIENT_HINT_HEADER_NAMES) {
        const value = request.headers.get(name);
        if (value) {
          headers.set(name, value);
        }
      }

      const forwardOrCreate = (name: string, incoming: string | null) => {
        const v = incoming?.trim();
        headers.set(name, v && v.length > 0 ? v : crypto.randomUUID());
      };
      forwardOrCreate("X-Correlation-ID", request.headers.get("x-correlation-id"));
      forwardOrCreate("X-Request-ID", request.headers.get("x-request-id"));
      const traceId = request.headers.get("x-trace-id")?.trim();
      if (traceId) {
        headers.set("X-Trace-ID", traceId);
      }

      if (isAdminWebNodeTracingEnabled()) {
        injectPropagation(headers);
      } else {
        for (const name of ["traceparent", "tracestate", "baggage"] as const) {
          const value = request.headers.get(name);
          if (value) {
            headers.set(name, value);
          }
        }

        if (!headers.get("traceparent")?.trim()) {
          const synthetic = createOutgoingTraceparent();
          headers.set("traceparent", synthetic);
          if (!traceId) {
            const fromTp = traceIdFromTraceparent(synthetic);
            if (fromTp) {
              headers.set("X-Trace-ID", fromTp);
            }
          }
        }
      }

      const appJwt = await getPlatformUserApplicationAccessToken();
      if (appJwt) {
        headers.set("Authorization", `Bearer ${appJwt}`);
      }

      const init: RequestInit = {
        method,
        headers,
        redirect: "manual",
      };

      if (method !== "GET" && method !== "HEAD") {
        const body = await request.arrayBuffer();
        if (body.byteLength > 0) {
          init.body = body;
        }
      }

      const upstream = await fetch(upstreamUrl, init);
      trace.getActiveSpan()?.setAttribute("http.response.status_code", upstream.status);

      const out = new NextResponse(upstream.body, {
        status: upstream.status,
        statusText: upstream.statusText,
      });

      for (const name of PASSTHROUGH_RESPONSE_HEADERS) {
        const value = upstream.headers.get(name);
        if (value) {
          out.headers.set(name, value);
        }
      }

      const location = upstream.headers.get("location");
      if (location) {
        out.headers.set("Location", location);
      }

      for (const raw of upstream.headers.getSetCookie()) {
        out.headers.append(
          "Set-Cookie",
          sanitizeSetCookieForSameSiteBff(raw),
        );
      }

      return out;
    },
  );
}

export async function GET(
  request: NextRequest,
  context: { params: Promise<RouteParams> },
): Promise<NextResponse> {
  const { segments } = await context.params;
  return proxyToPlatformUser(request, segments);
}

export async function HEAD(
  request: NextRequest,
  context: { params: Promise<RouteParams> },
): Promise<NextResponse> {
  const { segments } = await context.params;
  return proxyToPlatformUser(request, segments);
}

export async function POST(
  request: NextRequest,
  context: { params: Promise<RouteParams> },
): Promise<NextResponse> {
  const { segments } = await context.params;
  return proxyToPlatformUser(request, segments);
}

export async function PUT(
  request: NextRequest,
  context: { params: Promise<RouteParams> },
): Promise<NextResponse> {
  const { segments } = await context.params;
  return proxyToPlatformUser(request, segments);
}

export async function PATCH(
  request: NextRequest,
  context: { params: Promise<RouteParams> },
): Promise<NextResponse> {
  const { segments } = await context.params;
  return proxyToPlatformUser(request, segments);
}

export async function DELETE(
  request: NextRequest,
  context: { params: Promise<RouteParams> },
): Promise<NextResponse> {
  const { segments } = await context.params;
  return proxyToPlatformUser(request, segments);
}
