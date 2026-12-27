/**
 * Runtime configuration for this Next app.
 *
 * **Build once, run anywhere:** do not use `NEXT_PUBLIC_*` or other env vars baked into the client bundle
 * for deploy-time settings. Load `getRuntimeBootstrapConfig()` for display metadata and feature toggles;
 * API traffic uses the same-origin gateway via `getBackendApiV1BaseUrl()` (`/api/v1`).
 */

export {
  getBackendApiV1BaseUrl,
  getRuntimeBootstrapConfig,
} from "@/services/runtimeConfigService";
export type { RuntimeBootstrapConfig } from "@/types/runtimeConfig";
