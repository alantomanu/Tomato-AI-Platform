"use client";

import type { SelectHTMLAttributes } from "react";
import { useId } from "react";
import { cn } from "./lib/cn";

export interface SelectProps extends SelectHTMLAttributes<HTMLSelectElement> {
  label?: string;
  hideLabelVisually?: boolean;
}

export function Select({
  label,
  hideLabelVisually,
  id,
  className,
  children,
  disabled,
  ...rest
}: SelectProps) {
  const uid = useId();
  const selectId = id ?? uid;

  return (
    <div className={cn("w-full", className)}>
      {label ? (
        <label
          htmlFor={selectId}
          className={cn(
            "mb-1.5 block text-sm font-medium text-onSurface",
            hideLabelVisually && "sr-only",
          )}
        >
          {label}
        </label>
      ) : null}
      <select
        id={selectId}
        disabled={disabled}
        className={cn(
          "box-border w-full min-h-12 rounded-lg border border-outline bg-surfaceLow px-3 py-2.5 text-sm text-onSurface shadow-sm outline-none transition focus:border-primary-500 focus:ring-2 focus:ring-primary-200/60 disabled:cursor-not-allowed disabled:opacity-50",
        )}
        {...rest}
      >
        {children}
      </select>
    </div>
  );
}
