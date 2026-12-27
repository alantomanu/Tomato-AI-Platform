"use client";

import { useId, useState, type ReactNode } from "react";

import { cn } from "./lib/cn";

export interface TooltipProps {
  /** Full text shown in the tooltip (e.g. untruncated message). */
  label: string;
  children: ReactNode;
  /** Additional classes on the focus/hover trigger wrapper around `children`. */
  className?: string;
  /** Panel styling — `inverse` matches dense admin chrome on dark tooltips. */
  panelClassName?: string;
}

/**
 * Accessible tooltip for truncated or supplementary text: shows on hover and keyboard focus.
 */
export function Tooltip({ label, children, className, panelClassName }: TooltipProps) {
  const tooltipId = useId();
  const [open, setOpen] = useState(false);

  return (
    <span
      className={cn("relative inline-flex max-w-full min-w-0", className)}
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
    >
      <span
        tabIndex={0}
        className={cn(
          "min-w-0 max-w-full cursor-help outline-none",
          "focus-visible:ring-2 focus-visible:ring-primary-500 focus-visible:ring-offset-2",
        )}
        aria-describedby={open ? tooltipId : undefined}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
      >
        {children}
      </span>
      {open ? (
        <span
          id={tooltipId}
          role="tooltip"
          className={cn(
            "pointer-events-none absolute bottom-full left-0 z-50 mb-1 max-h-72 w-[min(22rem,calc(100vw-2rem))] translate-y-0.5 origin-bottom overflow-y-auto whitespace-pre-wrap wrap-break-word rounded-md border border-secondary-700 bg-secondary-900 px-3 py-2 text-left text-xs leading-snug text-white opacity-100 shadow-lg transition-opacity duration-150",
            panelClassName,
          )}
        >
          {label}
        </span>
      ) : null}
    </span>
  );
}
