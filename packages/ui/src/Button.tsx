"use client";

import type { AnchorHTMLAttributes, ButtonHTMLAttributes, ReactNode } from "react";
import { cn } from "./lib/cn";

export type ButtonVariant =
  | "primary"
  | "accent"
  | "tonal"
  | "outline"
  | "ghost"
  | "danger"
  | "link";

export type ButtonSize = "sm" | "md" | "lg";

const variantClasses: Record<ButtonVariant, string> = {
  primary:
    "rounded-full bg-primary-600 text-white shadow-sm hover:bg-primary-700 focus-visible:ring-primary-500 disabled:opacity-60",
  accent:
    "rounded-full bg-accent-orange text-white shadow-sm hover:bg-accent-orange/90 focus-visible:ring-accent-orange disabled:opacity-60",
  tonal:
    "rounded-full bg-primary-50 text-primary-900 shadow-sm ring-1 ring-primary-100 hover:bg-primary-100 focus-visible:ring-primary-500 disabled:opacity-60",
  outline:
    "rounded-full border border-outline bg-surfaceLow text-onSurface shadow-sm hover:bg-surfaceContainer focus-visible:ring-primary-500 disabled:opacity-60",
  ghost:
    "rounded-full text-onSurface hover:bg-surfaceContainer focus-visible:ring-primary-500 disabled:opacity-60",
  danger:
    "rounded-full bg-error text-white shadow-sm hover:bg-error/90 focus-visible:ring-error disabled:opacity-60",
  link:
    "rounded-lg bg-transparent p-0 font-semibold text-primary-600 underline underline-offset-2 decoration-primary-600/35 hover:text-primary-800 hover:decoration-primary-800/50 focus-visible:ring-primary-500 disabled:opacity-60",
};

const sizeClasses: Record<ButtonSize, string> = {
  sm: "min-h-9 px-3 py-2 text-xs font-semibold",
  md: "min-h-12 px-4 py-2.5 text-sm font-semibold",
  lg: "min-h-14 px-5 py-3 text-base font-semibold",
};

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  loading?: boolean;
  leadingIcon?: ReactNode;
  trailingIcon?: ReactNode;
}

export function Button({
  variant = "primary",
  size = "md",
  loading = false,
  leadingIcon,
  trailingIcon,
  className,
  disabled,
  children,
  type = "button",
  ...rest
}: ButtonProps) {
  const isLink = variant === "link";
  return (
    <button
      type={type}
      disabled={disabled || loading}
      className={cn(
        "inline-flex items-center justify-center gap-2 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-offset-2",
        variantClasses[variant],
        !isLink && sizeClasses[size],
        className,
      )}
      {...rest}
    >
      {loading ? (
        <span
          className="inline-block h-4 w-4 shrink-0 animate-spin rounded-full border-2 border-current border-t-transparent opacity-80"
          aria-hidden
        />
      ) : (
        leadingIcon
      )}
      {children}
      {!loading && trailingIcon}
    </button>
  );
}

/** Renders a Next.js-style link as a button-styled control (no nested interactive elements). */
export function ButtonLink({
  variant = "primary",
  size = "md",
  className,
  children,
  ...rest
}: Omit<AnchorHTMLAttributes<HTMLAnchorElement>, "href"> & {
  href: string;
  variant?: ButtonVariant;
  size?: ButtonSize;
}) {
  const { href, ...anchorRest } = rest as AnchorHTMLAttributes<HTMLAnchorElement> & {
    href: string;
  };
  const isLink = variant === "link";
  return (
    <a
      href={href}
      className={cn(
        "inline-flex items-center justify-center gap-2 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-offset-2",
        variantClasses[variant],
        !isLink && sizeClasses[size],
        className,
      )}
      {...anchorRest}
    >
      {children}
    </a>
  );
}
