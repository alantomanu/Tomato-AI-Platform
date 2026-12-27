"use client";

import type { ReactNode } from "react";
import { cn } from "./lib/cn";

export type AlertVariant = "info" | "success" | "warning" | "error";

const alertTone: Record<AlertVariant, string> = {
  info: "border-info/30 bg-primary-50 text-onSurface",
  success: "border-success/30 bg-success/10 text-onSurface",
  warning: "border-warning/40 bg-warning/10 text-onSurface",
  error: "border-error/40 bg-error/10 text-error",
};

export interface AlertProps {
  variant?: AlertVariant;
  title?: string;
  children: ReactNode;
  onDismiss?: () => void;
  dismissLabel?: string;
  className?: string;
  role?: "alert" | "status";
}

export function Alert({
  variant = "info",
  title,
  children,
  onDismiss,
  dismissLabel = "Dismiss",
  className,
  role,
}: AlertProps) {
  const autoRole = variant === "error" ? "alert" : "status";
  return (
    <div
      role={role ?? autoRole}
      className={cn(
        "flex shrink-0 items-start justify-between gap-3 rounded-xl border px-4 py-3 text-sm",
        alertTone[variant],
        className,
      )}
    >
      <div className="min-w-0 flex-1">
        {title ? <p className="font-semibold text-onSurface">{title}</p> : null}
        <div className={cn(title && "mt-1", "leading-relaxed")}>{children}</div>
      </div>
      {onDismiss ? (
        <button
          type="button"
          onClick={onDismiss}
          className="shrink-0 rounded-lg px-2 py-1 text-xs font-medium text-onSurface hover:bg-surfaceLow/60 focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-500"
        >
          {dismissLabel}
        </button>
      ) : null}
    </div>
  );
}
