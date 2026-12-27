import type { ReactNode } from "react";
import { cn } from "./lib/cn";

export interface EmptyStateProps {
  title: string;
  description: string;
  action?: ReactNode;
  illustration?: ReactNode;
  className?: string;
}

export function EmptyState({
  title,
  description,
  action,
  illustration,
  className,
}: EmptyStateProps) {
  return (
    <div
      className={cn(
        "rounded-xl border border-dashed border-outline bg-surfaceContainer/80 px-6 py-10 text-center sm:px-8",
        className,
      )}
    >
      {illustration ? (
        <div className="mx-auto mb-4 flex justify-center text-primary-600">{illustration}</div>
      ) : null}
      <p className="text-sm font-medium text-onSurface">{title}</p>
      <p className="mx-auto mt-2 max-w-lg text-sm leading-relaxed text-onSurfaceVariant">{description}</p>
      {action ? <div className="mt-6 flex justify-center">{action}</div> : null}
    </div>
  );
}
