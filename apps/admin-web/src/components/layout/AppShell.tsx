"use client";

import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useTranslations } from "next-intl";
import { IconTooltipWrap } from "@fsdp/ui";
import { CommandPalette } from "@/components/layout/CommandPalette";
import { AppHeader } from "@/components/layout/AppHeader";
import { AppSidebar } from "@/components/layout/AppSidebar";
import { ChevronLeftIcon, ChevronRightIcon, CloseIcon } from "@/components/layout/icons";
import { useAppShellController } from "@/components/layout/useAppShellController";

export interface AppShellProps {
  /**
   * Desktop: use the collapsed sidebar rail by default so main content has more room.
   * The edge toggle still expands the sidebar for this session on this page until you collapse again.
   */
  preferCollapsedSidebar?: boolean;
  children: ReactNode;
}

/**
 * Professional, WCAG-compliant application shell.
 *
 * Layout contract:
 *   ┌───────────┬───────────────────────────────────────────┐
 *   │           │                header                     │
 *   │           ├───────────────────────────────────────────┤
 *   │  sidebar  │                                           │
 *   │  (full    │            main (only this                │
 *   │   height, │            region scrolls,                │
 *   │   starts  │            vertically only)               │
 *   │   at top) │                                           │
 *   └───────────┴───────────────────────────────────────────┘
 *
 * Accessibility:
 *   - Skip-to-main link (WCAG 2.4.1 Bypass Blocks).
 *   - Header is a `banner` landmark, nav is `navigation`, content is `main`.
 *   - Desktop sidebar collapse preference persists across sessions.
 *   - Mobile drawer is an `aria-modal` dialog, closes on Escape, overlay click,
 *     or route change; body scroll is suppressed via `.app-shell-active`.
 *   - Respects `prefers-reduced-motion` (see globals.css).
 */
export function AppShell({
  preferCollapsedSidebar = false,
  children,
}: AppShellProps) {
  const t = useTranslations("common");
  const tNav = useTranslations("nav");
  const {
    isDesktop,
    isSidebarCollapsed,
    isMobileDrawerOpen,
    toggleSidebar,
    openMobileDrawer,
    closeMobileDrawer,
  } = useAppShellController();

  /**
   * When ``preferCollapsedSidebar``, desktop rail starts collapsed; the user can expand
   * via the edge control without overwriting their global sidebar preference.
   */
  const [expandedWhilePreferCollapsed, setExpandedWhilePreferCollapsed] = useState(false);

  useEffect(() => {
    if (!preferCollapsedSidebar) {
      setExpandedWhilePreferCollapsed(false);
    }
  }, [preferCollapsedSidebar]);

  const desktopSidebarCollapsed = preferCollapsedSidebar
    ? !expandedWhilePreferCollapsed
    : isSidebarCollapsed;

  const handleDesktopSidebarEdgeClick = useCallback(() => {
    if (preferCollapsedSidebar) {
      setExpandedWhilePreferCollapsed((v) => !v);
      return;
    }
    toggleSidebar();
  }, [preferCollapsedSidebar, toggleSidebar]);

  const drawerRef = useRef<HTMLElement | null>(null);
  const previouslyFocusedRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    document.body.classList.add("app-shell-active");
    return () => {
      document.body.classList.remove("app-shell-active");
    };
  }, []);

  useEffect(() => {
    if (isDesktop) {
      return;
    }
    if (isMobileDrawerOpen) {
      previouslyFocusedRef.current =
        (document.activeElement as HTMLElement | null) ?? null;
      const first = drawerRef.current?.querySelector<HTMLElement>(
        'a[href], button:not([disabled]), [tabindex]:not([tabindex="-1"])',
      );
      first?.focus();
      return;
    }
    previouslyFocusedRef.current?.focus?.();
  }, [isDesktop, isMobileDrawerOpen]);

  const sidebarStyle: React.CSSProperties = useMemo(
    () => ({
      width: desktopSidebarCollapsed
        ? "var(--app-sidebar-width-collapsed)"
        : "var(--app-sidebar-width)",
    }),
    [desktopSidebarCollapsed],
  );

  const EdgeToggleIcon = desktopSidebarCollapsed ? ChevronRightIcon : ChevronLeftIcon;

  const [commandPaletteOpen, setCommandPaletteOpen] = useState(false);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setCommandPaletteOpen(true);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  return (
    <div className="relative flex h-dvh min-h-0 overflow-hidden bg-white">
      <a href="#app-main-content" className="skip-to-content">
        {t("skip_to_main")}
      </a>

      <div
        style={sidebarStyle}
        className="relative z-20 hidden h-full shrink-0 transition-[width] duration-200 ease-out lg:block"
      >
        <aside
          id="app-primary-nav"
          aria-label={tNav("primary_navigation")}
          className="h-full overflow-visible border-r border-outlineVariant bg-white"
        >
          <AppSidebar
            isDesktop
            isCollapsed={desktopSidebarCollapsed}
            onNavigate={() => {
              /* desktop clicks don't need to close anything */
            }}
            onDesktopSidebarToggle={handleDesktopSidebarEdgeClick}
          />
        </aside>

        <IconTooltipWrap
          tooltipId="app-shell-sidebar-edge-toggle"
          heading={
            desktopSidebarCollapsed ? tNav("expand_navigation") : tNav("collapse_navigation")
          }
          description={
            desktopSidebarCollapsed
              ? tNav("expand_nav_description")
              : tNav("collapse_nav_description")
          }
        >
          <button
            type="button"
            onClick={handleDesktopSidebarEdgeClick}
            aria-describedby="app-shell-sidebar-edge-toggle"
            aria-label={
              desktopSidebarCollapsed ? tNav("expand_navigation") : tNav("collapse_navigation")
            }
            aria-controls="app-primary-nav"
            aria-expanded={!desktopSidebarCollapsed}
            style={{
              top: "calc(var(--app-header-height) - 0.75rem)",
              right: "-0.75rem",
            }}
            className="absolute z-40 inline-flex h-11 w-11 items-center justify-center rounded-full border border-outlineVariant bg-white !text-primary-700 shadow-sm transition-colors hover:bg-surfaceContainer hover:!text-primary-800 focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-500 focus-visible:ring-offset-2"
          >
            <EdgeToggleIcon className="h-4 w-4" />
          </button>
        </IconTooltipWrap>
      </div>

      {!isDesktop && isMobileDrawerOpen ? (
        <>
          <button
            type="button"
            aria-label={tNav("close_navigation")}
            onClick={closeMobileDrawer}
            className="fixed inset-0 z-40 bg-black/45 backdrop-blur-[1px] lg:hidden"
          />
          <aside
            ref={drawerRef}
            role="dialog"
            aria-modal="true"
            aria-label={tNav("primary_navigation")}
            className="fixed inset-y-0 start-0 z-50 flex w-72 max-w-[85vw] flex-col border-r border-outlineVariant bg-white pt-[env(safe-area-inset-top)] ps-[env(safe-area-inset-left)] shadow-xl lg:hidden"
          >
            <div className="flex items-center justify-end border-b border-outlineVariant px-3 py-2 pe-[max(0.5rem,env(safe-area-inset-right))]">
              <button
                type="button"
                onClick={closeMobileDrawer}
                aria-label={tNav("close_navigation")}
                className="inline-flex h-12 w-12 items-center justify-center rounded-xl text-onSurfaceVariant transition-colors hover:bg-surfaceContainer hover:text-onSurface focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-500 focus-visible:ring-offset-2"
              >
                <CloseIcon className="h-5 w-5" />
              </button>
            </div>
            <div className="min-h-0 flex-1 overflow-y-auto">
              <AppSidebar
                isDesktop={false}
                isCollapsed={false}
                onNavigate={closeMobileDrawer}
                mobileDrawerClose={closeMobileDrawer}
              />
            </div>
          </aside>
        </>
      ) : null}

      <div className="relative z-10 flex min-h-0 min-w-0 flex-1 flex-col">
        <AppHeader
          isDesktop={isDesktop}
          isMobileDrawerOpen={isMobileDrawerOpen}
          onOpenMobileDrawer={openMobileDrawer}
          onOpenCommandPalette={() => setCommandPaletteOpen(true)}
        />

        <main
          id="app-main-content"
          tabIndex={-1}
          className="min-h-0 min-w-0 flex-1 overflow-y-auto overflow-x-hidden pb-[env(safe-area-inset-bottom)] focus:outline-none"
        >
          {children}
        </main>
      </div>

      <CommandPalette open={commandPaletteOpen} onClose={() => setCommandPaletteOpen(false)} />
    </div>
  );
}
