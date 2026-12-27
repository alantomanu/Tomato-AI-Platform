"use client";

import type { TextareaHTMLAttributes } from "react";
import { cn } from "./lib/cn";

export type TextareaProps = TextareaHTMLAttributes<HTMLTextAreaElement>;

export function Textarea({ className, ...rest }: TextareaProps) {
  return (
    <textarea
      className={cn(
        "box-border w-full min-h-[7rem] rounded-lg border border-outline bg-surfaceLow px-3 py-2.5 text-sm text-onSurface shadow-sm outline-none transition placeholder:text-onSurfaceVariant focus:border-primary-500 focus:ring-2 focus:ring-primary-200/60 disabled:opacity-50",
        className,
      )}
      {...rest}
    />
  );
}
