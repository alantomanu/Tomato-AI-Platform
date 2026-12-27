"use client";

import type { InputHTMLAttributes, ReactNode } from "react";
import { useId } from "react";
import { cn } from "./lib/cn";

export interface CheckboxProps extends Omit<InputHTMLAttributes<HTMLInputElement>, "type"> {
  label: ReactNode;
}

export function Checkbox({ label, id, className, disabled, ...rest }: CheckboxProps) {
  const uid = useId();
  const inputId = id ?? uid;

  return (
    <label
      className={cn(
        "inline-flex min-h-12 cursor-pointer items-start gap-3 text-sm text-onSurface",
        disabled && "cursor-not-allowed opacity-50",
        className,
      )}
    >
      <input
        id={inputId}
        type="checkbox"
        disabled={disabled}
        className="mt-1.5 h-4 w-4 shrink-0 rounded border-outline text-primary-600 focus:ring-2 focus:ring-primary-500"
        {...rest}
      />
      <span className="pt-0.5 leading-relaxed">{label}</span>
    </label>
  );
}
