import type { ComponentType, SVGProps } from "react";
import { ChartIcon, HomeIcon, KeysIcon } from "@/components/layout/icons";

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
  {
    id: "teams",
    label: "Teams",
    href: "/teams",
    icon: KeysIcon,
    description: "Teams, API keys, budgets, and routing",
  },
  {
    id: "traces",
    label: "Traces",
    href: "/traces",
    icon: ChartIcon,
    description: "Request traces and provider attempts",
  },
  {
    id: "usage",
    label: "Usage",
    href: "/usage",
    icon: ChartIcon,
    description: "Token usage and estimated spend",
  },
  {
    id: "prompts",
    label: "Prompts",
    href: "/prompts",
    icon: KeysIcon,
    description: "Versioned prompt registry and promotion",
  },
  {
    id: "evals",
    label: "Evals",
    href: "/evals",
    icon: ChartIcon,
    description: "Prompt and model comparison runs",
  },
];

/** Secondary navigation pinned to the bottom of the sidebar. */
export const secondaryNavItems: AppNavItem[] = [];
