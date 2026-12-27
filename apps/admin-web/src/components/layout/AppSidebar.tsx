"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useTranslations } from "next-intl";
import type { ComponentType, SVGProps } from "react";
import { BrandMark } from "@/components/layout/BrandMark";
import { ChevronLeftIcon, ChevronRightIcon, CloseIcon } from "@/components/layout/icons";
import {
  primaryNavItems,
  secondaryNavItems,
  type AppNavItem,
} from "@/components/layout/navItems";

export interface AppSidebarProps {
  isDesktop: boolean;
  isCollapsed: boolean;
  onNavigate: () => void;
  /** Desktop only: collapse to rail / expand from rail (same handler as the sidebar edge control). */
  onDesktopSidebarToggle?: () => void;
  /** Mobile drawer only: close control rendered in the brand row (avoids a separate header strip). */
  mobileDrawerClose?: () => void;
}

function isItemActive(pathname: string | null, item: AppNavItem): boolean {
  if (!pathname) {
    return false;
  }
  if (item.href === "/") {
    return pathname === "/";
  }
  return pathname === item.href || pathname.startsWith(`${item.href}/`);
}

export function AppSidebar({
  isDesktop,
  isCollapsed,
  onNavigate,
  onDesktopSidebarToggle,
  mobileDrawerClose,
}: AppSidebarProps) {
  const tNav = useTranslations("nav");
  const pathname = usePathname();
  const showLabels = !isDesktop || !isCollapsed;

  return (
    <div className="flex h-full min-h-0 flex-col">
      <SidebarBrand
        showLabels={showLabels}
        onDesktopToggle={isDesktop ? onDesktopSidebarToggle : undefined}
        mobileDrawerClose={mobileDrawerClose}
      />

      <nav
        aria-label={tNav("primary")}
        className="flex min-h-0 flex-1 flex-col gap-0.5 overflow-y-auto px-3 py-3"
      >
        <ul className="flex flex-col gap-0.5">
          {primaryNavItems.map((item) => (
            <li key={item.id}>
              <SidebarNavLink
                item={item}
                active={isItemActive(pathname, item)}
                showLabels={showLabels}
                onNavigate={onNavigate}
              />
            </li>
          ))}
        </ul>
      </nav>

      {secondaryNavItems.length > 0 ? (
        <div className="shrink-0 border-t border-outlineVariant px-3 py-2">
          <ul className="flex flex-col gap-0.5">
            {secondaryNavItems.map((item) => (
              <li key={item.id}>
                <SidebarNavLink
                  item={item}
                  active={isItemActive(pathname, item)}
                  showLabels={showLabels}
                  onNavigate={onNavigate}
                />
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  );
}

/** Center sits on the intersection of the header bottom border and the sidebar right border. */
const sidebarCornerToggleBtn =
  "inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-full border border-outlineVariant bg-surface !text-primary-700 shadow-sm transition-colors hover:bg-surfaceContainer hover:!text-primary-800 focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-500 focus-visible:ring-offset-1";

function SidebarBrand({
  showLabels,
  onDesktopToggle,
  mobileDrawerClose,
}: {
  showLabels: boolean;
  onDesktopToggle?: () => void;
  mobileDrawerClose?: () => void;
}) {
  const t = useTranslations("common");
  const tNav = useTranslations("nav");
  const cornerToggleShell =
    "pointer-events-none absolute bottom-0 right-0 z-50 translate-x-1/2 translate-y-1/2";

  if (!showLabels && onDesktopToggle) {
    return (
      <div
        style={{ height: "var(--app-header-height)" }}
        className="relative flex shrink-0 items-center justify-center border-b border-outlineVariant px-1"
      >
        <BrandMark size="sm" />
        <div className={cornerToggleShell}>
          <div className="pointer-events-auto">
            <button
              type="button"
              onClick={onDesktopToggle}
              aria-label={tNav("expand_navigation")}
              className={sidebarCornerToggleBtn}
            >
              <ChevronRightIcon className="h-3 w-3" />
            </button>
          </div>
        </div>
        <span className="sr-only">{tNav("brand_sr_only")}</span>
      </div>
    );
  }

  const mobileDrawerBrandClass = mobileDrawerClose
    ? "min-h-[var(--app-header-height)] pt-[env(safe-area-inset-top)] pe-[max(0.5rem,env(safe-area-inset-right))]"
    : "";

  return (
    <div
      {...(!mobileDrawerClose ? { style: { height: "var(--app-header-height)" } } : {})}
      className={[
        "relative flex shrink-0 items-center gap-2 border-b border-outlineVariant px-3 sm:gap-3 sm:px-4",
        mobileDrawerBrandClass,
        showLabels && onDesktopToggle ? "pe-3 sm:pe-8" : "",
        showLabels ? "" : "justify-center px-2",
      ]
        .filter(Boolean)
        .join(" ")}
    >
      <BrandMark />
      {showLabels ? (
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-semibold leading-tight text-onSurface">
            {t("platform_admin")}
          </p>
          <p className="truncate text-xs leading-tight text-onSurfaceVariant">
            {t("admin_portal")}
          </p>
        </div>
      ) : (
        <span className="sr-only">{tNav("brand_sr_only")}</span>
      )}
      {mobileDrawerClose ? (
        <button
          type="button"
          onClick={mobileDrawerClose}
          aria-label={tNav("close_navigation")}
          className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-xl !text-primary-700 transition-colors hover:bg-surfaceContainer hover:!text-primary-800 focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-500 focus-visible:ring-offset-2"
        >
          <CloseIcon className="h-5 w-5" />
        </button>
      ) : null}
      {showLabels && onDesktopToggle ? (
        <div className={cornerToggleShell}>
          <div className="pointer-events-auto">
            <button
              type="button"
              onClick={onDesktopToggle}
              aria-label={tNav("collapse_navigation")}
              className={sidebarCornerToggleBtn}
            >
              <ChevronLeftIcon className="h-3 w-3" />
            </button>
          </div>
        </div>
      ) : null}
    </div>
  );
}

interface SidebarNavLinkProps {
  item: AppNavItem;
  active: boolean;
  showLabels: boolean;
  onNavigate: () => void;
}

function SidebarNavLink({
  item,
  active,
  showLabels,
  onNavigate,
}: SidebarNavLinkProps) {
  const Icon: ComponentType<SVGProps<SVGSVGElement>> = item.icon;
  return (
    <Link
      href={item.href}
      onClick={onNavigate}
      aria-current={active ? "page" : undefined}
      title={showLabels ? undefined : item.label}
      className={[
        "group relative flex min-h-12 items-center gap-3 rounded-xl px-3 py-2 text-sm font-medium transition-colors duration-150",
        "focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-500 focus-visible:ring-offset-1",
        active
          ? "bg-primary-50 text-primary-700 shadow-sm shadow-primary-900/5"
          : "text-onSurfaceVariant hover:bg-surfaceContainer hover:text-onSurface",
        showLabels ? "" : "justify-center",
      ].join(" ")}
    >
      {active ? (
        <span
          aria-hidden
          className="pointer-events-none absolute inset-y-1.5 right-0 w-1 rounded-l-full bg-primary-600"
        />
      ) : null}
      <Icon
        className={[
          "h-5 w-5 shrink-0",
          active
            ? "text-primary-700"
            : "text-onSurfaceVariant group-hover:text-onSurface",
        ].join(" ")}
      />
      {showLabels ? (
        <span className="truncate">{item.label}</span>
      ) : (
        <span className="sr-only">{item.label}</span>
      )}
    </Link>
  );
}
