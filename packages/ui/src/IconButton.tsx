"use client";

import type { ButtonHTMLAttributes, ReactNode } from "react";
import { cn } from "./lib/cn";

export type IconButtonSize = "sm" | "md" | "lg";

const sizeMap: Record<IconButtonSize, string> = {
  sm: "h-9 w-9 min-h-9 min-w-9",
  md: "h-11 w-11 min-h-11 min-w-11",
  lg: "h-12 w-12 min-h-12 min-w-12",
};

export interface IconButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  "aria-label": string;
  size?: IconButtonSize;
  variant?: "default" | "outline" | "ghost" | "danger";
  children: ReactNode;
}

export function IconButton({
  size = "md",
  variant = "default",
  className,
  children,
  type = "button",
  ...rest
}: IconButtonProps) {
  const variantClass =
    variant === "outline"
      ? "border border-outlineVariant bg-surface text-onSurfaceVariant hover:bg-surfaceContainer hover:text-onSurface"
      : variant === "ghost"
        ? "text-onSurfaceVariant hover:bg-surfaceContainer hover:text-onSurface"
        : variant === "danger"
          ? "text-error hover:bg-error/10 hover:text-error"
          : "border border-outlineVariant bg-surface text-onSurfaceVariant hover:bg-surfaceContainer hover:text-onSurface";

  return (
    <button
      type={type}
      className={cn(
        "inline-flex shrink-0 items-center justify-center rounded-xl transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-500 focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-60",
        sizeMap[size],
        variantClass,
        className,
      )}
      {...rest}
    >
      {children}
    </button>
  );
}
