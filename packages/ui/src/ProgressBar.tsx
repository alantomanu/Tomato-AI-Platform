import { cn } from "./lib/cn";

export interface ProgressBarProps {
  value: number;
  max?: number;
  className?: string;
  trackClassName?: string;
  /** Adds shimmer when queued/running (matches globals `.lp-queue-progress-track`) */
  shimmer?: boolean;
  "aria-label"?: string;
}

export function ProgressBar({
  value,
  max = 100,
  className,
  trackClassName,
  shimmer,
  "aria-label": ariaLabel,
}: ProgressBarProps) {
  const pct = Math.min(100, Math.max(0, Math.round((value / max) * 100)));
  return (
    <div
      role="progressbar"
      aria-valuenow={pct}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-label={ariaLabel}
      className={cn(
        "relative h-2.5 w-full overflow-hidden rounded-full bg-surfaceHigh",
        shimmer && "lp-queue-progress-track isolate",
        className,
      )}
    >
      <div
        aria-hidden
        className={cn(
          "h-full rounded-full bg-primary-600 transition-[width] duration-300 ease-out motion-reduce:transition-none",
          trackClassName,
        )}
        style={{ width: `${pct}%` }}
      />
    </div>
  );
}
