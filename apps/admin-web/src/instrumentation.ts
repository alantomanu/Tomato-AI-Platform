/**
 * Next.js server entry: register OpenTelemetry when OTLP is configured (Node runtime only).
 * @see https://nextjs.org/docs/app/api-reference/file-conventions/instrumentation
 */
export async function register(): Promise<void> {
  if (process.env["NEXT_RUNTIME"] === "edge") {
    return;
  }

  const { registerAdminWebNodeTelemetry } = await import(
    "./server/telemetry/registerAdminWebNodeTelemetry"
  );
  registerAdminWebNodeTelemetry();
}
