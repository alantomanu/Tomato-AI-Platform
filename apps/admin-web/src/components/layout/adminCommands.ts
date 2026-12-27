import {
  primaryNavItems,
  secondaryNavItems,
} from "@/components/layout/navItems";

export type AppRouterLike = { push: (href: string) => void };

export type AdminCommand = {
  id: string;
  label: string;
  group: string;
  keywords?: string;
  run: (router: AppRouterLike) => void;
};

export function getAdminCommands(): AdminCommand[] {
  return [...primaryNavItems, ...secondaryNavItems].map((item) => ({
    id: `nav-${item.id}`,
    label: item.label,
    group: "Navigate",
    keywords: item.description,
    run: (router: AppRouterLike) => {
      router.push(item.href);
    },
  }));
}

export function filterCommands(
  query: string,
  commands: AdminCommand[],
): AdminCommand[] {
  const q = query.trim().toLowerCase();
  if (!q) {
    return commands;
  }
  return commands.filter((c) => {
    const hay = `${c.label} ${c.keywords ?? ""} ${c.group}`.toLowerCase();
    return hay.includes(q);
  });
}
