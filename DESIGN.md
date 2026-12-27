# Design baseline — Tomato AI Platform

**Single source of truth** for web UI tokens. **Mandatory implementation path:**

**`DESIGN.md` (spec) → `@fsdp/design-tokens` (`tokens.css` + Tailwind preset) → each app `globals.css` (portal-only CSS) → app `tailwind.config.js` (content + font loading).**

Do not duplicate theme variables in app `globals.css`. Do not use raw hex, inline theme styles, or unmapped Tailwind palette classes in TSX.

## Theme package (day one)

| Artifact | Location |
|----------|----------|
| CSS variables | `packages/design-tokens/src/tokens.css` |
| Tailwind color map | `packages/design-tokens/tailwind-preset.js` |
| Viewport meta hex | `packages/design-tokens/src/theme-meta.ts` |

Every Next.js portal **must**:

1. Depend on `@fsdp/design-tokens` in `package.json`.
2. `@import "@fsdp/design-tokens/tokens.css";` at the top of `src/app/globals.css`.
3. `presets: [require("@fsdp/design-tokens/tailwind-preset")]` in `tailwind.config.js`.
4. Set `data-theme="fsdp-light"` on `<html>` (constant `FSDP_LIGHT_THEME_ATTRIBUTE`).
5. List `@fsdp/design-tokens` in `transpilePackages` when importing `theme-meta`.

## Typography

- **Font:** Manrope — loaded in each app root layout (`--font-manrope`); stack in Tailwind `fontFamily.sans`.

## Colors

### Primary (deep blue)

| Token | Hex |
|-------|-----|
| 600 (brand) | `#016BAE` |
| 700 | `#015892` |
| 900 | `#013354` |

### Accents

| Role | Hex |
|------|-----|
| Orange (CTA / emphasis) | `#D64000` |
| Orange vivid (never white text on this) | `#FF4C00` |
| Gold (secondary accent) | `#B79760` |

### Neutrals (light theme — admin-web / client-web shell)

| Role | Hex | CSS variable |
|------|-----|----------------|
| Page background | `#F9FAFB` | `--color-surface` |
| Raised panels (header, sidebar, cards) | `#FFFFFF` | `--color-surface-container-low` |
| Subtle section fill | `#F3F4F6` | `--color-surface-container` |
| Elevated section fill | `#E5E7EB` | `--color-surface-container-high` |
| Primary text | `#111827` | `--color-on-surface` |
| Muted text | `#6B7280` | `--color-on-surface-variant` |
| Border | `#D1D5DB` | `--color-outline` |
| Border subtle | `#E5E7EB` | `--color-outline-variant` |

### Status

| Role | Hex | CSS variable |
|------|-----|----------------|
| Success | `#10B981` | `--color-success` |
| Warning | `#F59E0B` | `--color-warning` |
| Error | `#DC2626` | `--color-error` |
| Info | `#016BAE` | `--color-info` |

## Spacing (8px grid only)

| Step | Value | CSS variable |
|------|-------|----------------|
| Micro | `4px` | — (use Tailwind `1`) |
| Tight | `8px` | `--spacing-xs` (0.5rem) |
| Normal | `16px` | `--spacing-sm` |
| Card / section | `24px` | `--spacing-md` |
| Major | `32px` | `--spacing-lg` |
| Large vertical | `48px` | `--spacing-xl` |

**Forbidden:** ad hoc spacing (`13px`, `19px`, `27px`, etc.).

## Layout (app chrome)

| Token | Value |
|-------|-------|
| Header height | `3.25rem` (`--app-header-height`) |
| Sidebar width | `16rem` (`--app-sidebar-width`) |
| Sidebar collapsed | `4rem` (`--app-sidebar-width-collapsed`) |
| Invite shell max width | `28rem` (`--invite-shell-max-width`) |

## Mobile-first breakpoints (Tailwind v4 defaults — mandatory)

Author styles **without** a prefix for the default (mobile) viewport. Enhance **only** with min-width prefixes. **Forbidden:** desktop-first layouts using `max-sm:`, `max-md:`, etc. as the primary responsive strategy.

| Prefix | Min width | Use |
|--------|-----------|-----|
| *(none)* | `< 640px` | **Design target 360px.** Single column, full-width controls, drawer navigation (admin-web). |
| `sm:` | `640px` | Slightly wider padding; still single-column unless rule 17 allows two columns. |
| `md:` | `768px` | Two-column grids where listed in feature specs; wider horizontal padding. |
| `lg:` | `1024px` | **admin-web:** persistent sidebar + main content split (see `AppShell`). |
| `xl:` | `1280px` | Dashboards, side panels, max content width containers. |
| `2xl:` | `1536px` | Cap content width — do not stretch forms edge-to-edge. |

## Navigation by app

| App | `< lg` (`1024px`) | `lg+` |
|-----|-------------------|-------|
| **admin-web** | Header + **overlay drawer sidebar** (`AppShell`). **Forbidden:** bottom tab bar. | Persistent collapsible sidebar + main content. |
| **client-web** (when added) | Bottom navigation for **3–5** top-level routes only. | Top or side navigation per feature spec in `DESIGN.md` (must be documented before implementation). |

## Touch and accessibility (mandatory)

- Minimum touch target: **48×48px** for every interactive control.
- Text contrast: **WCAG AA** minimum.
- Body text: **16px** minimum on mobile; **14px** minimum for secondary metadata only.
- Orange buttons with white text: **`#D64000` only** — not `#FF4C00`.
- Error UI: **`--color-error`** — not brand orange.
- Every screen: **loading**, **empty**, **error** states; **success** when the flow mutates data.
- Product confirmations: **modal** — not `window.confirm` / `alert` / `prompt` (rule **16**).

## Usage checklist

1. Document new tokens in this file, then add to `packages/design-tokens/src/tokens.css` and the Tailwind preset if needed.
2. Use Tailwind utilities bound to CSS variables (`bg-surface`, `text-on-surface`, `border-outline`, `bg-primary-600`, etc.).
3. Use **`next/image`** for images; **`next/link`** for internal routes.
4. Portal-specific CSS (vendor widgets, one-off animations) stays in that app’s `globals.css` — not in `@fsdp/design-tokens`.
