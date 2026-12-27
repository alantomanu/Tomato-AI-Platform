type ClassInput = string | number | false | null | undefined;

/**
 * Tiny class composer for Tailwind. Filters falsy values and joins with a single
 * space. Avoids pulling in `clsx` / `tailwind-merge` for the small number of
 * conditional class joins we currently need.
 */
export function cn(...inputs: ClassInput[]): string {
  const parts: string[] = [];
  for (const input of inputs) {
    if (!input && input !== 0) {
      continue;
    }
    parts.push(String(input));
  }
  return parts.join(" ");
}
