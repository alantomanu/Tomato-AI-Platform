"use client";

import type { ReactNode } from "react";
import { usePathname, useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { Breadcrumbs } from "@/components/layout/Breadcrumbs";
import { buildBreadcrumbsFromPath } from "@/components/layout/breadcrumbConfig";
import { ArrowLeftIcon } from "@/components/layout/icons";

export interface AdminPageContainerProps {
  title: string | ReactNode;
  /** Shown directly under the title (e.g. a short reference label). Use `description` for longer supporting copy. */
  subtitle?: string | ReactNode;
  description?: string;
  actions?: ReactNode;
  showBackButton?: boolean;
  /**
   * When true, the page fills `#app-main-content` height and the body becomes a flex column so a
   * child can use `flex-1 min-h-0` (e.g. a scrollable data table) without leaving a short capped card.
   */
  fillMainHeight?: boolean;
  /**
   * Smaller title/subtitle, tighter padding/margins — for tool-style pages (e.g. split editor + chat)
   * where the main work happens below the header.
   */
  denseHeader?: boolean;
  children: ReactNode;
}

/**
 * Centered, responsive content container used by every authenticated admin
 * page. Provides a consistent page header (title + description + optional
 * action area) followed by the page body.
 */
export function AdminPageContainer({
  title,
  subtitle,
  description,
  actions,
  showBackButton = true,
  fillMainHeight = false,
  denseHeader = false,
  children,
}: AdminPageContainerProps) {
  const t = useTranslations("common");
  const router = useRouter();
  const pathname = usePathname();
  const shouldShowBackButton = showBackButton && pathname !== "/";
  const crumbs = buildBreadcrumbsFromPath(pathname ?? "/");

  const outerPad = denseHeader
    ? "px-3 py-2.5 sm:px-5 sm:py-3 lg:px-6 lg:py-4"
    : "px-3 py-3 sm:px-5 sm:py-4 lg:px-6 lg:py-5";
  const headerRow = denseHeader
    ? "mb-3 flex flex-col gap-2 sm:mb-4 sm:flex-row sm:items-start sm:justify-between"
    : "mb-3 flex flex-row flex-wrap items-start justify-between gap-2 sm:mb-4";
  const titleClass = denseHeader
    ? "text-base font-semibold tracking-[-0.01em] text-onSurface sm:text-lg"
    : "text-xl font-semibold tracking-[-0.015em] text-onSurface sm:text-2xl";
  const subtitleClass = denseHeader
    ? "mt-0.5 text-xs font-medium tabular-nums tracking-wide text-onSurfaceVariant"
    : "mt-1 text-sm font-semibold tabular-nums tracking-wide text-onSurfaceVariant sm:text-base";
  const descriptionClass = denseHeader
    ? "mt-1 max-w-2xl text-xs leading-relaxed text-onSurfaceVariant"
    : "mt-1.5 max-w-2xl text-sm leading-relaxed text-onSurfaceVariant sm:text-base sm:leading-relaxed";

  return (
    <div
      className={[
        "mx-auto w-full min-w-0 max-w-7xl",
        outerPad,
        // Never allow horizontal overflow to break viewport; let the app shell main own vertical scroll.
        "box-border flex min-h-0 flex-1 flex-col overflow-hidden",
      ]
        .filter(Boolean)
        .join(" ")}
    >
      <div className={headerRow}>
        <div className="min-w-0 flex-1">
          {crumbs.length > 1 ? (
            <div className="mb-2 lg:hidden">
              <Breadcrumbs items={crumbs} />
            </div>
          ) : null}
          <h1 className={titleClass}>{title}</h1>
          {subtitle ? (
            typeof subtitle === "string" ? (
              <p className={subtitleClass}>{subtitle}</p>
            ) : (
              <div className={subtitleClass}>{subtitle}</div>
            )
          ) : null}
          {description ? <p className={descriptionClass}>{description}</p> : null}
        </div>
        {shouldShowBackButton || actions ? (
          <div className="flex w-full shrink-0 items-center justify-end gap-2 sm:w-auto">
            {actions}
            {shouldShowBackButton ? (
              <button
                type="button"
                onClick={() => {
                  if (window.history.length > 1) {
                    router.back();
                    return;
                  }
                  router.push("/");
                }}
                className="inline-flex items-center gap-2 rounded-lg border border-outlineVariant bg-surface px-3 py-1.5 text-sm font-medium text-onSurface transition-colors hover:bg-surfaceContainer focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-500 focus-visible:ring-offset-2"
                aria-label={t("go_back")}
              >
                <ArrowLeftIcon className="h-4 w-4" />
                {t("back")}
              </button>
            ) : null}
          </div>
        ) : null}
      </div>
      {fillMainHeight ? (
        <div className="flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden">{children}</div>
      ) : (
        <div className="min-h-0 min-w-0 flex-1 overflow-y-auto overflow-x-hidden">{children}</div>
      )}
    </div>
  );
}
