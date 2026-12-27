type FlatStringMap = Record<string, string>;
type NestedMessages = Record<string, string | Record<string, unknown>>;

function nestFlatDotKeys(flat: FlatStringMap): NestedMessages {
  const output: NestedMessages = {};

  for (const [key, value] of Object.entries(flat)) {
    if (!key.includes(".")) {
      output[key] = value;
      continue;
    }

    const parts = key.split(".");
    let cursor = output;

    for (let index = 0; index < parts.length - 1; index += 1) {
      const part = parts[index];
      const existing = cursor[part];
      if (existing === undefined) {
        cursor[part] = {};
      } else if (typeof existing === "string") {
        throw new Error(
          `Cannot nest error key "${key}": "${part}" is already a leaf message.`,
        );
      }
      cursor = cursor[part] as NestedMessages;
    }

    cursor[parts[parts.length - 1]] = value;
  }

  return output;
}

function nestFlatDotKeySection(section: unknown): NestedMessages | undefined {
  if (!section || typeof section !== "object" || Array.isArray(section)) {
    return undefined;
  }
  return nestFlatDotKeys(section as FlatStringMap);
}

/** Adapt bundled locale JSON for next-intl (rule 31 dotted API error codes). */
export function prepareNextIntlMessages<T extends Record<string, unknown>>(
  messages: T,
): T {
  let output = messages;

  const nestedErrors = nestFlatDotKeySection(messages.errors);
  if (nestedErrors) {
    output = { ...output, errors: nestedErrors };
  }

  return output;
}
