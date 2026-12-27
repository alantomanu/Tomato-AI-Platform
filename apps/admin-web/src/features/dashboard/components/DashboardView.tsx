"use client";

import { Spinner } from "@fsdp/ui";
import Link from "next/link";
import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import {
  fetchTomatoOverview,
  fetchTomatoShadowReport,
} from "@/features/tomato/services/tomatoService";
import type { TomatoOverview, TomatoShadowReport } from "@/features/tomato/types/tomato";

export function DashboardView() {
  const t = useTranslations("dashboard");
  const tomato = useTranslations("tomato");
  const [overview, setOverview] = useState<TomatoOverview | null>(null);
  const [shadow, setShadow] = useState<TomatoShadowReport | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const [data, shadowReport] = await Promise.all([
          fetchTomatoOverview(),
          fetchTomatoShadowReport(),
        ]);
        if (!cancelled) {
          setOverview(data);
          setShadow(shadowReport);
        }
      } catch (error) {
        if (!cancelled) {
          setErrorMessage(error instanceof Error ? error.message : tomato("load_error"));
        }
      } finally {
        if (!cancelled) {
          setIsLoading(false);
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [tomato]);

  return (
    <div className="space-y-8">
      <section className="rounded-xl border border-outlineVariant bg-surfaceLow p-6 shadow-sm">
        <h2 className="text-lg font-semibold text-onSurface">{tomato("overview_title")}</h2>
        {isLoading ? (
          <div className="mt-4 flex items-center gap-2 text-sm text-onSurfaceVariant">
            <Spinner />
            {tomato("loading")}
          </div>
        ) : errorMessage ? (
          <p className="mt-4 text-sm text-error" role="alert">
            {errorMessage}
          </p>
        ) : overview ? (
          <dl className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
            <Metric label={tomato("requests")} value={String(overview.request_count)} />
            <Metric label={tomato("success")} value={String(overview.success_count)} />
            <Metric label={tomato("errors")} value={String(overview.error_count)} />
            <Metric label={tomato("tokens")} value={String(overview.total_tokens)} />
            <Metric label={tomato("spend")} value={overview.spend_inr} />
            <Metric label={tomato("p50")} value={overview.p50_latency_ms?.toString() ?? "—"} />
            <Metric label={tomato("p95")} value={overview.p95_latency_ms?.toString() ?? "—"} />
            <Metric
              label={tomato("error_rate")}
              value={`${Math.round((overview.error_rate || 0) * 100)}%`}
            />
            <Metric
              label={tomato("cache_hit_rate")}
              value={`${Math.round((overview.cache_hit_rate || 0) * 100)}%`}
            />
            <Metric
              label={tomato("shadow_match_rate")}
              value={`${Math.round((shadow?.match_rate || 0) * 100)}%`}
            />
          </dl>
        ) : null}
        {overview?.spend_by_team && overview.spend_by_team.length > 0 ? (
          <div className="mt-4">
            <h3 className="text-sm font-semibold text-onSurface">{tomato("spend_by_team")}</h3>
            <ul className="mt-2 space-y-1 text-sm text-onSurfaceVariant">
              {overview.spend_by_team.map((row) => (
                <li key={row.team_id}>
                  {row.team_name}: {row.spend_inr} INR · {row.total_tokens} tokens
                </li>
              ))}
            </ul>
          </div>
        ) : null}
      </section>

      <section className="rounded-xl border border-outlineVariant bg-surfaceLow p-6 shadow-sm">
        <h2 className="text-lg font-semibold text-onSurface">{t("teams_card_title")}</h2>
        <p className="mt-1 max-w-2xl text-sm text-onSurfaceVariant">{t("teams_card_body")}</p>
        <Link
          href="/teams"
          className="mt-4 inline-flex text-sm font-semibold text-primary-700 underline decoration-primary-600/30 underline-offset-2"
        >
          {t("teams_card_link")}
        </Link>
      </section>

      <section className="rounded-xl border border-outlineVariant bg-surfaceLow p-6 shadow-sm">
        <h2 className="text-lg font-semibold text-onSurface">{t("traces_card_title")}</h2>
        <p className="mt-1 max-w-2xl text-sm text-onSurfaceVariant">{t("traces_card_body")}</p>
        <Link
          href="/traces"
          className="mt-4 inline-flex text-sm font-semibold text-primary-700 underline decoration-primary-600/30 underline-offset-2"
        >
          {t("traces_card_link")}
        </Link>
      </section>

      <section className="rounded-xl border border-outlineVariant bg-surfaceLow p-6 shadow-sm">
        <h2 className="text-lg font-semibold text-onSurface">{t("applications_card_title")}</h2>
        <p className="mt-1 max-w-2xl text-sm text-onSurfaceVariant">{t("applications_card_body")}</p>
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

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-outlineVariant bg-surface px-3 py-2">
      <dt className="text-xs text-onSurfaceVariant">{label}</dt>
      <dd className="mt-1 text-lg font-semibold text-onSurface">{value}</dd>
    </div>
  );
}
