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
    <div className="min-h-0 flex-1 space-y-6 overflow-y-auto overflow-x-hidden">
      <section className="rounded-xl border border-outlineVariant bg-surfaceLow p-4 shadow-sm sm:p-6">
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
          <dl className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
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
            <ul className="mt-2 max-h-48 space-y-1 overflow-y-auto text-sm text-onSurfaceVariant">
              {overview.spend_by_team.map((row) => (
                <li key={row.team_id}>
                  {row.team_name}: {row.spend_inr} INR · {row.total_tokens} {tomato("tokens")}
                </li>
              ))}
            </ul>
          </div>
        ) : null}
      </section>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <QuickLinkCard
          title={t("teams_card_title")}
          body={t("teams_card_body")}
          href="/teams"
          linkLabel={t("teams_card_link")}
        />
        <QuickLinkCard
          title={t("traces_card_title")}
          body={t("traces_card_body")}
          href="/traces"
          linkLabel={t("traces_card_link")}
        />
        <QuickLinkCard
          title={t("usage_card_title")}
          body={t("usage_card_body")}
          href="/usage"
          linkLabel={t("usage_card_link")}
        />
        <QuickLinkCard
          title={t("prompts_card_title")}
          body={t("prompts_card_body")}
          href="/prompts"
          linkLabel={t("prompts_card_link")}
        />
        <QuickLinkCard
          title={t("evals_card_title")}
          body={t("evals_card_body")}
          href="/evals"
          linkLabel={t("evals_card_link")}
        />
      </div>
    </div>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-outlineVariant bg-surface px-3 py-2">
      <dt className="text-sm text-onSurfaceVariant">{label}</dt>
      <dd className="mt-1 text-lg font-semibold text-onSurface">{value}</dd>
    </div>
  );
}

function QuickLinkCard({
  title,
  body,
  href,
  linkLabel,
}: {
  title: string;
  body: string;
  href: string;
  linkLabel: string;
}) {
  return (
    <section className="rounded-xl border border-outlineVariant bg-surfaceLow p-4 shadow-sm sm:p-6">
      <h2 className="text-lg font-semibold text-onSurface">{title}</h2>
      <p className="mt-1 max-w-2xl text-sm text-onSurfaceVariant">{body}</p>
      <Link
        href={href}
        className="mt-4 inline-flex min-h-12 items-center text-sm font-semibold text-primary-700 underline decoration-primary-600/30 underline-offset-2"
      >
        {linkLabel}
      </Link>
    </section>
  );
}
