import type { ReactNode } from "react";
import { cn } from "./lib/cn";

export interface PageHeaderProps {
  title: string | ReactNode;
  subtitle?: string | ReactNode;
  description?: string;
  breadcrumbs?: ReactNode;
  actions?: ReactNode;
  showBackButton?: boolean;
  onBack?: () => void;
  dense?: boolean;
}

export function PageHeader({
  title,
  subtitle,
  description,
  breadcrumbs,
  actions,
  showBackButton,
  onBack,
  dense,
}: PageHeaderProps) {
  const titleClass = dense
    ? "text-base font-semibold tracking-[-0.01em] text-onSurface sm:text-lg"
    : "text-xl font-semibold tracking-[-0.015em] text-onSurface sm:text-2xl";
  const subtitleClass = dense
    ? "mt-0.5 text-xs font-medium tabular-nums tracking-wide text-onSurfaceVariant"
    : "mt-1 text-sm font-semibold tabular-nums tracking-wide text-onSurfaceVariant sm:text-base";
  const descriptionClass = dense
    ? "mt-1 max-w-2xl text-xs leading-relaxed text-onSurfaceVariant"
    : "mt-1.5 max-w-2xl text-sm leading-relaxed text-onSurfaceVariant sm:text-base sm:leading-relaxed";

  return (
    <div>
      {breadcrumbs ? <div className="mb-3">{breadcrumbs}</div> : null}
      <div
        className={cn(
          "flex flex-row flex-wrap items-start justify-between gap-3",
          dense ? "mb-3 sm:mb-4" : "mb-5 sm:mb-6",
        )}
      >
        <div className="min-w-0 flex-1">
          <h1 className={titleClass}>{title}</h1>
          {subtitle ? <p className={subtitleClass}>{subtitle}</p> : null}
          {description ? <p className={descriptionClass}>{description}</p> : null}
        </div>
        {actions || showBackButton ? (
          <div className="flex w-full shrink-0 items-center justify-end gap-2 sm:w-auto">
            {actions}
            {showBackButton && onBack ? (
              <button
                type="button"
                onClick={onBack}
                className="inline-flex items-center gap-2 rounded-lg border border-outlineVariant bg-surface px-3 py-1.5 text-sm font-medium text-onSurface transition-colors hover:bg-surfaceContainer focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-500 focus-visible:ring-offset-2"
              >
                Back
              </button>
            ) : null}
          </div>
        ) : null}
      </div>
    </div>
  );
}
