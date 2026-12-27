"use client";

import { EmptyState, Spinner } from "@fsdp/ui";
import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { fetchTomatoTraces } from "@/features/tomato/services/tomatoService";
import type { TomatoTrace } from "@/features/tomato/types/tomato";

export function TomatoTracesView() {
  const t = useTranslations("tomato");
  const [rows, setRows] = useState<TomatoTrace[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const traces = await fetchTomatoTraces();
        if (!cancelled) {
          setRows(traces);
        }
      } catch (error) {
        if (!cancelled) {
          setErrorMessage(error instanceof Error ? error.message : t("load_error"));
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
  }, [t]);

  if (isLoading) {
    return (
      <div className="flex items-center gap-2 text-sm text-onSurfaceVariant">
        <Spinner />
        {t("loading")}
      </div>
    );
  }
  if (errorMessage) {
    return (
      <p className="text-sm text-error" role="alert">
        {errorMessage}
      </p>
    );
  }
  if (rows.length === 0) {
    return <EmptyState title={t("empty_traces")} description={t("traces_description")} />;
  }
  return (
    <div className="overflow-x-auto rounded-xl border border-outlineVariant">
      <table className="min-w-full text-left text-sm">
        <thead className="bg-surfaceLow text-onSurfaceVariant">
          <tr>
            <th className="px-3 py-2">{t("request_id")}</th>
            <th className="px-3 py-2">{t("provider")}</th>
            <th className="px-3 py-2">{t("model")}</th>
            <th className="px-3 py-2">{t("status")}</th>
            <th className="px-3 py-2">{t("latency")}</th>
            <th className="px-3 py-2">{t("tokens")}</th>
            <th className="px-3 py-2">{t("cost")}</th>
            <th className="px-3 py-2">{t("cache_hit")}</th>
            <th className="px-3 py-2">{t("fallback")}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.id} className="border-t border-outlineVariant">
              <td className="px-3 py-2 font-mono text-xs">{row.request_id}</td>
              <td className="px-3 py-2">{row.provider ?? "—"}</td>
              <td className="px-3 py-2">{row.requested_model}</td>
              <td className="px-3 py-2">{row.status}</td>
              <td className="px-3 py-2">{row.latency_ms ?? "—"}</td>
              <td className="px-3 py-2">{row.tokens ?? 0}</td>
              <td className="px-3 py-2">{row.cost_inr ?? "0"}</td>
              <td className="px-3 py-2">{row.cache_hit ? t("yes") : t("no")}</td>
              <td className="px-3 py-2">{row.fallback ? t("yes") : t("no")}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
