import {
  API_BASE_URL_ENV_KEY,
  buildFeatureTogglesFromProcessEnv,
  resolveBackendApiBaseUrl,
  resolveWebAppDisplayName,
} from "@fsdp/web-config";
import { NextResponse } from "next/server";

import { withActiveServerSpan } from "@/server/telemetry/runWithServerSpan";

export const runtime = "nodejs";

export async function GET(): Promise<NextResponse> {
  return withActiveServerSpan(
    "bootstrap.config",
    {
      "http.request.method": "GET",
      "http.route": "/bootstrap",
    },
    async () => {
      const backendApiBaseUrl = resolveBackendApiBaseUrl();

      if (!backendApiBaseUrl) {
        return NextResponse.json(
          {
            error: `Missing runtime configuration: ${API_BASE_URL_ENV_KEY}`,
          },
          {
            status: 500,
            headers: {
              "Cache-Control": "no-store",
            },
          },
        );
      }

      const featureToggles = buildFeatureTogglesFromProcessEnv();

      return NextResponse.json(
        {
          backendApiBaseUrl,
          featureToggles,
          metadata: {
            applicationName: resolveWebAppDisplayName(process.env, "Admin"),
            generatedAt: new Date().toISOString(),
          },
        },
        {
          status: 200,
          headers: {
            "Cache-Control": "no-store",
          },
        },
      );
    },
  );
}
