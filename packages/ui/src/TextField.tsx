"use client";

import type { InputHTMLAttributes, ReactNode } from "react";
import { useId } from "react";
import { cn } from "./lib/cn";

export interface TextFieldProps extends Omit<InputHTMLAttributes<HTMLInputElement>, "size"> {
  label?: string;
  helperText?: string;
  error?: string;
  /** Visible label; use `label` with sr-only wrapper when using aria-label only */
  hideLabelVisually?: boolean;
  inputClassName?: string;
}

export function TextField({
  label,
  helperText,
  error,
  hideLabelVisually,
  id,
  className,
  inputClassName,
  disabled,
  ...inputProps
}: TextFieldProps) {
  const uid = useId();
  const inputId = id ?? uid;
  const describedBy =
    [error ? `${inputId}-error` : "", helperText ? `${inputId}-helper` : ""].filter(Boolean).join(" ") ||
    undefined;

  return (
    <div className={cn("w-full", className)}>
      {label ? (
        <label
          htmlFor={inputId}
          className={cn(
            "mb-1.5 block text-sm font-medium text-onSurface",
            hideLabelVisually && "sr-only",
          )}
        >
          {label}
        </label>
      ) : null}
      <input
        id={inputId}
        disabled={disabled}
        aria-invalid={error ? "true" : undefined}
        aria-describedby={describedBy}
        className={cn(
          "box-border w-full min-h-12 rounded-lg border border-outline bg-surfaceLow px-3 py-2.5 text-sm text-onSurface shadow-sm outline-none transition placeholder:text-onSurfaceVariant focus:border-primary-500 focus:ring-2 focus:ring-primary-200/60 disabled:cursor-not-allowed disabled:opacity-50",
          error && "border-error focus:border-error focus:ring-error/30",
          inputClassName,
        )}
        {...inputProps}
      />
      {error ? (
        <p id={`${inputId}-error`} className="mt-1.5 text-sm text-error" role="alert">
          {error}
        </p>
      ) : helperText ? (
        <p id={`${inputId}-helper`} className="mt-1.5 text-sm text-onSurfaceVariant">
          {helperText}
        </p>
      ) : null}
    </div>
  );
}
