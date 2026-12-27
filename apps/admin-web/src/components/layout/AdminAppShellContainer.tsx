"use client";

import type { ReactNode } from "react";
import { ToastProvider } from "@fsdp/ui";
import { AppShell } from "@/components/layout/AppShell";

export interface AdminAppShellContainerProps {
  children: ReactNode;
  /** Desktop: start with sidebar collapsed for wider main content. */
  preferCollapsedSidebar?: boolean;
}

/**
 * App shell wrapper: toast provider, sidebar, and header stay mounted across
 * dashboard and applications navigations.
 */
export function AdminAppShellContainer({
  children,
  preferCollapsedSidebar = false,
}: AdminAppShellContainerProps) {
  return (
    <ToastProvider>
      <AppShell preferCollapsedSidebar={preferCollapsedSidebar}>{children}</AppShell>
    </ToastProvider>
  );
}
