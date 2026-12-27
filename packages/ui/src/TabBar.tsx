"use client";

import type { ReactNode } from "react";
import { cn } from "./lib/cn";

export interface TabBarButtonProps {
  id: string;
  selected: boolean;
  onClick: () => void;
  controls: string;
  children: ReactNode;
}

export function TabBar({
  "aria-label": ariaLabel,
  children,
  className,
}: {
  "aria-label": string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex gap-1 rounded-xl border border-outlineVariant bg-surface/50 p-1",
        className,
      )}
      role="tablist"
      aria-label={ariaLabel}
    >
      {children}
    </div>
  );
}

export function TabBarButton({
  id,
  selected,
  onClick,
  controls,
  children,
}: TabBarButtonProps) {
  return (
    <button
      type="button"
      id={id}
      role="tab"
      aria-selected={selected}
      aria-controls={controls}
      onClick={onClick}
      className={cn(
        "rounded-lg px-4 py-2 text-sm font-medium transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-500 focus-visible:ring-offset-2",
        selected ? "bg-surfaceLow text-onSurface shadow-sm" : "text-onSurfaceVariant hover:text-onSurface",
      )}
    >
      {children}
    </button>
  );
}
