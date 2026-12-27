"use client";

import { usePathname } from "next/navigation";
import { useTranslations } from "next-intl";
import { IconTooltipWrap } from "@fsdp/ui";
import { BrandMark } from "@/components/layout/BrandMark";
import { Breadcrumbs } from "@/components/layout/Breadcrumbs";
import { buildBreadcrumbsFromPath } from "@/components/layout/breadcrumbConfig";
import { MenuIcon, SearchIcon } from "@/components/layout/icons";

export interface AppHeaderProps {
  isDesktop: boolean;
  isMobileDrawerOpen: boolean;
  onOpenMobileDrawer: () => void;
  onOpenCommandPalette: () => void;
}

export function AppHeader({
  isDesktop,
  isMobileDrawerOpen,
  onOpenMobileDrawer,
  onOpenCommandPalette,
}: AppHeaderProps) {
  const t = useTranslations("common");
  const tNav = useTranslations("nav");
  const pathname = usePathname();
  const crumbs = buildBreadcrumbsFromPath(pathname ?? "/");

  return (
    <header
      role="banner"
      className="z-30 flex min-h-(--app-header-height) shrink-0 items-center justify-between gap-2 border-b border-outlineVariant bg-surfaceLow/95 pt-[env(safe-area-inset-top)] ps-[max(0.75rem,env(safe-area-inset-left))] pe-[max(0.75rem,env(safe-area-inset-right))] shadow-sm backdrop-blur-sm supports-[backdrop-filter]:bg-surfaceLow/80 sm:ps-[max(1rem,env(safe-area-inset-left))] sm:pe-[max(1rem,env(safe-area-inset-right))]"
    >
      <div className="flex min-w-0 flex-1 items-center gap-3">
        {!isDesktop ? (
          <>
            <button
              type="button"
              onClick={onOpenMobileDrawer}
              aria-label={tNav("open_navigation")}
              aria-controls="app-primary-nav"
              aria-expanded={isMobileDrawerOpen}
              className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-xl !text-primary-700 transition-colors hover:bg-surfaceContainer hover:!text-primary-800 focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-500 focus-visible:ring-offset-2"
            >
              <MenuIcon className="h-5 w-5" />
            </button>
            <BrandMark size="sm" />
            <div className="flex min-w-0 flex-col leading-tight">
              <span className="truncate text-sm font-semibold text-onSurface">
                {t("platform_admin")}
              </span>
              <span className="truncate text-xs text-onSurfaceVariant">
                {t("admin_portal")}
              </span>
            </div>
          </>
        ) : (
          <div className="hidden min-w-0 flex-1 lg:block">
            <Breadcrumbs items={crumbs} />
          </div>
        )}
      </div>

      <div className="flex shrink-0 items-center gap-2">
        <IconTooltipWrap
          tooltipId="app-header-command-palette"
          heading={tNav("command_palette")}
          description={tNav("command_palette_description")}
        >
          <button
            type="button"
            onClick={onOpenCommandPalette}
            aria-describedby="app-header-command-palette"
            aria-label={tNav("open_command_palette")}
            className="inline-flex h-10 items-center gap-2 rounded-xl border border-outlineVariant bg-surface px-3 text-sm font-medium text-onSurfaceVariant transition-colors hover:bg-surfaceContainer hover:text-onSurface focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-500 focus-visible:ring-offset-2"
          >
            <SearchIcon className="h-4 w-4 shrink-0" />
            <span className="hidden sm:inline">{t("search_short")}</span>
          </button>
        </IconTooltipWrap>
      </div>
    </header>
  );
}
