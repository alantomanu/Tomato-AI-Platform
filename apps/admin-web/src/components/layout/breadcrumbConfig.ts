/** Maps URL segments to human-readable labels (admin IA). */
export const ROUTE_SEGMENT_LABELS: Record<string, string> = {
  applications: "Applications",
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
 * Breadcrumbs for the app shell. Home is the Dashboard; Applications and
 * deeper segments are nested under `/applications/...`.
 */
export function buildBreadcrumbsFromPath(pathname: string): BreadcrumbItem[] {
  const normalized = pathname && pathname !== "" ? pathname : "/";
  const segments = normalized.split("/").filter(Boolean);

  if (segments.length === 0) {
    return [{ label: "Dashboard" }];
  }

  if (["applications", "teams", "traces", "usage", "prompts", "evals"].includes(segments[0] ?? "")) {
    const root = segments[0] ?? "";
    const rootLabel = ROUTE_SEGMENT_LABELS[root] ?? root;
    if (segments.length === 1) {
      return [
        { label: "Dashboard", href: "/" },
        { label: rootLabel },
      ];
    }
  }

  if (segments[0] === "applications") {
    const items: BreadcrumbItem[] = [{ label: "Dashboard", href: "/" }];
    if (segments.length === 1) {
      items.push({ label: "Applications" });
      return items;
    }
    items.push({ label: "Applications", href: "/applications" });
    let acc = "/applications";
    for (let i = 1; i < segments.length; i++) {
      const seg = segments[i];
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
