/**
 * Shared Tailwind theme extension — maps utilities to @fsdp/design-tokens CSS variables.
 * Each Next.js app: presets: [require("@fsdp/design-tokens/tailwind-preset")], plus app content paths.
 *
 * @type {import('tailwindcss').Config}
 */
module.exports = {
  theme: {
    extend: {
      colors: {
        surface: "var(--color-surface)",
        surfaceLow: "var(--color-surface-container-low)",
        surfaceContainer: "var(--color-surface-container)",
        surfaceHigh: "var(--color-surface-container-high)",
        onSurface: "var(--color-on-surface)",
        onSurfaceVariant: "var(--color-on-surface-variant)",
        outline: "var(--color-outline)",
        outlineVariant: "var(--color-outline-variant)",
        accent: {
          orange: "var(--color-accent-orange)",
          "orange-vivid": "var(--color-accent-orange-vivid)",
          gold: "var(--color-accent-gold)",
        },
        primary: {
          50: "var(--color-primary-50)",
          100: "var(--color-primary-100)",
          200: "var(--color-primary-200)",
          300: "var(--color-primary-300)",
          400: "var(--color-primary-400)",
          500: "var(--color-primary-500)",
          600: "var(--color-primary-600)",
          700: "var(--color-primary-700)",
          800: "var(--color-primary-800)",
          900: "var(--color-primary-900)",
        },
        secondary: {
          50: "var(--color-secondary-50)",
          100: "var(--color-secondary-100)",
          200: "var(--color-secondary-200)",
          300: "var(--color-secondary-300)",
          400: "var(--color-secondary-400)",
          500: "var(--color-secondary-500)",
          600: "var(--color-secondary-600)",
          700: "var(--color-secondary-700)",
          800: "var(--color-secondary-800)",
          900: "var(--color-secondary-900)",
          950: "var(--color-secondary-950)",
        },
        success: "var(--color-success)",
        warning: "var(--color-warning)",
        error: "var(--color-error)",
        info: "var(--color-info)",
      },
    },
  },
};
