"use client";

import type { InputHTMLAttributes } from "react";
import { cn } from "./lib/cn";

export type InputProps = InputHTMLAttributes<HTMLInputElement>;

/** Unstyled input shell — prefer `TextField` for labelled fields. */
export function Input({ className, ...rest }: InputProps) {
  return (
    <input
      className={cn(
        "box-border w-full min-h-12 rounded-lg border border-outline bg-surfaceLow px-3 py-2.5 text-sm text-onSurface shadow-sm outline-none transition placeholder:text-onSurfaceVariant focus:border-primary-500 focus:ring-2 focus:ring-primary-200/60 disabled:opacity-50",
        className,
      )}
      {...rest}
    />
  );
}
