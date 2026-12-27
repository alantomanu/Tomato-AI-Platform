/**
 * Observability and deployment settings must be read at **process runtime**
 * (inject env when the container/process starts), not baked into the Next bundle.
 *
 * Dynamic `process.env[name]` access avoids static replacement of known keys in some bundlers.
 */
export function runtimeEnv(name: string): string | undefined {
  return process.env[name];
}
