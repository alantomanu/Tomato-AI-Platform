"use client";

import Link from "next/link";
import { useTranslations } from "next-intl";
import type { BreadcrumbItem } from "@/components/layout/breadcrumbConfig";
import { cn } from "@fsdp/ui";

export interface BreadcrumbsProps {
  items: BreadcrumbItem[];
  className?: string;
}

export function Breadcrumbs({ items, className }: BreadcrumbsProps) {
  const tNav = useTranslations("nav");
  if (items.length <= 1) {
    return null;
  }

  return (
    <nav aria-label={tNav("breadcrumb")} className={cn("text-sm text-onSurfaceVariant", className)}>
      <ol className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1">
        {items.map((item, i) => {
          const isLast = i === items.length - 1;
          return (
            <li key={`${item.label}-${i}`} className="flex min-w-0 items-center gap-2">
              {i > 0 ? (
                <span aria-hidden className="text-onSurfaceVariant/70">
                  /
                </span>
              ) : null}
              {isLast || !item.href ? (
                <span
                  className={cn(
                    "min-w-0 truncate font-medium text-onSurface",
                    isLast && "text-onSurface",
                  )}
                  aria-current={isLast ? "page" : undefined}
                >
                  {item.label}
                </span>
              ) : (
                <Link
                  href={item.href}
                  className="min-w-0 truncate font-medium text-primary-700 hover:text-primary-900 hover:underline focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-500 focus-visible:ring-offset-1 rounded-sm"
                >
                  {item.label}
                </Link>
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
