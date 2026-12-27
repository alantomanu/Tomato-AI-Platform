import enMessages from "../messages/en.json";

import type { ErrorTranslateFn } from "./resolveApiError";

type ErrorCatalog = Record<string, string>;

const errors = (enMessages as { errors: ErrorCatalog }).errors;

export function isKnownApiErrorCode(code: string): boolean {
  const key = code.trim();
  return key.length > 0 && key in errors;
}

/** Default English resolver for non-React callers (services, fetch helpers). */
export const bundledApiErrorTranslate: ErrorTranslateFn = (key, values) => {
  const template = errors[key] ?? errors.unknown ?? "An unexpected error occurred.";
  if (!values || Object.keys(values).length === 0) {
    return template;
  }
  return Object.entries(values).reduce(
    (text, [name, value]) => text.replace(new RegExp(`\\{${name}\\}`, "g"), String(value)),
    template,
  );
};
