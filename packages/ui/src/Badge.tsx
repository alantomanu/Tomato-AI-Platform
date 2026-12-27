import type { HTMLAttributes, ReactNode } from "react";
import { cn } from "./lib/cn";

export type BadgeVariant =
  | "neutral"
  | "info"
  | "success"
  | "warning"
  | "error"
  | "accent"
  | "primary";

const badgeVariants: Record<BadgeVariant, string> = {
  neutral: "bg-surfaceContainer text-onSurface ring-outlineVariant",
  info: "bg-primary-100 text-primary-900 ring-primary-200",
  success: "bg-success/15 text-onSurface ring-success/30",
  warning: "bg-warning/15 text-onSurface ring-warning/40",
  error: "bg-error/10 text-error ring-error/30",
  accent: "bg-accent-orange-muted text-onSurface ring-accent-orange/25",
  primary: "bg-primary-200 text-primary-900 ring-primary-300",
};

export interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  variant?: BadgeVariant;
  icon?: ReactNode;
}

export function Badge({ variant = "neutral", icon, className, children, ...rest }: BadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex max-w-full items-center gap-1 rounded-md px-2 py-0.5 text-xs font-semibold ring-1",
        badgeVariants[variant],
        className,
      )}
      {...rest}
    >
      {icon ? <span className="shrink-0 [&_svg]:h-3.5 [&_svg]:w-3.5">{icon}</span> : null}
      <span className="min-w-0 truncate">{children}</span>
    </span>
  );
}
