import type { ComponentType, SVGProps } from "react";
import { HomeIcon, KeysIcon } from "@/components/layout/icons";

export interface AppNavItem {
  id: string;
  label: string;
  href: string;
  icon: ComponentType<SVGProps<SVGSVGElement>>;
  description?: string;
}

/** Primary navigation: dashboard home, then applications and token tools. */
export const primaryNavItems: AppNavItem[] = [
  {
    id: "dashboard",
    label: "Dashboard",
    href: "/",
    icon: HomeIcon,
    description: "Overview and quick links",
  },
  {
    id: "applications",
    label: "Applications",
    href: "/applications",
    icon: KeysIcon,
    description: "Client credentials and application status",
  },
];

/** Secondary navigation pinned to the bottom of the sidebar. */
export const secondaryNavItems: AppNavItem[] = [];
