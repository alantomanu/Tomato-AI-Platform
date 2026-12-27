import type { TextMapGetter, TextMapSetter } from "@opentelemetry/api";

/** W3C Trace Context + baggage on Web `Headers` (Next.js `NextRequest` / outbound fetch). */
export const headersTextMapGetter: TextMapGetter<Headers> = {
  get(carrier, key): string | string[] | undefined {
    const value = carrier.get(key);
    return value === null ? undefined : value;
  },
  keys(carrier): string[] {
    return [...carrier.keys()];
  },
};

export const headersTextMapSetter: TextMapSetter<Headers> = {
  set(carrier, key, value): void {
    carrier.set(key, value);
  },
};
