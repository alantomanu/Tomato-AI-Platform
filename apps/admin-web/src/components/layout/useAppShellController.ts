"use client";

import { useCallback, useEffect, useState } from "react";

const DESKTOP_BREAKPOINT_PX = 1024;
const COLLAPSED_STORAGE_KEY = "admin-web:sidebar-collapsed";

export interface AppShellController {
  isDesktop: boolean;
  isSidebarCollapsed: boolean;
  isMobileDrawerOpen: boolean;
  toggleSidebar: () => void;
  openMobileDrawer: () => void;
  closeMobileDrawer: () => void;
}

function readStoredCollapsed(): boolean {
  if (typeof window === "undefined") {
    return false;
  }
  try {
    return window.localStorage.getItem(COLLAPSED_STORAGE_KEY) === "1";
  } catch {
    return false;
  }
}

function persistCollapsed(value: boolean): void {
  if (typeof window === "undefined") {
    return;
  }
  try {
    window.localStorage.setItem(COLLAPSED_STORAGE_KEY, value ? "1" : "0");
  } catch {
    // ignore storage errors (private mode, etc.)
  }
}

/**
 * Controller hook for the app shell.
 *
 * - Tracks desktop vs. mobile breakpoint from matchMedia (not user agent),
 *   so layout stays correct during resize.
 * - Persists the desktop "collapsed" preference across sessions.
 * - Exposes an independent mobile drawer state that auto-closes when the
 *   viewport grows to desktop.
 */
export function useAppShellController(): AppShellController {
  const [isDesktop, setIsDesktop] = useState<boolean>(true);
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState<boolean>(false);
  const [isMobileDrawerOpen, setIsMobileDrawerOpen] = useState<boolean>(false);

  useEffect(() => {
    setIsSidebarCollapsed(readStoredCollapsed());

    if (typeof window === "undefined" || !window.matchMedia) {
      return;
    }
    const query = window.matchMedia(
      `(min-width: ${DESKTOP_BREAKPOINT_PX}px)`,
    );
    const apply = (matches: boolean) => {
      setIsDesktop(matches);
      if (matches) {
        setIsMobileDrawerOpen(false);
      }
    };
    apply(query.matches);
    const listener = (event: MediaQueryListEvent) => apply(event.matches);
    query.addEventListener("change", listener);
    return () => query.removeEventListener("change", listener);
  }, []);

  useEffect(() => {
    if (!isMobileDrawerOpen) {
      return;
    }
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setIsMobileDrawerOpen(false);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [isMobileDrawerOpen]);

  const toggleSidebar = useCallback(() => {
    if (isDesktop) {
      setIsSidebarCollapsed((current) => {
        const next = !current;
        persistCollapsed(next);
        return next;
      });
      return;
    }
    setIsMobileDrawerOpen((current) => !current);
  }, [isDesktop]);

  const openMobileDrawer = useCallback(() => setIsMobileDrawerOpen(true), []);
  const closeMobileDrawer = useCallback(() => setIsMobileDrawerOpen(false), []);

  return {
    isDesktop,
    isSidebarCollapsed,
    isMobileDrawerOpen,
    toggleSidebar,
    openMobileDrawer,
    closeMobileDrawer,
  };
}
