import type { ComponentType, SVGProps } from "react";
import {
  ActivityIcon,
  ClipboardCheckIcon,
  DocumentTextIcon,
  HomeIcon,
  UsersIcon,
  WalletIcon,
} from "@/components/layout/icons";

export interface AppNavItem {
  id: string;
  label: string;
  href: string;
  icon: ComponentType<SVGProps<SVGSVGElement>>;
  description?: string;
}

/** Primary navigation: dashboard home, then Tomato control-plane tools. */
export const primaryNavItems: AppNavItem[] = [
  {
    id: "dashboard",
    label: "Dashboard",
    href: "/",
    icon: HomeIcon,
    description: "Overview and quick links",
  },
  {
    id: "teams",
    label: "Teams",
    href: "/teams",
    icon: UsersIcon,
    description: "Teams, API keys, budgets, and routing",
  },
  {
    id: "traces",
    label: "Traces",
    href: "/traces",
    icon: ActivityIcon,
    description: "Request traces and provider attempts",
  },
  {
    id: "usage",
    label: "Usage",
    href: "/usage",
    icon: WalletIcon,
    description: "Token usage and estimated spend",
  },
  {
    id: "prompts",
    label: "Prompts",
    href: "/prompts",
    icon: DocumentTextIcon,
    description: "Versioned prompt registry and promotion",
  },
  {
    id: "evals",
    label: "Evals",
    href: "/evals",
    icon: ClipboardCheckIcon,
    description: "Prompt and model comparison runs",
  },
];

/** Secondary navigation pinned to the bottom of the sidebar. */
export const secondaryNavItems: AppNavItem[] = [];
