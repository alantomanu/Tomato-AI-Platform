export {
  API_BASE_URL_ENV_KEY,
  assertProductionBootstrapEnv,
  buildFeatureTogglesFromProcessEnv,
  resolveBackendApiBaseUrl,
  resolveDeploymentEnvironment,
  resolveWebAppDisplayName,
  type DeploymentEnvironment,
} from "./bootstrap-env";

export {
  DEFAULT_OPERATOR_SAFE_FALLBACK,
  extractDetailFromApiJsonPayload,
  readOperatorFacingApiError,
  sanitizeOperatorFacingDetail,
} from "./user-facing-api-error";

export {
  LOG_REDACTED,
  LOG_REDACTED_URL,
  formatUnknownForSafeLog,
  redactSecretsInString,
  redactUrlForLog,
  sanitizeStructuredLogPayload,
} from "./log-redaction";

export { prepareNextIntlMessages } from "./prepare-next-intl-messages";

export {
  extractErrorCodeFromApiJsonPayload,
  resolveApiErrorMessage,
  type ApiErrorPayload,
  type ErrorTranslateFn,
} from "./resolveApiError";

export {
  bundledApiErrorTranslate,
  isKnownApiErrorCode,
} from "./bundledApiErrorTranslate";
