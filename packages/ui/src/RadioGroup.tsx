"use client";

import type { ReactNode } from "react";
import { cn } from "./lib/cn";

export interface RadioOption<T extends string> {
  value: T;
  label: ReactNode;
}

export interface RadioGroupProps<T extends string> {
  name: string;
  value: T;
  onChange: (value: T) => void;
  options: RadioOption<T>[];
  className?: string;
}

export function RadioGroup<T extends string>({
  name,
  value,
  onChange,
  options,
  className,
}: RadioGroupProps<T>) {
  return (
    <div className={cn("flex flex-col gap-2", className)} role="radiogroup">
      {options.map((opt) => (
        <label
          key={opt.value}
          className="flex min-h-12 cursor-pointer items-center gap-3 text-sm text-onSurface"
        >
          <input
            type="radio"
            name={name}
            value={opt.value}
            checked={value === opt.value}
            onChange={() => onChange(opt.value)}
            className="h-4 w-4 border-outline text-primary-600 focus:ring-primary-500"
          />
          <span>{opt.label}</span>
        </label>
      ))}
    </div>
  );
}
