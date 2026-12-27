"use client";

import Link from "next/link";
import { useTranslations } from "next-intl";

export function DashboardView() {
  const t = useTranslations("dashboard");

  return (
    <div className="space-y-8">
      <section className="rounded-xl border border-outlineVariant bg-surfaceLow p-6 shadow-sm">
        <h2 className="text-lg font-semibold text-onSurface">
          {t("applications_card_title")}
        </h2>
        <p className="mt-1 max-w-2xl text-sm text-onSurfaceVariant">
          {t("applications_card_body")}
        </p>
        <Link
          href="/applications"
          className="mt-4 inline-flex text-sm font-semibold text-primary-700 underline decoration-primary-600/30 underline-offset-2 transition-colors hover:text-primary-900 hover:decoration-primary-900/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-500 focus-visible:ring-offset-2"
        >
          {t("applications_card_link")}
        </Link>
      </section>
    </div>
  );
}
