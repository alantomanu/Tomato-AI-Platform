import type { ReactNode } from "react";
import { AdminAppShellContainer } from "@/components/layout/AdminAppShellContainer";

/**
 * Shared chrome: toast provider, sidebar, and header stay mounted across
 * navigations between dashboard and Tomato operator pages.
 */
export default function AdminAppLayout({ children }: { children: ReactNode }) {
  return <AdminAppShellContainer>{children}</AdminAppShellContainer>;
}
