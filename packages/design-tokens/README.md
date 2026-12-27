# @fsdp/design-tokens

Day-one theme package for all FSDP Next.js portals.

## Usage

1. Add `"@fsdp/design-tokens": "workspace:*"` to the app `package.json`.
2. In `src/app/globals.css` (before Tailwind):

   ```css
   @import "@fsdp/design-tokens/tokens.css";
   ```

3. In `tailwind.config.js`:

   ```js
   presets: [require("@fsdp/design-tokens/tailwind-preset")],
   ```

4. Set `data-theme="fsdp-light"` on `<html>` (see `theme-meta.ts`).
5. Add `@fsdp/design-tokens` to `transpilePackages` if the app imports `./theme-meta`.

Canonical documentation: repo root **`DESIGN.md`**.
