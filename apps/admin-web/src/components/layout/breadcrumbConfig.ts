/** Maps URL segments to human-readable labels (admin IA). */
export const ROUTE_SEGMENT_LABELS: Record<string, string> = {
  teams: "Teams",
  traces: "Traces",
  usage: "Usage",
  prompts: "Prompts",
  evals: "Evals",
};

function looksLikeOpaqueId(segment: string): boolean {
  if (segment.length >= 20 && /^[0-9a-f-]+$/i.test(segment)) {
    return true;
  }
  if (segment.length > 36) {
    return true;
  }
  return false;
}

export type BreadcrumbItem = {
  label: string;
  href?: string;
};

/**
 * Breadcrumbs for the app shell. Home is the Dashboard; Tomato pages nest
 * under their top-level route.
 */
export function buildBreadcrumbsFromPath(pathname: string): BreadcrumbItem[] {
  const normalized = pathname && pathname !== "" ? pathname : "/";
  const segments = normalized.split("/").filter(Boolean);

  if (segments.length === 0) {
    return [{ label: "Dashboard" }];
  }

  const root = segments[0] ?? "";
  if (["teams", "traces", "usage", "prompts", "evals"].includes(root)) {
    const rootLabel = ROUTE_SEGMENT_LABELS[root] ?? root;
    if (segments.length === 1) {
      return [
        { label: "Dashboard", href: "/" },
        { label: rootLabel },
      ];
    }
    const items: BreadcrumbItem[] = [
      { label: "Dashboard", href: "/" },
      { label: rootLabel, href: `/${root}` },
    ];
    let acc = `/${root}`;
    for (let i = 1; i < segments.length; i++) {
      const seg = segments[i] ?? "";
      acc += `/${seg}`;
      const isLast = i === segments.length - 1;
      const label =
        ROUTE_SEGMENT_LABELS[seg] ??
        (looksLikeOpaqueId(seg) ? "Details" : seg.charAt(0).toUpperCase() + seg.slice(1));
      items.push({
        label,
        href: isLast ? undefined : acc,
      });
    }
    return items;
  }

  return [{ label: "Dashboard", href: "/" }];
}
